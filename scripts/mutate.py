"""Mutation-test one module against its own tests, and list the mutants that survive: what that
means, and what the run needs, is in docs/contributing/testing.md, "Mutation tests".

Usage, from the repo's root:
    uv run --group mutation python scripts/mutate.py <module> [<tests>]
"""

from __future__ import annotations

import ast
import json
import os
import shlex
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

_PYTEST = ("-m", "pytest", "-x", "-q", "-p", "no:cacheprovider")


@dataclass(frozen=True)
class Survivor:
    """A mutant no test failed on: its line, what made it, and the lines it changed."""

    line: int
    operator: str
    change: tuple[str, ...]


def config(module: str, tests: str, *, python: str, timeout: float) -> str:
    """cosmic-ray's settings: mutate `module`, and run `tests` with `python` against each mutant,
    counting a run that takes longer than `timeout` seconds as killed."""
    command = shlex.join([python, *_PYTEST, tests])
    return (
        "[cosmic-ray]\n"
        f"module-path = {json.dumps(module)}\n"  # a JSON string is a TOML one
        f"timeout = {timeout}\n"
        "excluded-modules = []\n"
        f"test-command = {json.dumps(command)}\n"
        "[cosmic-ray.distributor]\n"
        'name = "local"\n'
    )


def survivors(dumped: Iterable[str], source: str) -> list[Survivor]:
    """The mutants each line of `cosmic-ray dump` says survived, less those in a type annotation of
    `source`, the module as written, but for those in a call or a value there."""
    spans, run = _annotations(source)
    found: list[Survivor] = []
    for line in dumped:
        item, result = json.loads(line)
        if result is None or result["test_outcome"] != "survived":
            continue
        [mutation] = item["mutations"]
        row, col = mutation["start_pos"]
        if any(start <= (row, col) < end for start, end in spans) and not any(
            start <= (row, col) < end for start, end in run
        ):
            continue
        change = tuple(
            text
            for text in result["diff"].splitlines()
            if text[:1] in "+-" and not text.startswith(("+++", "---"))
        )
        found.append(Survivor(row, mutation["operator_name"], change))
    return found


def unrun(dumped: Iterable[str]) -> list[tuple[int, str]]:
    """The line and operator of each mutant each line of `cosmic-ray dump` says was neither killed
    nor survived: its tests didn't run, or couldn't. A job that mutates nothing names none."""
    found: list[tuple[int, str]] = []
    for line in dumped:
        item, result = json.loads(line)
        if result is None or result["test_outcome"] not in ("killed", "survived"):
            found += ((m["start_pos"][0], m["operator_name"]) for m in item["mutations"])
    return found


def in_utf8(environ: Mapping[str, str]) -> dict[str, str]:
    """`environ` with Python's UTF-8 mode on, so the tests write their output as UTF-8, as
    cosmic-ray reads it, and not in Windows's code page."""
    return {**environ, "PYTHONUTF8": "1"}


type _Span = tuple[tuple[int, int], tuple[int, int]]


def _annotations(source: str) -> tuple[list[_Span], list[_Span]]:
    """Where each type annotation in `source` starts and ends, and each call or value within one, as
    (line, column) pairs, the column counted in characters."""
    lines = source.split("\n")  # as ast counts lines; `splitlines` splits at more

    def at(row: int, offset: int) -> tuple[int, int]:  # ast counts the column in UTF-8 bytes
        return row, len(lines[row - 1].encode("utf-8")[:offset].decode("utf-8"))

    def span(node: ast.expr) -> _Span:
        assert node.end_lineno is not None
        assert node.end_col_offset is not None
        return at(node.lineno, node.col_offset), at(node.end_lineno, node.end_col_offset)

    spans: list[_Span] = []
    run: list[_Span] = []
    for node in ast.walk(ast.parse(source)):
        annotations: list[ast.expr | None] = []
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            annotations.append(node.returns)
        elif isinstance(node, (ast.arg, ast.AnnAssign)):
            annotations.append(node.annotation)
        elif isinstance(node, ast.TypeAlias):
            annotations.append(node.value)
        for each in annotations:
            if each is not None:
                spans.append(span(each))
                run += (span(n) for n in ast.walk(each) if isinstance(n, (ast.Call, ast.Constant)))
    return spans, run


def own_tests(module: Path) -> str | None:
    """The test folder mirroring `module`'s package: `tests/core` for `src/treepos/core/x.py`, or
    none for a module outside `src/treepos`."""
    if not module.is_relative_to("src/treepos"):
        return None
    return (Path("tests") / module.parent.relative_to("src/treepos")).as_posix()


def clean(module: str) -> bool:
    """Whether `module` is in git and has no changes since, staged or not."""
    tracked = subprocess.run(
        ["git", "ls-files", "--error-unmatch", "--", module], capture_output=True
    )
    changed = subprocess.run(
        ["git", "status", "--porcelain", "--", module], capture_output=True, text=True
    )
    return tracked.returncode == 0 and changed.returncode == 0 and changed.stdout == ""


def main(argv: list[str]) -> int:
    if len(argv) not in (1, 2):
        print(__doc__, file=sys.stderr)
        return 2
    module = Path(argv[0]).as_posix()
    tests = argv[1] if len(argv) == 2 else own_tests(Path(module))
    if tests is None or not Path(tests).exists():
        print(
            f"{module} has no tests at {tests or 'a folder mirroring it'}; name them",
            file=sys.stderr,
        )
        return 2
    if not clean(module):
        print(f"{module} isn't committed as it is; commit or stash it first", file=sys.stderr)
        return 2
    python = Path(sys.executable).as_posix()  # forward slashes, as cosmic-ray splits it
    environ = in_utf8(os.environ)
    started = time.monotonic()
    if subprocess.run([python, *_PYTEST, tests], env=environ).returncode != 0:
        print(f"{tests} fail on {module} as it is, so no mutant can survive them", file=sys.stderr)
        return 1
    timeout = max(10.0, 10 * (time.monotonic() - started))  # past it, a mutant loops forever
    source = Path(module).read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as scratch:
        settings, session = Path(scratch, "cosmic-ray.toml"), Path(scratch, "session.sqlite")
        settings.write_text(config(module, tests, python=python, timeout=timeout), encoding="utf-8")
        try:
            subprocess.run(["cosmic-ray", "init", str(settings), str(session)], check=True)
            subprocess.run(
                ["cosmic-ray", "exec", str(settings), str(session)], check=True, env=environ
            )
            dumped = subprocess.run(
                ["cosmic-ray", "dump", str(session)],
                check=True,
                capture_output=True,
                text=True,
                encoding="utf-8",
            ).stdout.splitlines()
        finally:
            if not clean(module):
                subprocess.run(["git", "checkout", "--", module], check=True)
    found = survivors(dumped, source)
    for each in found:
        print(f"{module}:{each.line}: {each.operator}")
        for text in each.change:
            print(f"    {text}")
    print(f"{len(found)} of {len(dumped)} mutants survived, past those in type annotations")
    if failed := unrun(dumped):
        for line, operator in failed:
            print(f"{module}:{line}: {operator}, whose tests didn't run", file=sys.stderr)
        print(
            f"{len(failed)} mutants' tests didn't run, so whether they survive is unknown",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

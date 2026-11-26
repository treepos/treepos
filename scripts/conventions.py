"""Check commit messages and branch names against the repo's conventions.

The conventions are in docs/contributing/git.md. This file is their only machine-readable
copy: the git hooks (.pre-commit-config.yaml) and CI (.github/workflows/ci.yml) both run it,
so changing a rule here changes it everywhere.

Usage:
    python scripts/conventions.py commit-msg <file>     # a commit-msg hook
    python scripts/conventions.py message <text>         # one message, such as a PR title
    python scripts/conventions.py branch [<name>]        # default: the current branch
    python scripts/conventions.py range <rev-range>      # every commit in a range, strictly
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

# The Conventional Commits types this repo uses, and what each is for. Branch prefixes are
# the same words, so there is one list to learn.
TYPES: dict[str, str] = {
    "feat": "a new capability for users of the CLI",
    "fix": "a bug fix",
    "docs": "documentation only",
    "test": "tests only",
    "refactor": "a change that neither fixes a bug nor adds a capability",
    "perf": "a change that makes something faster",
    "build": "packaging, dependencies, the lockfile",
    "ci": "CI workflows and git hooks",
    "chore": "anything else that ships nothing: tooling, housekeeping",
    "revert": "undoes an earlier commit",
}

# Branches that aren't `<type>/<slug>`.
LONG_LIVED_BRANCHES = frozenset({"main"})
RELEASE_BRANCH = re.compile(r"release/\d+\.\d+\.\d+")

MAX_HEADER = 72
_SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
_HEADER = re.compile(
    r"(?P<type>[a-z]+)(?:\((?P<scope>[^)]*)\))?(?P<breaking>!)?: (?P<description>.*)"
)
_SCOPE = re.compile(_SLUG)
_BRANCH = re.compile(rf"(?P<type>[a-z]+)/(?P<slug>{_SLUG}(?:/{_SLUG})*)")
# Messages git writes itself, which aren't the author's to format.
_GIT_WRITTEN = re.compile(r"(Merge |Revert \"|fixup! |squash! |amend! )")
_AUTOSQUASH = re.compile(r"(fixup|squash|amend)! ")


def _lines(message: str) -> list[str]:
    """The message as git will store it: comment lines dropped, trailing blanks trimmed."""
    lines = [line.rstrip() for line in message.splitlines() if not line.startswith("#")]
    while lines and not lines[-1]:
        lines.pop()
    return lines


def check_commit_message(message: str, *, strict: bool = False) -> list[str]:
    """Every way `message` breaks the conventions; empty when it follows them.

    `strict` also refuses `fixup!` and `squash!` commits, which are fine locally but must be
    squashed before they land on `main`.
    """
    lines = _lines(message)
    if not lines:
        return ["the message is empty"]
    header = lines[0]
    if _GIT_WRITTEN.match(header):
        if strict and _AUTOSQUASH.match(header):
            return [f"squash {header.split()[0]} commits before merging"]
        return []

    problems: list[str] = []
    match = _HEADER.fullmatch(header)
    if match is None or match["type"] not in TYPES:
        allowed = ", ".join(TYPES)
        return [f"the header must be `<type>(<scope>): <description>`, with a type from: {allowed}"]
    if match["scope"] is not None and not _SCOPE.fullmatch(match["scope"]):
        problems.append("the scope must be lowercase words joined by hyphens, like `engine`")
    description = match["description"].strip()
    if not description:
        problems.append("the description after `: ` is empty")
    elif description.endswith("."):
        problems.append("the description doesn't end with a period")
    if len(header) > MAX_HEADER:
        problems.append(f"the header is {len(header)} characters; keep it to {MAX_HEADER}")
    if len(lines) > 1 and lines[1]:
        problems.append("leave a blank line between the header and the body")
    return problems


def check_branch_name(name: str) -> list[str]:
    """Every way `name` breaks the branch conventions; empty when it follows them."""
    if name in LONG_LIVED_BRANCHES or RELEASE_BRANCH.fullmatch(name):
        return []
    match = _BRANCH.fullmatch(name)
    if match is None or match["type"] not in TYPES:
        allowed = ", ".join(TYPES)
        return [
            f"branch {name!r} must be `<type>/<short-description>`, lowercase words joined by "
            f"hyphens, with a type from: {allowed}"
        ]
    return []


def _git(*args: str) -> str:
    return subprocess.run(
        ["git", *args], check=True, capture_output=True, text=True, encoding="utf-8"
    ).stdout


def _report(problems: list[str], what: str) -> int:
    for problem in problems:
        print(f"{what}: {problem}", file=sys.stderr)
    return 1 if problems else 0


def main(argv: list[str]) -> int:
    match argv:
        case ["commit-msg", path]:
            message = Path(path).read_text(encoding="utf-8")
            status = _report(check_commit_message(message), "commit message")
            if status:
                print("See docs/contributing/git.md.", file=sys.stderr)
            return status
        case ["message", text]:
            return _report(check_commit_message(text, strict=True), "message")
        case ["branch"]:
            return _report(check_branch_name(_git("branch", "--show-current").strip()), "branch")
        case ["branch", name]:
            return _report(check_branch_name(name), "branch")
        case ["range", rev_range]:
            status = 0
            for sha in _git("rev-list", "--no-merges", rev_range).split():
                message = _git("log", "-1", "--format=%B", sha)
                status |= _report(check_commit_message(message, strict=True), f"commit {sha[:8]}")
            return status
        case _:
            print(__doc__, file=sys.stderr)
            return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

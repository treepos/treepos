"""Each test file is where docs/contributing/testing.md says it goes, by what it tests."""

from pathlib import Path

import pytest

TESTS = Path(__file__).parent
CODE = TESTS.parent / "src" / "treepos"
# What tests no one module of treepos's, each in a place the table names or with its reason.
ELSEWHERE = {
    "catalogue/test_composition.py",  # every kind the catalogue ships, written every way it may be
    "contracts/test_each_setting.py",  # holds the contracts themselves to their lists of settings
    "phases/compile/test_refs.py",  # a walk: reading and building a tree through its refs
    "scripts/test_conventions.py",  # a module of scripts/, not of treepos
    "scripts/test_mutate.py",  # likewise
    "scripts/test_template_pins.py",  # likewise
    "templates/test_workflows.py",  # the workflow templates, which only work as a pair
    "test_cases.py",
    "test_layout.py",
}
SANDBOX = "from tests.support.sandbox import"
FILES = sorted(path.relative_to(TESTS).as_posix() for path in TESTS.rglob("test_*.py"))


def is_placed(file: str) -> bool:
    """Whether `file`, by its path, tests a module, a package that holds code, or a helper."""
    folder, name = Path(file).parent, Path(file).stem.removeprefix("test_")
    if folder == Path("scenarios"):
        return True
    if folder == Path("support"):
        return (TESTS / folder / f"{name}.py").is_file() or (TESTS / folder / name).is_dir()
    if folder.is_relative_to("adapters/github_api"):
        name = name.removesuffix("_sandbox")
    package = name == folder.name and (CODE / folder / "__init__.py").is_file()
    return package or (CODE / folder / f"{name}.py").is_file()


@pytest.mark.parametrize("file", [file for file in FILES if file not in ELSEWHERE])
def test_a_test_file_is_named_and_placed_for_what_it_tests(file: str) -> None:
    assert is_placed(file), "see Where a test goes, in docs/contributing/testing.md"


def test_a_sandbox_test_is_named_as_one_and_nothing_else_is() -> None:
    lines = {file: (TESTS / file).read_text("utf-8").splitlines() for file in FILES}
    uses = {file for file in FILES if any(line.startswith(SANDBOX) for line in lines[file])}
    assert uses == {file for file in FILES if file.endswith("_sandbox.py")}


def test_each_file_placed_for_a_reason_of_its_own_is_there() -> None:
    assert set(FILES) >= ELSEWHERE

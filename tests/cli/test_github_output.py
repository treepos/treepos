"""A command's outputs for the workflow: `name=value` lines added to the file, or nothing."""

from pathlib import Path

import pytest

from treepos.cli.github_output import flag, write_outputs
from treepos.cli.out import OutError


def test_each_output_is_a_line_added_to_what_the_file_holds(tmp_path: Path) -> None:
    path = tmp_path / "out"
    write_outputs(path, {"changes": "true"})
    write_outputs(path, {"complete": "false", "other": "x"})
    assert path.read_text(encoding="utf-8") == "changes=true\ncomplete=false\nother=x\n"


def test_with_no_file_named_nothing_is_written(tmp_path: Path) -> None:
    write_outputs(None, {"changes": "true"})
    assert list(tmp_path.iterdir()) == []


def test_a_file_that_cant_be_written_says_so(tmp_path: Path) -> None:
    with pytest.raises(OutError, match="outputs can't be written"):
        write_outputs(tmp_path / "missing" / "out", {"changes": "true"})


def test_a_yes_or_no_is_written_as_a_workflow_compares_it() -> None:
    assert (flag(True), flag(False)) == ("true", "false")

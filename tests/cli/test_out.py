"""Writing a command's result: JSON in UTF-8, to a file or to stdout, or an error saying why not."""

import json
from pathlib import Path

import pytest

from treepos.cli.out import OutError, append, write


def test_a_result_is_written_to_its_file_as_utf8_json_ending_in_a_newline(tmp_path: Path) -> None:
    write({"summary": "Équipe"}, str(tmp_path / "plan.json"))
    data = (tmp_path / "plan.json").read_bytes()
    assert data.endswith(b"\n")
    assert json.loads(data.decode("utf-8")) == {"summary": "Équipe"}
    assert "Équipe".encode() in data


def test_a_dash_writes_it_to_stdout(capfdbinary: pytest.CaptureFixture[bytes]) -> None:
    write({"command": "plan"}, "-")
    assert json.loads(capfdbinary.readouterr().out) == {"command": "plan"}


def test_a_file_that_cant_be_written_is_an_error_naming_it(tmp_path: Path) -> None:
    with pytest.raises(OutError, match="can't be written"):
        write({}, str(tmp_path / "missing" / "plan.json"))


def test_text_is_added_to_what_the_file_holds_in_utf8(tmp_path: Path) -> None:
    path = tmp_path / "summary.md"
    path.write_bytes(b"Running treepos\n")
    append(path, "Équipe\n", "summary")
    assert path.read_bytes() == "Running treepos\nÉquipe\n".encode()


def test_text_that_cant_be_added_is_an_error_naming_what_it_is(tmp_path: Path) -> None:
    with pytest.raises(OutError, match="the summary can't be written to"):
        append(tmp_path / "missing" / "summary.md", "text", "summary")

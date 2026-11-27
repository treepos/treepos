"""Writing a command's result: JSON in UTF-8, to a file or to stdout, or an error saying why not."""

import json
from pathlib import Path

import pytest

from treepos.cli.out import OutError, write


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

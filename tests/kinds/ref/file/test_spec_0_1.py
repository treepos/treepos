"""`ref/file` 0.1: a path relative to the file the ref is written in."""

import pytest
from pydantic import ValidationError

from treepos.kinds.ref.file.spec_0_1 import RefFileSpec0_1


@pytest.mark.parametrize("file", ["docs.yaml", "./repos/docs.yaml", "../shared/teams.yaml"])
def test_a_file_is_a_relative_path(file: str) -> None:
    assert RefFileSpec0_1.model_validate({"file": file}).file == file


@pytest.mark.parametrize(
    ("file", "problem"),
    [
        ("/etc/x.yaml", "must be a relative path"),
        ("a\\b.yaml", "must be a relative path"),
        ("", "must be a relative path"),
        (".", "names a folder"),
        ("repos/", "names a folder"),
    ],
)
def test_an_absolute_path_or_a_folder_is_refused(file: str, problem: str) -> None:
    with pytest.raises(ValidationError, match=problem):
        RefFileSpec0_1.model_validate({"file": file})

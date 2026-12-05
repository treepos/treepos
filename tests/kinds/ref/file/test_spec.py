"""`ref/file`: a path relative to the file the ref is written in, as `core/files` reads one."""

import pytest
from pydantic import ValidationError

from treepos.kinds.ref.file.spec import RefFileSpec


def test_a_file_is_a_relative_path() -> None:
    assert (
        RefFileSpec.model_validate({"file": "../shared/teams.yaml"}).file == "../shared/teams.yaml"
    )


@pytest.mark.parametrize("file", ["/etc/x.yaml", "repos/"], ids=["absolute", "a folder"])
def test_a_path_core_files_refuses_is_refused_at_the_field(file: str) -> None:
    with pytest.raises(ValidationError) as refused:
        RefFileSpec.model_validate({"file": file})
    assert [error["loc"] for error in refused.value.errors()] == [("file",)]

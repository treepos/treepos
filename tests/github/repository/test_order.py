"""A repo's operations that write a mark wait for the mark properties."""

from treepos.github.mark_properties.order import DEFINED
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RestoreRepo,
    SetMarks,
    UpdateRepo,
)
from treepos.github.repository.order import needs

MARKS = Marks("1", "1", "api")


def test_each_operation_writing_a_mark_needs_the_properties_defined_and_no_other() -> None:
    assert needs(CreateRepo(Repo("api", marks=MARKS))) == (DEFINED,)
    assert needs(SetMarks("api", MARKS, {"id": 9})) == (DEFINED,)
    assert needs(ArchiveRepo("api", MARKS, {"id": 9})) == (DEFINED,)
    assert needs(CreateRepo(Repo("api"))) == ()
    assert needs(UpdateRepo("api", {"name": "b"}, {"id": 9})) == ()
    assert needs(RestoreRepo("api", {"id": 9})) == ()

"""A repo's operations that write a mark wait for the mark properties."""

from tests.support.repo import MARKS, repo

from treepos.github.mark_properties.order import DEFINED
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RestoreRepo,
    SetMarks,
    UpdateRepo,
)
from treepos.github.repository.order import needs


def test_each_operation_writing_a_mark_needs_the_properties_defined_and_no_other() -> None:
    assert needs(CreateRepo(repo("api", marks=MARKS))) == (DEFINED,)
    assert needs(SetMarks("api", MARKS, {"id": 9})) == (DEFINED,)
    assert needs(ArchiveRepo("api", MARKS, {"id": 9})) == (DEFINED,)
    assert needs(CreateRepo(repo("api"))) == ()
    assert needs(UpdateRepo("api", {"name": "b"}, {"id": 9})) == ()
    assert needs(RestoreRepo("api", {"id": 9})) == ()

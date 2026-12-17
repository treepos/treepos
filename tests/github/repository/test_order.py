"""A repo's operations that write a mark wait for the mark properties, and for the repo that owns it
where the plan makes that repo."""

from dataclasses import replace

from tests.support.repo import MARKS, VALUES, repo

from treepos.github.mark_properties.order import DEFINED
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RestoreRepo,
    SetProperties,
    UpdateRepo,
)
from treepos.github.repository.order import needs, provides
from treepos.github.repository.owner import PendingOwner
from treepos.github.repository.property_values import values_of


def test_each_operation_writing_a_mark_needs_the_properties_defined_and_no_other() -> None:
    assert needs(CreateRepo(repo("api"), VALUES)) == (DEFINED,)
    assert needs(SetProperties("api", VALUES, {"id": 9})) == (DEFINED,)
    assert needs(ArchiveRepo("api", VALUES, {"id": 9})) == (DEFINED,)
    assert needs(CreateRepo(repo("api"))) == ()
    assert needs(UpdateRepo("api", {"name": "b"}, {"id": 9})) == ()
    assert needs(RestoreRepo("api", {"id": 9})) == ()


def test_marks_whose_owner_the_plan_makes_wait_for_it_and_a_create_provides_its_repo() -> None:
    owned = values_of(replace(MARKS, owner=PendingOwner("Data")))
    assert provides(CreateRepo(repo("Data"), VALUES)) == (("repository", "data"),)
    assert needs(CreateRepo(repo("etl"), owned)) == (DEFINED, ("repository", "data"))
    assert needs(SetProperties("etl", owned, {"id": 9})) == (DEFINED, ("repository", "data"))
    assert provides(UpdateRepo("Data", {"has_wiki": True}, {"id": 9})) == ()


def test_a_rename_a_change_of_visibility_a_restore_and_marks_written_provide_the_repo() -> None:
    assert provides(UpdateRepo("Data", {"name": "B"}, {"id": 9})) == (("repository", "b"),)
    assert provides(UpdateRepo("Data", {"visibility": "public"}, {})) == (("repository", "data"),)
    assert provides(RestoreRepo("Data", {"id": 9})) == (("repository", "data"),)
    assert provides(SetProperties("Data", VALUES, {"id": 9})) == (("repository", "data"),)

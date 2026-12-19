"""The catalogue the engine ships."""

from typing import Any

from treepos.catalogue import CATALOGUE, OBJECT_TYPES
from treepos.github.mark_properties.definitions import DEFINITIONS
from treepos.github.mark_properties.operations import DefineMarkProperties
from treepos.github.org_member.operations import Invite
from treepos.github.organization.operations import UpdateOrg
from treepos.github.repository.operations import ArchiveRepo
from treepos.github.ruleset.model import Ruleset
from treepos.github.ruleset.operations import CreateRuleset
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam
from treepos.github.team_access.operations import Grant
from treepos.github.team_member.operations import Add

# One operation of each object type, so a type added to the catalogue is made to add its own.
OPERATIONS: dict[str, Any] = {
    "mark_properties": DefineMarkProperties(DEFINITIONS),
    "organization": UpdateOrg({"blog": "https://acme.test"}, {"blog": ""}),
    "repository": ArchiveRepo("docs", {"treepos_status": "removed"}, {"id": 3}),
    "team": CreateTeam(Team(name="devs", privacy="closed")),
    "org_member": Invite(7, "member"),
    "team_member": Add("devs", 7),
    "team_access": Grant("docs", "devs", "write"),
    "ruleset": CreateRuleset(Ruleset("docs", "treepos branch: main", ("refs/heads/main",))),
}


def test_the_shipped_catalogue_holds_the_revision_kinds() -> None:
    assert {"revision", "revision/branch", "revision/commit"} <= set(CATALOGUE.kinds)


def test_each_object_type_is_named_by_its_key() -> None:
    assert {name: each.name for name, each in OBJECT_TYPES.items()} == {
        name: name for name in OBJECT_TYPES
    }


def test_every_object_type_has_an_operation_here_to_describe() -> None:
    assert set(OPERATIONS) == set(OBJECT_TYPES)


def test_every_object_types_operations_are_described_as_its_own_kind() -> None:
    # Apply reads an operation back by its target's kind, so a plan names the type's own.
    kinds = {
        name: each.describe(OPERATIONS[name], "acme").target["kind"]
        for name, each in OBJECT_TYPES.items()
    }
    assert kinds == {name: name for name in OBJECT_TYPES}

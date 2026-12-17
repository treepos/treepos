"""Reconciling teams, org members and team members together against the in-memory GitHub, with
only their three types in the catalogue.

Each plan is verified, each operation's precondition checked, and applied by the apply phase; it
applies every operation, and a second reconcile plans nothing.
"""

from dataclasses import replace
from typing import Any

import pytest
from tests.support.repo import RUN
from tests.support.team_models import team_model, wanted_team

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.tables import writers
from treepos.core.paths import NodePath
from treepos.framework.run import Run
from treepos.framework.tree import Wanted
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.object_type import ORG_MEMBER_TYPE
from treepos.github.org_member.operations import Remove as RemoveFromOrg
from treepos.github.team.model import Team
from treepos.github.team.object_type import TEAM_TYPE
from treepos.github.team.operations import CreateTeam, DeleteTeam, UpdateTeam
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.object_type import TEAM_MEMBER_TYPE
from treepos.github.team_member.operations import Demote
from treepos.github.team_member.operations import Remove as RemoveFromTeam
from treepos.phases.apply.runner import apply
from treepos.phases.observe.runner import observe
from treepos.phases.reconcile.plan import Plan
from treepos.phases.reconcile.runner import reconcile
from treepos.phases.verify.runner import verify
from treepos.pipeline.memory_github import readers
from treepos.ports.github import Reader

ACME = NodePath(("acme",))
# Repos are what a tree places and none are read here, so who places them is never looked at.
NO_REPOS = Run(NodePath(("acme",)))
TYPES = {t.name: t for t in (TEAM_TYPE, ORG_MEMBER_TYPE, TEAM_MEMBER_TYPE)}
DEVS = team_model("devs")
ALICE, BOB = OrgMember(7, "member"), OrgMember(8, "member")


def want(name: str, *, former: tuple[str, ...] = ()) -> Wanted[Any]:
    return wanted_team(name, ACME, former=former)


def member(account: int) -> Wanted[Any]:
    return Wanted(ORG_MEMBER_TYPE, OrgMember(account, "member"), ACME)


def owner(account: int) -> Wanted[Any]:
    return Wanted(ORG_MEMBER_TYPE, OrgMember(account, "owner"), ACME)


def in_team(slug: str, account: int) -> Wanted[Any]:
    return Wanted(TEAM_MEMBER_TYPE, TeamMember(slug, account), ACME)


def plan_for(
    github: MemoryGitHub, wanted: list[Wanted[Any]], *, account: int | None = None
) -> Plan:
    snapshot = observe("acme", readers_of(github), run=RUN)
    assert snapshot.findings == ()
    outcome = reconcile(tuple(wanted), snapshot.value, TYPES, run=replace(RUN, account=account))
    assert outcome.findings == ()
    return outcome.value


def github_of(
    teams: tuple[Team, ...] = (),
    *in_teams: TeamMember,
    members: tuple[OrgMember, ...] = (ALICE, BOB),
    creator: int | None = None,
) -> MemoryGitHub:
    """The in-memory GitHub with these teams, members and team members, and the account that
    creates a team, if one does."""
    github = MemoryGitHub(orgs=["acme"], creator=creator)
    github.seed_teams("acme", teams)
    github.seed_members("acme", members)
    github.seed_team_members("acme", in_teams)
    return github


def test_a_team_and_its_members_are_made_from_nothing_each_member_invited_first() -> None:
    github = MemoryGitHub(orgs=["acme"])
    wanted = [in_team("devs", 7), want("devs"), member(7)]
    plan = plan_for(github, wanted)
    assert [p.type for p in plan.operations] == ["team", "org_member", "team_member"]
    assert apply_all(github, plan)
    assert plan_for(github, wanted).operations == ()


def test_a_teams_members_dont_make_it_a_parent_so_it_stays_secret() -> None:
    github = github_of((team_model("devs", privacy="secret"),), TeamMember("devs", 7))
    secret = wanted_team("devs", ACME, privacy="secret")
    assert plan_for(github, [secret, in_team("devs", 7), member(7), member(8)]).operations == ()


def test_a_team_nobody_declares_is_deleted_alone_as_github_deletes_its_members_with_it() -> None:
    github = github_of((DEVS,), TeamMember("devs", 7), TeamMember("devs", 8))
    plan = plan_for(github, [member(7), member(8)])
    assert [p.operation for p in plan.operations] == [
        DeleteTeam("devs", expect={"id": 1, "name": "devs", "privacy": "closed", "parent": None})
    ]
    assert apply_all(github, plan)


def test_someone_nobody_declares_leaves_the_org_alone_as_github_takes_them_out_of_teams() -> None:
    github = github_of((DEVS,), TeamMember("devs", 7), TeamMember("devs", 8))
    wanted = [want("devs"), member(8), in_team("devs", 8)]
    plan = plan_for(github, wanted)
    expect = {"role": "member", "pending": False}
    assert [p.operation for p in plan.operations] == [RemoveFromOrg(7, expect=expect)]
    assert apply_all(github, plan)
    assert plan_for(github, wanted).operations == ()


def test_a_team_renamed_keeps_its_members_so_only_the_rename_is_planned() -> None:
    github = github_of((DEVS,), TeamMember("devs", 7))
    wanted = [
        want("developers", former=("devs",)),
        member(7),
        member(8),
        in_team("developers", 7),
    ]
    plan = plan_for(github, wanted)
    assert [type(p.operation) for p in plan.operations] == [UpdateTeam]
    assert apply_all(github, plan)
    assert plan_for(github, wanted).operations == ()


@pytest.mark.parametrize("renamed", [False, True], ids=["in place", "in a renamed team"])
def test_a_maintainer_is_made_a_plain_member(renamed: bool) -> None:
    github = github_of((DEVS,), TeamMember("devs", 7, "maintainer"))
    slug = "developers" if renamed else "devs"
    wanted = [want(slug, former=("devs",)), member(7), member(8), in_team(slug, 7)]
    plan = plan_for(github, wanted)
    assert plan.operations[-1].operation == Demote(slug, 7, expect={"role": "maintainer"})
    assert apply_all(github, plan)
    assert plan_for(github, wanted).operations == ()


def test_a_team_created_as_an_account_that_isnt_in_it_is_left_by_that_account() -> None:
    github = github_of(creator=7)
    wanted = [want("devs"), member(7), member(8), in_team("devs", 8)]
    plan = plan_for(github, wanted, account=7)
    assert plan.operations[-1].operation == RemoveFromTeam("devs", 7, expect={"role": "maintainer"})
    assert 0 in plan.operations[-1].needs  # after the team's create
    assert plan.operations[-1].verified is False  # GitHub makes it with the team: none to check
    assert apply_all(github, plan)
    assert plan_for(github, wanted, account=7).operations == ()


def test_a_team_created_as_an_account_in_it_makes_that_account_a_plain_member() -> None:
    github = github_of(creator=7)
    wanted = [want("devs"), member(7), member(8), in_team("devs", 7)]
    plan = plan_for(github, wanted, account=7)
    assert [p.operation for p in plan.operations][1:] == [
        Demote("devs", 7, expect={"role": "maintainer"})
    ]
    assert plan.operations[1].needs == (0,)
    assert plan.operations[1].verified is False
    assert apply_all(github, plan)
    assert plan_for(github, wanted, account=7).operations == ()


def test_a_team_created_by_an_owner_in_it_needs_nothing_more_as_owners_read_as_plain() -> None:
    github = github_of(members=(OrgMember(7, "owner"), BOB), creator=7)
    wanted = [want("devs"), owner(7), member(8), in_team("devs", 7)]
    plan = plan_for(github, wanted, account=7)
    assert [type(p.operation) for p in plan.operations] == [CreateTeam]
    assert apply_all(github, plan)
    assert plan_for(github, wanted, account=7).operations == ()


def apply_all(github: MemoryGitHub, plan: Plan) -> bool:
    outcome = apply(plan, verify(plan, TYPES, readers_of(github)), writers(github), run=RUN)
    assert outcome.findings == ()
    return outcome.value.complete


def readers_of(github: MemoryGitHub) -> dict[str, Reader[Any]]:
    """The in-memory GitHub's readers of the three types."""
    return {name: reader for name, reader in readers(github, NO_REPOS).items() if name in TYPES}

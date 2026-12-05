"""Reconciling teams against the in-memory GitHub: a plan run in its order converges.

Each plan is run as apply will run it, checking each operation's `expect` against what GitHub has
first. Then a second reconcile plans nothing.
"""

import pytest

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.teams import TeamsReader, TeamsWriter
from treepos.core.paths import NodePath
from treepos.framework.tree import Wanted
from treepos.github.team.model import Team
from treepos.github.team.object_type import TEAM_TYPE
from treepos.github.team.operations import CreateTeam
from treepos.phases.observe.runner import Snapshot
from treepos.phases.reconcile.plan import Plan
from treepos.phases.reconcile.runner import reconcile

ACME = NodePath(("acme",))


def team(name: str, parent: str | None = None, *, former: tuple[str, ...] = ()) -> Wanted[Team]:
    return Wanted(TEAM_TYPE, Team(name=name, privacy="closed", parent=parent), ACME, former)


def planned(github: MemoryGitHub, wanted: list[Wanted[Team]]) -> Plan:
    snapshot = Snapshot("acme", {"team": TeamsReader(github).read("acme")}, "free")
    outcome = reconcile(tuple(wanted), snapshot, {"team": TEAM_TYPE})
    assert outcome.findings == ()
    return outcome.value


def run(github: MemoryGitHub, plan: Plan) -> None:
    for each in plan.operations:
        operation = each.operation
        if not isinstance(operation, CreateTeam):
            live = github.teams("acme")[operation.slug]
            assert {k: getattr(live, k) for k in operation.expect} == operation.expect
        TeamsWriter(github).run("acme", operation)


ENG = Team(name="eng", privacy="closed", id=1)
DEVS = Team(name="devs", privacy="closed", parent="eng", id=2)

CASES: dict[str, tuple[tuple[Team, ...], list[Wanted[Team]]]] = {
    "a nested tree made from nothing, children first": (
        (),
        [team("web", "devs"), team("devs", "eng"), team("eng")],
    ),
    "a parent renamed under its children": (
        (ENG, DEVS),
        [team("Engineering Org", former=("eng",)), team("devs", "engineering-org")],
    ),
    "a parent removed with its children": ((ENG, DEVS), []),
    "a child moved out of a parent that's removed": ((ENG, DEVS), [team("devs")]),
    "a child moved out of a parent that's renamed, the child first": (
        (ENG, DEVS),
        [team("devs"), team("Engineering Org", former=("eng",))],
    ),
    "a team removed under a parent that's renamed": (
        (ENG, DEVS),
        [team("Engineering Org", former=("eng",))],
    ),
    "a child moved under a new parent": (
        (ENG, DEVS),
        [team("eng"), team("devs", "ops"), team("ops")],
    ),
}


@pytest.mark.parametrize(("seeded", "wanted"), CASES.values(), ids=CASES.keys())
def test_a_plan_run_in_order_leaves_nothing_to_plan(
    seeded: tuple[Team, ...], wanted: list[Wanted[Team]]
) -> None:
    github = MemoryGitHub(orgs=["acme"])
    github.seed_teams("acme", seeded)
    run(github, planned(github, wanted))
    assert planned(github, wanted).operations == ()
    slugs = {w.model.slug: w.model.parent for w in wanted}
    assert {slug: t.parent for slug, t in github.teams("acme").items()} == slugs

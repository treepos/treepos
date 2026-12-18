"""Reconciling teams against the in-memory GitHub: a plan run in its order converges.

Each plan is applied by the apply phase, which checks each operation's `expect` against what
GitHub has first. Then a second reconcile plans nothing, or what had to wait for the first.
"""

import pytest
from tests.support.repo import RUN
from tests.support.team_models import team_model, wanted_team

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.teams import TeamsReader, TeamsWriter
from treepos.core.paths import NodePath
from treepos.framework.tree import Wanted
from treepos.github.team.model import Team
from treepos.github.team.object_type import TEAM_TYPE
from treepos.phases.apply.runner import apply
from treepos.phases.observe.runner import Snapshot
from treepos.phases.reconcile.plan import Plan
from treepos.phases.reconcile.runner import reconcile
from treepos.phases.verify.runner import verify

ACME = NodePath(("acme",))


def want(name: str, parent: str | None = None, *, former: tuple[str, ...] = ()) -> Wanted[Team]:
    return wanted_team(name, ACME, parent=parent, former=former)


def plan_for(github: MemoryGitHub, wanted: list[Wanted[Team]]) -> Plan:
    snapshot = Snapshot("acme", {"team": TeamsReader(github).read("acme")})
    outcome = reconcile(tuple(wanted), snapshot, {"team": TEAM_TYPE}, run=RUN)
    assert outcome.findings == ()
    return outcome.value


def run(github: MemoryGitHub, plan: Plan) -> None:
    verified = verify(plan, {"team": TEAM_TYPE}, {"team": TeamsReader(github)})
    outcome = apply(plan, verified, {"team": TeamsWriter(github)}, run=RUN)
    assert (outcome.findings, outcome.value.complete) == ((), True)


ENG = team_model("eng", id=1)
DEVS = team_model("devs", parent="eng", id=2)
ENG_SECRET = team_model("eng", privacy="secret", id=1)

CASES: dict[str, tuple[tuple[Team, ...], list[Wanted[Team]]]] = {
    "a nested tree made from nothing, children first": (
        (),
        [want("web", "devs"), want("devs", "eng"), want("eng")],
    ),
    "a parent renamed under its children": (
        (ENG, DEVS),
        [
            want("Engineering Org", former=("eng",)),
            want("devs", "engineering-org"),
        ],
    ),
    "a parent removed with its children": ((ENG, DEVS), []),
    "a child moved out of a parent that's removed": ((ENG, DEVS), [want("devs")]),
    "a child moved out of a parent that's renamed, the child first": (
        (ENG, DEVS),
        [want("devs"), want("Engineering Org", former=("eng",))],
    ),
    "a team removed under a parent that's renamed": (
        (ENG, DEVS),
        [want("Engineering Org", former=("eng",))],
    ),
    "a child made under a parent that was secret, the child first": (
        (ENG_SECRET,),
        [want("devs", "eng"), want("eng")],
    ),
    "a child moved under a parent that was secret, the child first": (
        (ENG_SECRET, team_model("devs", id=2)),
        [want("devs", "eng"), want("eng")],
    ),
    "a child moved under a new parent": (
        (ENG, DEVS),
        [want("eng"), want("devs", "ops"), want("ops")],
    ),
}


@pytest.mark.parametrize(("seeded", "wanted"), CASES.values(), ids=CASES.keys())
def test_a_plan_run_in_order_leaves_nothing_to_plan(
    seeded: tuple[Team, ...], wanted: list[Wanted[Team]]
) -> None:
    github = MemoryGitHub(orgs=["acme"])
    github.seed_teams("acme", seeded)
    run(github, plan_for(github, wanted))
    assert plan_for(github, wanted).operations == ()
    slugs = {w.model.slug: w.model.parent for w in wanted}
    assert {slug: t.parent for slug, t in github.teams("acme").items()} == slugs


SECRET = wanted_team("eng", ACME, privacy="secret")
RENAMED = wanted_team("ops", ACME, privacy="secret", former=("eng",))


@pytest.mark.parametrize(
    "wanted",
    [[SECRET], [SECRET, want("devs")], [RENAMED]],
    ids=["child removed", "child moved out", "child removed, parent renamed"],
)
def test_a_team_is_made_secret_by_the_run_after_its_last_child_leaves(
    wanted: list[Wanted[Team]],
) -> None:
    github = MemoryGitHub(orgs=["acme"])
    github.seed_teams("acme", (ENG, DEVS))
    slug = wanted[0].model.slug
    run(github, plan_for(github, wanted))
    assert github.teams("acme")[slug].privacy == "closed"
    run(github, plan_for(github, wanted))
    assert github.teams("acme")[slug].privacy == "secret"


def test_what_the_plan_does_to_a_team_under_a_parent_it_renames_isnt_verified() -> None:
    github = MemoryGitHub(orgs=["acme"])
    github.seed_teams("acme", (ENG, DEVS))
    plan = plan_for(github, [want("Engineering Org", former=("eng",))])
    assert [(type(p.operation).__name__, p.verified) for p in plan.operations] == [
        ("UpdateTeam", True),  # the rename, checked against the team as it is
        ("DeleteTeam", False),  # devs, whose parent the rename changes
    ]

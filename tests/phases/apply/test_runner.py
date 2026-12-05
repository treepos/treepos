"""Apply: each operation in the plan's order, its precondition re-read first, then written.

Run against the in-memory GitHub, whose writer keeps GitHub's rules, so what GitHub would refuse
is refused here too.
"""

from collections.abc import Mapping

from tests.support.team_models import team_model

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.teams import TeamsReader, TeamsWriter
from treepos.core.codes import Code
from treepos.core.outcome import Outcome
from treepos.core.paths import NodePath
from treepos.github.team.model import Team
from treepos.github.team.object_type import TEAM_TYPE
from treepos.github.team.operations import CreateTeam, DeleteTeam, TeamOperation, UpdateTeam
from treepos.github.team.type_name import TYPE_NAME
from treepos.phases.apply.runner import Applied, Status, apply
from treepos.phases.reconcile.plan import Plan, Planned
from treepos.ports.github import Reader, ReadError

ACME = NodePath(("acme",))
ENG = team_model("eng")


def github(*teams: Team) -> MemoryGitHub:
    store = MemoryGitHub(orgs=["acme"])
    store.seed_teams("acme", teams)
    return store


def plan_for(
    *operations: TeamOperation, needs: Mapping[int, tuple[int, ...]] | None = None
) -> Plan:
    steps = tuple(
        Planned(TYPE_NAME, op, ACME, needs=(needs or {}).get(i, ()))
        for i, op in enumerate(operations)
    )
    return Plan("acme", steps)


def run(store: MemoryGitHub, plan: Plan, reader: Reader[Team] | None = None) -> Outcome[Applied]:
    readers: dict[str, Reader[Team]] = {TYPE_NAME: reader or TeamsReader(store)}
    writers = {TYPE_NAME: TeamsWriter(store)}
    return apply(plan, {TYPE_NAME: TEAM_TYPE}, readers, writers, root=ACME)


def statuses(outcome: Outcome[Applied]) -> list[Status]:
    return [step.status for step in outcome.value.steps]


def test_each_operation_is_written_in_order() -> None:
    store = github()
    plan = plan_for(CreateTeam(ENG), CreateTeam(team_model("devs", parent="eng")))
    outcome = run(store, plan)
    assert statuses(outcome) == [Status.APPLIED, Status.APPLIED]
    assert (outcome.findings, outcome.value.complete) == ((), True)
    assert list(store.teams("acme")) == ["eng", "devs"]


SEEN = {"id": 1, "name": "eng", "privacy": "closed", "parent": None}


def test_an_operation_whose_precondition_changed_is_skipped_and_reported() -> None:
    store = github(ENG)
    stale = UpdateTeam("eng", changes={"privacy": "secret"}, expect=SEEN | {"privacy": "secret"})
    outcome = run(store, plan_for(stale))
    assert statuses(outcome) == [Status.SKIPPED]
    [finding] = outcome.findings
    assert (finding.code, finding.node) == (Code.PRECONDITION_FAILED, ACME)
    assert finding.params["operation"] == "1"
    assert "privacy" in finding.params["reason"]  # what changed, which the skipped step says too
    assert outcome.value.steps[0].reason == finding.params["reason"]
    assert store.teams("acme")["eng"].privacy == "closed"


def test_a_write_github_refuses_fails_is_reported_and_the_rest_still_run() -> None:
    store = github(ENG)
    refused = CreateTeam(team_model("devs", privacy="secret", parent="eng"))  # secret can't nest
    outcome = run(store, plan_for(refused, CreateTeam(team_model("ops"))))
    assert statuses(outcome) == [Status.FAILED, Status.APPLIED]
    [finding] = outcome.findings
    assert finding.code is Code.APPLY_ERROR
    assert finding.params["operation"] == "1"
    assert outcome.value.complete is False


def test_an_operation_whose_needs_werent_applied_is_skipped() -> None:
    store = github(ENG)
    refused = CreateTeam(team_model("devs", privacy="secret", parent="eng"))
    child = CreateTeam(team_model("web", parent="devs"))
    outcome = run(store, plan_for(refused, child, needs={1: (0,)}))
    assert statuses(outcome) == [Status.FAILED, Status.SKIPPED]
    assert outcome.value.steps[1].reason == "operation 1, which it needs, wasn't applied"
    assert "web" not in store.teams("acme")


class OutageOnce:
    """A reader whose first read fails, as one page GitHub couldn't serve would."""

    def __init__(self, store: MemoryGitHub) -> None:
        self.reader, self.failed = TeamsReader(store), False

    def read(self, org: str) -> Mapping[str, Team]:
        if not self.failed:
            self.failed = True
            raise ReadError("GitHub answered 503")
        return self.reader.read(org)


def test_an_operation_whose_live_state_cant_be_read_is_skipped_never_written_blind() -> None:
    store = github(ENG)
    plan = plan_for(DeleteTeam("eng", expect=SEEN), CreateTeam(team_model("ops")))
    outcome = run(store, plan, reader=OutageOnce(store))
    assert statuses(outcome) == [Status.SKIPPED, Status.APPLIED]
    assert outcome.value.steps[0].reason == "live state couldn't be read: GitHub answered 503"
    assert outcome.findings == ()
    assert "eng" in store.teams("acme")


def test_skipping_carries_down_a_chain_and_leaves_what_doesnt_depend_on_it() -> None:
    store = github(ENG)
    refused = CreateTeam(team_model("devs", privacy="secret", parent="eng"))
    web = CreateTeam(team_model("web", parent="devs"))
    ops = CreateTeam(team_model("ops"))
    app = CreateTeam(team_model("app", parent="web"))
    outcome = run(store, plan_for(refused, web, ops, app, needs={1: (0,), 3: (1, 2)}))
    assert statuses(outcome) == [Status.FAILED, Status.SKIPPED, Status.APPLIED, Status.SKIPPED]
    assert outcome.value.steps[3].reason == "operation 2, which it needs, wasn't applied"


def test_a_removals_finding_is_about_the_node_apply_was_given() -> None:
    store = github(ENG)
    stale = DeleteTeam("eng", expect=SEEN | {"privacy": "secret"})
    outcome = apply(
        Plan("acme", (Planned(TYPE_NAME, stale, None),)),
        {TYPE_NAME: TEAM_TYPE},
        {TYPE_NAME: TeamsReader(store)},
        {TYPE_NAME: TeamsWriter(store)},
        root=ACME,
    )
    assert [(f.code, f.node) for f in outcome.findings] == [(Code.PRECONDITION_FAILED, ACME)]


def test_a_plan_applied_twice_writes_nothing_the_second_time() -> None:
    store = github(ENG)
    plan = plan_for(CreateTeam(team_model("ops")), DeleteTeam("eng", expect=SEEN))
    run(store, plan)
    after = dict(store.teams("acme"))
    again = run(store, plan)
    assert statuses(again) == [Status.SKIPPED, Status.SKIPPED]
    assert store.teams("acme") == after

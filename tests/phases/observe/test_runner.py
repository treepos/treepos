"""Observe: reading what GitHub has of each object type, and the org's plan, and never taking a
failed read as empty."""

from collections.abc import Mapping

from treepos.adapters.memory_github.plan import PlanReader
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.teams import TeamsReader
from treepos.core.codes import Code
from treepos.core.live import Unknown
from treepos.core.paths import NodePath
from treepos.github.team.model import Team
from treepos.phases.observe.runner import observe
from treepos.ports.github import Reader, ReadError

ROOT = NodePath(("acme",))
FREE = PlanReader(MemoryGitHub(orgs=["acme"]))  # an org on GitHub Free, as a new one is


class Failing:
    """A reader whose read fails, as a page GitHub couldn't serve would."""

    def read(self, org: str) -> Mapping[str, Team]:
        raise ReadError("GitHub answered 502 on page 2")

    def plan(self, org: str) -> str | None:
        raise ReadError("acme's plan can't be read: 502")


def test_each_types_live_objects_are_read_by_address() -> None:
    github = MemoryGitHub(orgs=["acme"])
    github.seed_teams("acme", [Team(name="devs", privacy="secret")])
    outcome = observe("acme", {"team": TeamsReader(github)}, FREE, root=ROOT)
    assert (outcome.findings, outcome.value.org) == ((), "acme")
    teams = outcome.value.live["team"]
    assert not isinstance(teams, Unknown)
    assert list(teams) == ["devs"]


def test_an_org_with_none_of_a_type_reads_as_none_not_unknown() -> None:
    outcome = observe("acme", {"team": TeamsReader(MemoryGitHub(orgs=["acme"]))}, FREE, root=ROOT)
    assert (outcome.value.live["team"], outcome.findings) == ({}, ())


def test_a_failed_read_doesnt_stop_the_others() -> None:
    github = MemoryGitHub(orgs=["acme"])
    readers: dict[str, Reader[Team]] = {"broken": Failing(), "team": TeamsReader(github)}
    outcome = observe("acme", readers, FREE, root=ROOT)
    assert isinstance(outcome.value.live["broken"], Unknown)
    assert outcome.value.live["team"] == {}


def test_a_read_that_fails_is_unknown_never_empty_and_holds_the_org() -> None:
    readers: dict[str, Reader[Team]] = {"team": Failing()}
    outcome = observe("acme", readers, FREE, root=ROOT)
    assert outcome.value.live["team"] == Unknown("GitHub answered 502 on page 2")
    [finding] = outcome.findings
    assert (finding.code, finding.node) == (Code.LIVE_UNREADABLE, ROOT)
    reason = "GitHub answered 502 on page 2"
    assert finding.summary == f"the org's teams couldn't be read, so none is planned: {reason}"


def test_the_orgs_plan_is_read_as_github_names_it() -> None:
    github = MemoryGitHub(orgs=["acme"])
    github.plans["acme"] = "team"
    assert observe("acme", {}, PlanReader(github), root=ROOT).value.plan == "team"
    assert observe("acme", {}, FREE, root=ROOT).value.plan == "free"


def test_a_plan_the_account_cant_see_is_unknown_and_holds_nothing() -> None:
    github = MemoryGitHub(orgs=["acme"])
    github.plans["acme"] = None
    outcome = observe("acme", {}, PlanReader(github), root=ROOT)
    assert (outcome.value.plan, outcome.findings) == (
        Unknown("the account reading can't see it"),
        (),
    )


def test_a_plan_that_cant_be_read_is_unknown_saying_why_and_holds_nothing() -> None:
    outcome = observe("acme", {}, Failing(), root=ROOT)
    assert (outcome.value.plan, outcome.findings) == (
        Unknown("acme's plan can't be read: 502"),
        (),
    )

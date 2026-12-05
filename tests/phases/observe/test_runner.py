"""Observe: reading what GitHub has of each object type, and never taking a failed read as empty."""

from collections.abc import Mapping

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.teams import TeamsReader
from treepos.core.codes import Code
from treepos.core.live import Unknown
from treepos.core.paths import NodePath
from treepos.github.team.model import Team
from treepos.phases.observe.runner import observe
from treepos.ports.github import Reader, ReadError

ROOT = NodePath(("acme",))


class Failing:
    """A reader whose read fails, as a page GitHub couldn't serve would."""

    def read(self, org: str) -> Mapping[str, Team]:
        raise ReadError("GitHub answered 502 on page 2")


def test_each_types_live_objects_are_read_by_address() -> None:
    github = MemoryGitHub(orgs=["acme"])
    github.seed_teams("acme", [Team(name="devs", privacy="secret")])
    outcome = observe("acme", {"team": TeamsReader(github)}, root=ROOT)
    assert (outcome.findings, outcome.value.org) == ((), "acme")
    teams = outcome.value.live["team"]
    assert not isinstance(teams, Unknown)
    assert list(teams) == ["devs"]


def test_an_org_with_none_of_a_type_reads_as_none_not_unknown() -> None:
    outcome = observe("acme", {"team": TeamsReader(MemoryGitHub(orgs=["acme"]))}, root=ROOT)
    assert (outcome.value.live["team"], outcome.findings) == ({}, ())


def test_a_failed_read_doesnt_stop_the_others() -> None:
    github = MemoryGitHub(orgs=["acme"])
    readers: dict[str, Reader[Team]] = {"broken": Failing(), "team": TeamsReader(github)}
    outcome = observe("acme", readers, root=ROOT)
    assert isinstance(outcome.value.live["broken"], Unknown)
    assert outcome.value.live["team"] == {}


def test_a_read_that_fails_is_unknown_never_empty_and_holds_the_org() -> None:
    readers: dict[str, Reader[Team]] = {"team": Failing()}
    outcome = observe("acme", readers, root=ROOT)
    assert outcome.value.live["team"] == Unknown("GitHub answered 502 on page 2")
    [finding] = outcome.findings
    assert (finding.code, finding.node) == (Code.LIVE_UNREADABLE, ROOT)
    reason = "GitHub answered 502 on page 2"
    assert finding.summary == f"type team couldn't be read, so nothing of it is planned: {reason}"

"""Observe: reading what GitHub has of each object type, and never taking a failed read as empty."""

from collections.abc import Mapping
from dataclasses import dataclass

from treepos.core.codes import Code
from treepos.core.live import Unknown
from treepos.core.paths import NodePath
from treepos.phases.observe.runner import observe
from treepos.ports.github import Reader, ReadError

ROOT = NodePath(("acme",))


@dataclass(frozen=True)
class Dir:
    """A toy object: a directory, told apart by its name."""

    name: str


class Listing:
    """A reader of the dirs it's given, as a page GitHub served would be."""

    def __init__(self, *dirs: Dir) -> None:
        self.dirs = {each.name: each for each in dirs}

    def read(self, org: str) -> Mapping[str, Dir]:
        return self.dirs


class Failing:
    """A reader whose read fails, as a page GitHub couldn't serve would."""

    def read(self, org: str) -> Mapping[str, Dir]:
        raise ReadError("GitHub answered 502 on page 2")


def test_each_types_live_objects_are_read_by_address() -> None:
    outcome = observe("acme", {"dir": Listing(Dir("docs"))}, root=ROOT)
    assert (outcome.findings, outcome.value.org) == ((), "acme")
    dirs = outcome.value.live["dir"]
    assert not isinstance(dirs, Unknown)
    assert list(dirs) == ["docs"]


def test_an_org_with_none_of_a_type_reads_as_none_not_unknown() -> None:
    outcome = observe("acme", {"dir": Listing()}, root=ROOT)
    assert (outcome.value.live["dir"], outcome.findings) == ({}, ())


def test_a_failed_read_doesnt_stop_the_others() -> None:
    readers: dict[str, Reader[Dir]] = {"broken": Failing(), "dir": Listing(Dir("docs"))}
    outcome = observe("acme", readers, root=ROOT)
    assert isinstance(outcome.value.live["broken"], Unknown)
    assert outcome.value.live["dir"] == {"docs": Dir("docs")}


def test_a_read_that_fails_is_unknown_never_empty_and_holds_the_org() -> None:
    outcome = observe("acme", {"dir": Failing()}, root=ROOT)
    assert outcome.value.live["dir"] == Unknown("GitHub answered 502 on page 2")
    [finding] = outcome.findings
    assert (finding.code, finding.node) == (Code.LIVE_UNREADABLE, ROOT)
    assert dict(finding.params) == {"type": "dir", "reason": "GitHub answered 502 on page 2"}

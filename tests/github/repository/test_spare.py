"""The runner repo, found by the ID the run is told among the repos read, is never removed; told
none, a warning says none is spared, and kept with no node declaring it, that it's undeclared."""

from dataclasses import replace

import pytest
from tests.support.repo import RUN, TREE_ID, repo

from treepos.core.codes import Code
from treepos.framework.notice import Notice
from treepos.framework.object_type import Spared
from treepos.framework.tree import Wanted
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo
from treepos.github.repository.object_type import REPOSITORY_TYPE
from treepos.github.repository.operations import ArchiveRepo
from treepos.github.repository.owner import ORG
from treepos.github.repository.spare import spare
from treepos.phases.observe.runner import Snapshot
from treepos.phases.reconcile.runner import reconcile

REPOS = {"acme-runner": repo("acme-runner", id=812044), "web": repo("web", id=9)}
NAMED = replace(RUN, runner_repo=812044)


def test_the_runner_repo_is_spared_by_its_id_whatever_its_name() -> None:
    renamed = {"runner": repo("runner", id=812044), "web": repo("web", id=9)}
    assert spare(renamed, {"runner"}, NAMED) == Spared(frozenset({"runner"}))


def test_a_runner_repo_spared_with_no_node_declaring_it_is_a_warning_naming_it() -> None:
    assert spare(REPOS, {"web"}, NAMED) == Spared(
        frozenset({"acme-runner"}), (Notice(Code.RUNNER_REPO_UNDECLARED, {"name": "acme-runner"}),)
    )


def test_told_no_runner_repo_a_warning_says_none_is_spared_where_there_are_repos() -> None:
    assert spare(REPOS, set(), RUN) == Spared(notices=(Notice(Code.RUNNER_REPO_UNNAMED),))
    assert spare({}, set(), RUN) == Spared()


def declares(name: str, *former: str) -> Wanted[Repo]:
    """The repo `name`, with the handle `runner`, declared in the org's node."""
    marks = Marks(TREE_ID, None, "runner")
    return Wanted(REPOSITORY_TYPE, repo(name, marks=marks), RUN.root, former=former)


@pytest.mark.parametrize(
    ("declared", "live"),
    [
        (declares("ACME-Runner"), repo("acme-runner", id=812044)),
        (declares("runner", "acme-runner"), repo("acme-runner", id=812044)),
        (declares("runner"), repo("acme-runner", id=812044, marks=Marks(TREE_ID, ORG, "runner"))),
    ],
    ids=["by its name, as GitHub compares it", "by a former name", "by its marks, as its own"],
)
def test_a_runner_repo_the_tree_declares_is_spared_with_no_warning(
    declared: Wanted[Repo], live: Repo
) -> None:
    snapshot = Snapshot("acme", {"repository": {"acme-runner": live}})
    outcome = reconcile([declared], snapshot, {"repository": REPOSITORY_TYPE}, run=NAMED)
    assert Code.RUNNER_REPO_UNDECLARED not in [f.code for f in outcome.findings]
    assert not [p for p in outcome.value.operations if isinstance(p.operation, ArchiveRepo)]

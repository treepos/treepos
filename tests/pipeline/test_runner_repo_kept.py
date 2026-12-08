"""The runner repo, found by the ID it's named by among the repos read, is never removed; with
none named, a warning says none is spared, and kept with no node declaring it, that it's
undeclared."""

from dataclasses import replace

import pytest
from tests.support.repo import MARKS, TREE, repo

from treepos.core.codes import Code
from treepos.core.live import Unknown
from treepos.core.paths import NodePath
from treepos.framework.tree import Wanted
from treepos.github.repository.address import former
from treepos.github.repository.model import Repo
from treepos.github.repository.object_type import REPOSITORY_TYPE
from treepos.phases.observe.runner import Snapshot
from treepos.pipeline.runner_repo_kept import runner_repo_kept

ACME = NodePath(("acme",))
REPOS = {"name:acme-runner": Repo("acme-runner", id=812044), "name:web": Repo("web", id=9)}


def declares(repo: Repo) -> list[Wanted[Repo]]:
    """A node declaring `repo`, as the repository kind does: under its name or a former one."""
    return [Wanted(REPOSITORY_TYPE, repo, ACME, former=former((repo.name, *repo.previously)))]


def test_the_runner_repo_is_kept_by_its_id_whatever_its_name() -> None:
    kept = runner_repo_kept(
        Snapshot("acme", {"repository": REPOS}),
        812044,
        root=ACME,
        wanted=declares(Repo("acme-runner")),
    )
    assert (kept.value, kept.findings) == (frozenset({("repository", "name:acme-runner")}), ())


def test_a_runner_repo_kept_with_no_node_declaring_it_is_a_warning_naming_it() -> None:
    kept = runner_repo_kept(Snapshot("acme", {"repository": REPOS}), 812044, root=ACME, wanted=())
    assert kept.value == frozenset({("repository", "name:acme-runner")})
    assert [(f.code, f.node, dict(f.params)) for f in kept.findings] == [
        (Code.RUNNER_REPO_UNDECLARED, ACME, {"name": "acme-runner"})
    ]


@pytest.mark.parametrize(
    "declared",
    [Repo("ACME-Runner"), Repo("runner", previously=("acme-runner",))],
    ids=["by its name, as GitHub compares it", "by a former name"],
)
def test_a_runner_repo_is_declared_by_its_name_or_a_former_one(declared: Repo) -> None:
    snapshot = Snapshot("acme", {"repository": REPOS})
    assert runner_repo_kept(snapshot, 812044, root=ACME, wanted=declares(declared)).findings == ()


def test_with_none_named_a_warning_says_no_repo_is_spared_where_there_are_repos() -> None:
    kept = runner_repo_kept(Snapshot("acme", {"repository": REPOS}), None, root=ACME, wanted=())
    assert kept.value == frozenset()
    assert [(f.code, f.node) for f in kept.findings] == [(Code.RUNNER_REPO_UNNAMED, ACME)]
    assert (
        runner_repo_kept(Snapshot("acme", {"repository": {}}), None, root=ACME, wanted=()).findings
        == ()
    )


def test_nothing_is_kept_where_no_repos_were_read() -> None:
    unread = Snapshot("acme", {"repository": Unknown("x")})
    assert runner_repo_kept(unread, 812044, root=ACME, wanted=()) == runner_repo_kept(
        Snapshot("acme", {}), None, root=ACME, wanted=()
    )


def test_a_runner_repo_the_tree_marks_is_declared_by_its_marks_whatever_its_name_now() -> None:
    marked = repo("acme-runner", id=812044, marks=MARKS, placing=TREE)
    snapshot = Snapshot("acme", {"repository": {"812044/api": marked}})
    renamed = repo("runner", marks=MARKS, placing=TREE)  # declared under a new name, the same node
    assert runner_repo_kept(snapshot, 812044, root=ACME, wanted=declares(renamed)).findings == ()


def test_a_runner_repo_marked_for_an_object_thats_gone_is_declared_by_its_name() -> None:
    marked = repo("acme-runner", id=812044, marks=MARKS, placing=TREE)
    snapshot = Snapshot("acme", {"repository": {"812044/api": marked}})
    moved = repo("acme-runner", marks=replace(MARKS, handle="runner"), placing=TREE)
    assert runner_repo_kept(snapshot, 812044, root=ACME, wanted=declares(moved)).findings == ()

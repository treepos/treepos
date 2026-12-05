"""The runner repo, found by the ID it's named by among the repos read, is never removed; with
none named, a warning says none is spared."""

from treepos.core.codes import Code
from treepos.core.live import Unknown
from treepos.core.paths import NodePath
from treepos.github.repository.model import Repo
from treepos.phases.observe.runner import Snapshot
from treepos.pipeline.runner_repo_kept import runner_repo_kept

ACME = NodePath(("acme",))
REPOS = {"name:acme-runner": Repo("acme-runner", id=812044), "name:web": Repo("web", id=9)}


def test_the_runner_repo_is_kept_by_its_id_whatever_its_name() -> None:
    kept = runner_repo_kept(Snapshot("acme", {"repository": REPOS}, "free"), 812044, root=ACME)
    assert (kept.value, kept.findings) == (frozenset({("repository", "name:acme-runner")}), ())


def test_with_none_named_a_warning_says_no_repo_is_spared_where_there_are_repos() -> None:
    kept = runner_repo_kept(Snapshot("acme", {"repository": REPOS}, "free"), None, root=ACME)
    assert kept.value == frozenset()
    assert [(f.code, f.node) for f in kept.findings] == [(Code.RUNNER_REPO_UNNAMED, ACME)]
    assert (
        runner_repo_kept(Snapshot("acme", {"repository": {}}, "free"), None, root=ACME).findings
        == ()
    )


def test_nothing_is_kept_where_no_repos_were_read() -> None:
    unread = Snapshot("acme", {"repository": Unknown("x")}, "free")
    assert runner_repo_kept(unread, 812044, root=ACME) == runner_repo_kept(
        Snapshot("acme", {}, "free"), None, root=ACME
    )

"""The runner repo, found by its ID among the repos read, is never removed."""

from treepos.core.live import Unknown
from treepos.core.paths import NodePath
from treepos.framework.identity import Identity
from treepos.github.repository.model import Repo
from treepos.phases.observe.runner import Snapshot
from treepos.pipeline.runner_repo_kept import runner_repo_kept

IDENTITY = Identity("812044", NodePath(("acme",)))
REPOS = {"name:acme-runner": Repo("acme-runner", id=812044), "name:web": Repo("web", id=9)}


def test_the_runner_repo_is_kept_by_its_id_whatever_its_name() -> None:
    snapshot = Snapshot("acme", {"repository": REPOS})
    assert runner_repo_kept(snapshot, IDENTITY) == {("repository", "name:acme-runner")}


def test_nothing_is_kept_with_no_identity_or_no_repos_read() -> None:
    assert runner_repo_kept(Snapshot("acme", {"repository": REPOS}), None) == frozenset()
    assert runner_repo_kept(Snapshot("acme", {"repository": Unknown("x")}), IDENTITY) == set()
    assert runner_repo_kept(Snapshot("acme", {}), IDENTITY) == frozenset()

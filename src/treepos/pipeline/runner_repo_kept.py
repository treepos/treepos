"""The runner repo: a plan never removes it, declared or not, since removing it would stop the
runner (T32). It's found by the ID `--runner-repo-id` gives among the repos read; with none
given, in an org with repos, a warning says none is spared."""

from collections.abc import Mapping

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.live import Unknown
from treepos.core.outcome import Outcome
from treepos.core.paths import NodePath
from treepos.framework.object_type import Key
from treepos.github.repository.model import Repo
from treepos.github.repository.type_name import TYPE_NAME as REPOSITORY
from treepos.phases.observe.runner import Snapshot


def runner_repo_kept(
    snapshot: Snapshot, runner_repo: int | None, *, root: NodePath
) -> Outcome[frozenset[Key]]:
    """The runner repo's key among the live repos, if it's read; `root` is the node a warning
    is about."""
    repos = snapshot.live.get(REPOSITORY)
    if repos is None or isinstance(repos, Unknown):
        return Outcome(frozenset(), ())
    found: Mapping[str, Repo] = repos
    if runner_repo is None:
        warned = (Finding(Code.RUNNER_REPO_UNNAMED, root),) if found else ()
        return Outcome(frozenset(), warned)
    keys = frozenset((REPOSITORY, at) for at, repo in found.items() if repo.id == runner_repo)
    return Outcome(keys, ())

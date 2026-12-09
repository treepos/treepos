"""The runner repo: a plan never removes it, declared or not, since removing it would stop the
runner (T32). It's found by the ID `--runner-repo-id` gives among the repos read; with none given,
in an org with repos, a warning says none is spared. Kept though no declared repo is it, by its
name, a former one or its marks, it's the one repo the tree keeps undeclared, so a warning says so:
then treepos neither manages its settings nor checks them."""

from collections.abc import Mapping, Sequence
from typing import Any

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.live import Unknown
from treepos.core.outcome import Outcome
from treepos.core.paths import NodePath
from treepos.framework.object_type import Key
from treepos.framework.tree import Wanted
from treepos.github.repository.model import Repo
from treepos.github.repository.type_name import TYPE_NAME as REPOSITORY
from treepos.phases.observe.runner import Snapshot
from treepos.phases.reconcile.pairing import paired


def runner_repo_kept(
    snapshot: Snapshot,
    runner_repo: int | None,
    *,
    root: NodePath,
    wanted: Sequence[Wanted[Any]],
) -> Outcome[frozenset[Key]]:
    """The runner repo's key among the live repos, if it's read; `root` is the node a warning
    is about, and `wanted` what the tree declares."""
    repos = snapshot.live.get(REPOSITORY)
    if repos is None or isinstance(repos, Unknown):
        return Outcome(frozenset(), ())
    found: Mapping[str, Repo] = repos
    if runner_repo is None:
        warned = (Finding(Code.RUNNER_REPO_UNNAMED, root),) if found else ()
        return Outcome(frozenset(), warned)
    kept = {at: repo.name for at, repo in found.items() if repo.id == runner_repo}
    declared = _declared(wanted, found)
    undeclared = [name for at, name in kept.items() if at not in declared]
    warned = tuple(Finding(Code.RUNNER_REPO_UNDECLARED, root, {"name": n}) for n in undeclared)
    return Outcome(frozenset((REPOSITORY, at) for at in kept), warned)


def _declared(wanted: Sequence[Wanted[Any]], live: Mapping[str, Repo]) -> set[str | None]:
    """The address of each live repo a declared one is, or owns already under another name."""
    repos = [w for w in wanted if w.type.name == REPOSITORY]
    own = {w.own.address for w in repos if w.own is not None}
    return own | {paired(w, live) for w in repos}

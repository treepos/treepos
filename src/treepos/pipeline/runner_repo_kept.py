"""The runner repo: a plan never removes it, declared or not, since removing it would stop the
runner (T32). It's found by the ID `--runner-repo-id` gives among the repos read; with none
given, in an org with repos, a warning says none is spared. Kept though no node declares it, as
reconcile pairs a declaration with a live repo, by its address or its name, it's the one repo
the tree keeps undeclared, so a warning says so: then treepos neither manages its settings nor
checks them."""

from collections.abc import Mapping, Sequence
from typing import Any

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.live import Unknown
from treepos.core.outcome import Outcome
from treepos.core.paths import NodePath
from treepos.framework.object_type import Key
from treepos.framework.tree import Wanted
from treepos.github.repository.address import unowned
from treepos.github.repository.model import Repo
from treepos.github.repository.type_name import TYPE_NAME as REPOSITORY
from treepos.phases.observe.runner import Snapshot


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
    kept = {at: repo for at, repo in found.items() if repo.id == runner_repo}
    keys = frozenset((REPOSITORY, at) for at in kept)
    declared = _declared(wanted)
    unclaimed = [r.name for at, r in kept.items() if not {at, unowned(r)} & declared]
    warned = tuple(Finding(Code.RUNNER_REPO_UNDECLARED, root, {"name": n}) for n in unclaimed)
    return Outcome(keys, warned)


def _declared(wanted: Sequence[Wanted[Any]]) -> set[str]:
    """Each live repo address a declared repo pairs with: its own, or a former one."""
    repos = [w for w in wanted if w.type.name == REPOSITORY]
    return {w.type.address(w.model) for w in repos} | {f for w in repos for f in w.former}

"""The runner repo: a plan never removes it, declared or not, since removing it would stop the
runner (T32). It's found by the ID the run is told among the repos read; told none, in an org with
repos, a warning says none is spared. Kept though no declared repo is it, by its name, a former one
or its marks, it's the one repo the tree keeps undeclared, so a warning says so: then treepos
neither manages its settings nor checks them."""

from collections.abc import Mapping, Set

from treepos.core.codes import Code
from treepos.framework.notice import Notice
from treepos.framework.object_type import Spared
from treepos.framework.run import Run
from treepos.github.repository.model import Repo


def spare(live: Mapping[str, Repo], declared: Set[str], run: Run) -> Spared:
    """The runner repo among the `live` repos, by address, and what to warn of it; `declared` are
    the addresses of those the tree declares."""
    if run.runner_repo is None:
        return Spared(notices=(Notice(Code.RUNNER_REPO_UNNAMED),) if live else ())
    kept = {at: repo.name for at, repo in live.items() if repo.id == run.runner_repo}
    undeclared = [name for at, name in kept.items() if at not in declared]
    notices = tuple(Notice(Code.RUNNER_REPO_UNDECLARED, {"name": name}) for name in undeclared)
    return Spared(frozenset(kept), notices)

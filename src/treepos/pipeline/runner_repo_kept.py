"""The runner repo: a plan never removes it, declared or not, since removing it would stop the
runner (T32). It's found by its ID among the repos read."""

from collections.abc import Mapping

from treepos.core.live import Unknown
from treepos.framework.identity import Identity
from treepos.framework.object_type import Key
from treepos.github.repository.model import Repo
from treepos.github.repository.type_name import TYPE_NAME as REPOSITORY
from treepos.phases.observe.runner import Snapshot


def runner_repo_kept(snapshot: Snapshot, identity: Identity | None) -> frozenset[Key]:
    """The runner repo's key among the live repos, if it's read."""
    repos = snapshot.live.get(REPOSITORY)
    if identity is None or repos is None or isinstance(repos, Unknown):
        return frozenset()
    found: Mapping[str, Repo] = repos
    return frozenset(
        (REPOSITORY, address) for address, repo in found.items() if identity.is_runner_repo(repo.id)
    )

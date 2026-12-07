"""What a repository wants of GitHub: its repo, named as declared, with its config's settings, or
each setting's default, and the tree's marks, naming the node it's declared in and its handle.

It may claim a live repo under its name or a former one, as GitHub compares names; its topics are
kept in order, so the order they're written in changes nothing. Its provider settings are the
config's, each left as GitHub has it unless written. The tree's identity, which the marks name, is
the run's, which is needed wherever a repo is declared.

Its settings are content of its config's node, so a hold on either node leaves the repo as it is. A
config that's written but wasn't built, such as one whose file can't be read, is never taken as
none: its repo isn't whole, so no default is planned in place of what the config says.
"""

from collections.abc import Iterator
from typing import Any

from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.tree import TreeContext, Wanted
from treepos.github.repository.address import former
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo
from treepos.github.repository.object_type import REPOSITORY_TYPE
from treepos.github.repository.placing import placing
from treepos.github.repository.provider import PROVIDER, ProviderSettings
from treepos.kinds.repository.spec import RepositorySpec
from treepos.kinds.repository_config.spec import RepositoryConfigGitHub, RepositoryConfigSpec

CONFIG = FieldPath(("config",))


def desired(repository: Built, ctx: TreeContext) -> Iterator[Wanted[Any]]:
    identity = ctx.identity
    if identity is None:
        raise ValueError("a repo is declared, but the run has no identity to mark it with")
    spec: RepositorySpec = repository.placed.spec
    config = repository.child(CONFIG)
    github = RepositoryConfigGitHub() if config is None else _settings(config)
    marks = Marks(identity.tree, identity.node_id(repository.node), str(repository.placed.handle))
    repo = Repo(
        name=spec.github.name,
        visibility=github.visibility,
        topics=tuple(sorted(github.topics)),
        marks=marks,
        previously=tuple(spec.previously),
        placing=placing(identity),
        provider=ProviderSettings.model_validate(github.model_dump(include=set(PROVIDER))),
    )
    yield Wanted(
        REPOSITORY_TYPE,
        repo,
        repository.node,
        former=former((repo.name, *repo.previously)),
        content=None if config is None else config.node,
        whole=config is not None or spec.config is None,
    )


def _settings(config: Built) -> RepositoryConfigGitHub:
    spec: RepositoryConfigSpec = config.placed.spec
    return spec.github

"""What a repository wants of GitHub: its repo, named as declared, with its config's settings, or
each setting's default, and the tree's marks, naming the tree and its handle. Who owns it, the
marks' owner, is read from GitHub (`github/repository/own.py`).

It may be a live repo under its name or a former one, as GitHub compares names; its topics are
kept in order, so the order they're written in changes nothing. Its provider settings are the
config's, each left as GitHub has it unless written. The tree's ID, which the marks name, is the
run's.

Its config, where it's a node of its own (`repository_config`), is the node it opens
(`Wanted.declares`).

A config that's written but wasn't built, such as one whose file can't be read, isn't the same as no
config: what it says isn't known, so the repo isn't whole.
"""

from collections.abc import Iterator
from typing import Any

from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.former_names import former
from treepos.framework.tree import DesiredContext, Wanted
from treepos.github.repository.address import at
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo
from treepos.github.repository.object_type import REPOSITORY_TYPE
from treepos.github.repository.provider import PROVIDER, ProviderSettings
from treepos.kinds.repository.spec import RepositorySpec
from treepos.kinds.repository_config.spec import RepositoryConfigGitHub, RepositoryConfigSpec

CONFIG = FieldPath(("config",))


def desired(repository: Built, ctx: DesiredContext) -> Iterator[Wanted[Any]]:
    spec: RepositorySpec = repository.placed.spec
    config = repository.child(CONFIG)
    github = RepositoryConfigGitHub() if config is None else _settings(config)
    marks = Marks(ctx.run.tree_id, None, str(repository.placed.handle))
    repo = Repo(
        name=spec.github.name,
        visibility=github.visibility,
        topics=tuple(sorted(github.topics)),
        marks=marks,
        provider=ProviderSettings.model_validate(github.model_dump(include=set(PROVIDER))),
    )
    yield Wanted(
        REPOSITORY_TYPE,
        repo,
        repository.node,
        former=former(spec.github.name, spec.previously, at),
        declares=None if config is None or config.node == repository.node else config.node,
        whole=config is not None or spec.config is None,
    )


def _settings(config: Built) -> RepositoryConfigGitHub:
    spec: RepositoryConfigSpec = config.placed.spec
    return spec.github

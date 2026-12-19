"""What a repository wants of GitHub: its repo, named as declared, with its config's settings, or
each setting's default, and its marks, naming its handle. Who owns it, the marks' owner, is read
from GitHub (`github/repository/own.py`).

It may be a live repo under its name or a former one, as GitHub compares names; its topics are
kept in order, so the order they're written in changes nothing. Its provider settings are the
config's, each left as GitHub has it unless written.

Its config, where it's a node of its own (`repository_config`), is the node it opens
(`Wanted.declares`). Each of its config's branch rules is a ruleset, and each team's access to it a
team's access, by the team's slug, each declared where the config is.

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
from treepos.github.ruleset.object_type import RULESET_TYPE
from treepos.github.team.slug import slug
from treepos.github.team_access.model import TeamAccess
from treepos.github.team_access.object_type import TEAM_ACCESS_TYPE
from treepos.kinds.branch_rule import BRANCH_RULE
from treepos.kinds.branch_rule.ruleset import as_ruleset
from treepos.kinds.repository.spec import RepositorySpec
from treepos.kinds.repository_config.spec import RepositoryConfigGitHub, RepositoryConfigSpec
from treepos.kinds.team_access import TEAM_ACCESS
from treepos.kinds.team_access.spec import TeamAccessSpec

CONFIG = FieldPath(("config",))


def desired(repository: Built, ctx: DesiredContext) -> Iterator[Wanted[Any]]:
    spec: RepositorySpec = repository.placed.spec
    config = repository.child(CONFIG)
    github = RepositoryConfigGitHub() if config is None else _settings(config)
    marks = Marks(None, str(repository.placed.handle))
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
    if config is not None:
        public = github.visibility == "public"
        for child in config.children:
            kind = child.built.placed.definition.kind
            if kind is BRANCH_RULE:
                ruleset = as_ruleset(child.built.placed.spec, spec.github.name, public=public)
                yield Wanted(RULESET_TYPE, ruleset, config.node)
            elif kind is TEAM_ACCESS:
                access: TeamAccessSpec = child.built.placed.spec
                granted = TeamAccess(spec.github.name, slug(access.github.team), access.github.role)
                yield Wanted(TEAM_ACCESS_TYPE, granted, config.node)


def _settings(config: Built) -> RepositoryConfigGitHub:
    spec: RepositoryConfigSpec = config.placed.spec
    return spec.github

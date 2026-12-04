"""`repository_config` 0.2: a repo's visibility, topics and provider settings, under GitHub's names,
and the teams and repos it declares.

Its other settings arrive with what they set, and until then each is refused as an unknown field,
never ignored: access, branch and tag rules, environments, deploy keys, security features and OIDC
claims. It's frozen once released: its settings and defaults are its own, whatever later versions
add.
"""

from typing import Annotated, Literal

from pydantic import Field

from treepos.framework.holds import Held, Holds
from treepos.framework.many import Many
from treepos.framework.sets import Set
from treepos.framework.spec import Spec
from treepos.framework.topic import Topic
from treepos.github.repository.provider import ProviderSettings
from treepos.kinds.repository_config.model import RepositoryConfig, RepositoryConfigGitHub


class RepositoryConfigGitHub0_2(ProviderSettings):
    visibility: Literal["private", "public", "internal"] = "private"
    topics: Annotated[Set[Topic], Field(max_length=20)] = ()  # GitHub's most per repo


class RepositoryConfigSpec0_2(Spec):
    github: RepositoryConfigGitHub0_2 = RepositoryConfigGitHub0_2()
    teams: Annotated[Many[Held], Holds("team")] = ()
    repositories: Annotated[Many[Held], Holds("repository")] = ()


def to_model(spec: RepositoryConfigSpec0_2) -> RepositoryConfig:
    github = RepositoryConfigGitHub.model_validate(spec.github.model_dump())
    return RepositoryConfig(github=github, teams=spec.teams, repositories=spec.repositories)

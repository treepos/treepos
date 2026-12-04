"""`repository_config`'s model: every setting of a repo but its name, and the teams and repos it
declares, which each version reads into and its logic is written against.

It holds no name or existence field, which are its entry's. Beside its visibility and topics, a
repo's provider settings are GitHub's own, under GitHub's names, each left as GitHub has it unless
set. A bundle, a config with no `github` standing in a list of repositories, comes with splicing
lists.
"""

from typing import Annotated, Literal, Protocol

from pydantic import Field

from treepos.framework.holds import Held, Holds
from treepos.framework.many import Many
from treepos.framework.sets import Set
from treepos.framework.spec import Spec
from treepos.framework.topic import Topic
from treepos.github.repository.provider import ProviderSettings


class RepositoryConfigGitHub(ProviderSettings):
    visibility: Literal["private", "public", "internal"] = "private"
    topics: Annotated[Set[Topic], Field(max_length=20)] = ()  # GitHub's most per repo


class RepositoryConfig(Spec):
    github: RepositoryConfigGitHub = RepositoryConfigGitHub()
    teams: Annotated[Many[Held], Holds("team")] = ()
    repositories: Annotated[Many[Held], Holds("repository")] = ()


class _Declaring(Protocol):
    @property
    def teams(self) -> tuple[Held, ...]: ...
    @property
    def repositories(self) -> tuple[Held, ...]: ...


def declares(spec: _Declaring) -> bool:
    """Whether a config, of any version, declares repos or teams, which makes it a node."""
    return bool(spec.teams or spec.repositories)

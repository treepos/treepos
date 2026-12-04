"""`repository_config`'s model, and its 0.2 spec: a repo's settings, and the teams and repos it
declares.

It holds no name or existence field, which are its entry's. Beside its visibility and topics, a
repo's provider settings are GitHub's own, under GitHub's names, each left as GitHub has it unless
written. Its other settings arrive with what they set, and until then each is refused as an
unknown field, never ignored: access, branch and tag rules, environments, deploy keys, security
features and OIDC claims. A bundle, a config with no `github` standing in a list of repositories,
comes with splicing lists.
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


class RepositoryConfigSpec(Spec):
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

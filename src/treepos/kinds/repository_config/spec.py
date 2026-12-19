"""`repository_config`: a repo's settings, and the teams and repos it declares.

It holds no name or existence field, which are its entry's. Beside its visibility and topics, a
repo's provider settings are GitHub's own, under GitHub's names, each left as GitHub has it unless
written. Its branch rules are entries, each a ruleset, and each team's access to it is an entry too.
Its other settings arrive with what they set, and until then each is refused as an unknown field,
never ignored: collaborators, tag rules, environments, deploy keys, security features and OIDC
claims. A bundle, a config with no `github` standing in a list of repositories, comes with splicing
lists.
"""

from typing import Annotated

from pydantic import Field

from treepos.framework.holds import Held, Holds
from treepos.framework.many import Many
from treepos.framework.sets import Set
from treepos.framework.spec import Spec
from treepos.github.repository.model import MOST_TOPICS, Visibility
from treepos.github.repository.provider import ProviderSettings
from treepos.github.repository.topic import Topic


class Access(Spec):
    teams: Annotated[Many[Held], Holds("team_access")] = ()


class RepositoryConfigGitHub(ProviderSettings):
    visibility: Visibility = "private"
    topics: Annotated[Set[Topic], Field(max_length=MOST_TOPICS)] = ()
    access: Access = Access()
    branches: Annotated[Many[Held], Holds("branch_rule")] = ()


class RepositoryConfigSpec(Spec):
    github: RepositoryConfigGitHub = RepositoryConfigGitHub()
    teams: Annotated[Many[Held], Holds("team")] = ()
    repositories: Annotated[Many[Held], Holds("repository")] = ()


def declares(spec: RepositoryConfigSpec) -> bool:
    """Whether a config declares repos or teams, which makes it a node."""
    return bool(spec.teams or spec.repositories)

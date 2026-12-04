"""`repository_config` 0.1: a repo's visibility and topics, and the teams and repos it declares,
read into the kind's model with each provider setting left as GitHub has it.

It's frozen as released: its settings and defaults are its own, whatever later versions add.
"""

from typing import Annotated, Literal

from pydantic import Field

from treepos.framework.holds import Held, Holds
from treepos.framework.many import Many
from treepos.framework.sets import Set
from treepos.framework.spec import Spec
from treepos.framework.topic import Topic
from treepos.kinds.repository_config.spec import RepositoryConfigGitHub, RepositoryConfigSpec


class RepositoryConfigGitHub0_1(Spec):
    visibility: Literal["private", "public", "internal"] = "private"
    topics: Annotated[Set[Topic], Field(max_length=20)] = ()  # GitHub's most per repo


class RepositoryConfigSpec0_1(Spec):
    github: RepositoryConfigGitHub0_1 = RepositoryConfigGitHub0_1()
    teams: Annotated[Many[Held], Holds("team")] = ()
    repositories: Annotated[Many[Held], Holds("repository")] = ()


def from_0_1(spec: RepositoryConfigSpec0_1) -> RepositoryConfigSpec:
    github = RepositoryConfigGitHub(visibility=spec.github.visibility, topics=spec.github.topics)
    return RepositoryConfigSpec(github=github, teams=spec.teams, repositories=spec.repositories)

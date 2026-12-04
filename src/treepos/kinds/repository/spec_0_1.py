"""`repository` 0.1: a repo's existence, written by whoever declares it: its GitHub name, its
former names, and its config, every other setting.

Its config is in place or in the repo's own file through a ref; absent, every setting is its
default. Names are compared as GitHub compares them, ignoring case. Where a new repo starts,
`origin`, comes with templates; until then it's refused as an unknown field, never ignored.
"""

from typing import Annotated, Self

from pydantic import model_validator

from treepos.framework.holds import Held, Holds
from treepos.framework.repo_name import RepoName
from treepos.framework.sets import Set, written_twice
from treepos.framework.spec import Spec


class RepositoryGitHub0_1(Spec):
    name: RepoName


class RepositorySpec0_1(Spec):
    github: RepositoryGitHub0_1
    previously: Set[RepoName] = ()  # former GitHub names, under which a marked repo is renamed
    config: Annotated[Held | None, Holds("repository_config")] = None

    @model_validator(mode="after")
    def _former_names(self) -> Self:
        seen = {self.github.name.lower(): self.github.name}
        for name in self.previously:
            if (earlier := seen.get(name.lower())) == self.github.name:
                raise ValueError(f"{name!r} is its name now, so it isn't a former one")
            if earlier is not None:
                raise written_twice(name, f"GitHub reads it as {earlier!r}")
            seen[name.lower()] = name
        return self

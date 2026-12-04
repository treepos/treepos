"""A repo operation's precondition, re-checked against the live repos just before it's written.

A create needs its name free, as GitHub compares names; a change needs the repo its plan saw, its
ID and every value it read, so a repo deleted and made again under the name, or changed since, is
left alone.
"""

from collections.abc import Mapping

from treepos.github.repository.model import Repo
from treepos.github.repository.operations import CreateRepo, RepoOperation
from treepos.github.repository.settings import value


def unmet(operation: RepoOperation, live: Mapping[str, Repo]) -> str | None:
    """Why `operation` can't be written now, or none if it can; `live` is the repos by address."""
    named = {repo.name.lower(): repo for repo in live.values()}
    match operation:
        case CreateRepo(repo=repo):
            return f"a repo is named {repo.name} already" if repo.name.lower() in named else None
        case _:
            name, expect = operation.name, operation.expect
            if (repo := named.get(name.lower())) is None:
                return f"there's no repo {name} now"
            for field, expected in expect.items():
                if (now := value(repo, field)) != expected:
                    return f"repo {name}'s {field} is {now} now, not {expected}"
            return None

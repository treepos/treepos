"""What a repo's marks name its owner by: the org, for a repo the org's own config declares; the
repo whose config declares it, by GitHub's ID; or, while the plan has yet to make that repo, its
name. How an owner is read from GitHub's value, written to it, named and told apart is here alone,
so a change to how an owner is identified changes this module.

A repo owner's name is for whoever reads the plan, and isn't part of what it is: two are one owner
by ID, whatever names they carry.
"""

import re
from dataclasses import dataclass, field

_ORG = "org"
PATTERN = re.compile(f"{_ORG}|[1-9][0-9]*")  # GitHub's value of an owner: `org`, or a repo's ID


@dataclass(frozen=True)
class OrgOwner:
    """The org itself, owner of each repo its own config declares."""


@dataclass(frozen=True)
class RepoOwner:
    """The repo whose config declares a repo, by GitHub's ID."""

    id: int
    name: str | None = field(default=None, compare=False)


@dataclass(frozen=True)
class PendingOwner:
    """A repo the plan makes, whose config declares a repo, by its name, as it has no ID yet."""

    name: str


type Owner = OrgOwner | RepoOwner | PendingOwner

ORG = OrgOwner()


def parse(value: str) -> Owner:
    """The owner GitHub's `value` names, or a `ValueError` for one it can't."""
    if not PATTERN.fullmatch(value):
        raise ValueError(f"the marks' owner is {value!r}, neither a repo's ID nor {_ORG!r}")
    return ORG if value == _ORG else RepoOwner(int(value))


def value_of(owner: Owner) -> str:
    """GitHub's value of `owner`, or a `ValueError` for one the plan has yet to make, which has
    none."""
    match owner:
        case OrgOwner():
            return _ORG
        case RepoOwner(id=repo_id):
            return str(repo_id)
        case PendingOwner(name=name):
            raise ValueError(f"the owner, repo {name}, has no ID until it's made")


def name_of(owner: Owner) -> str | None:
    """The name of the repo `owner` is, where it's a repo and named."""
    return None if isinstance(owner, OrgOwner) else owner.name


def made(owner: PendingOwner, repo_id: int) -> RepoOwner:
    """`owner` once the plan has made it, with the ID GitHub gave it."""
    return RepoOwner(repo_id, owner.name)

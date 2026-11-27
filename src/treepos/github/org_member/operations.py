"""What a plan holds for an org member, one operation each, as data.

A change or removal names what its plan saw, `expect`, so apply writes nothing if it's changed.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from treepos.github.org_member.model import Role


@dataclass(frozen=True)
class Invite:
    account: int
    role: Role


@dataclass(frozen=True)
class SetRole:
    account: int
    role: Role
    expect: Mapping[str, object]


@dataclass(frozen=True)
class Remove:
    """A member removed, or an invitation cancelled, as `expect` says they were seen."""

    account: int
    expect: Mapping[str, object]


type OrgMemberOperation = Invite | SetRole | Remove

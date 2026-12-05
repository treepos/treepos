"""The org as GitHub keeps it, and as a tree declares it: one per org, at a fixed address.

Its plan is GitHub's name for it, as the org's read gives it, such as `free` or `team`: none in a
declaration, which never sets it, and none where the account reading can't see it. Its base
permission and who may create repos are the settings treepos gives meaning to, under GitHub's
names: who may create repos is GitHub's setting and its per-visibility variants, which a tree sets
together. Its provider settings are the rest. A setting that's none is left as GitHub has it, or
wasn't read.
"""

from dataclasses import dataclass, field
from typing import Literal

from treepos.github.organization.provider import OrgProviderSettings

ADDRESS = "org"  # the one an org has
FREE = "free"  # GitHub's name for GitHub Free, as an org's read gives it

type Permission = Literal["none", "read", "write", "admin"]
WRITTEN: tuple[Permission, ...] = ("none", "read")  # the base permissions a tree may set


@dataclass(frozen=True)
class Org:
    plan: str | None = None
    default_repository_permission: Permission | None = None
    members_can_create_repositories: bool | None = None
    members_can_create_public_repositories: bool | None = None
    members_can_create_private_repositories: bool | None = None
    provider: OrgProviderSettings = field(default_factory=OrgProviderSettings)

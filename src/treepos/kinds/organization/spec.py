"""`organization`: the org's own settings, its break-glass owners, its teams and repositories,
and the people registry its handles are read through.

Beside its base permission and who may create repos, which default to none and no one, an org's
provider settings are GitHub's own, under GitHub's names, each left as GitHub has it unless
written. A setting nothing reads yet, such as the org's roles and variables, arrives with what
reads it; until then, it's refused as an unknown field.

Of the rules on owners, this checks that a break-glass owner is in `owners`; that they're current
owners is read live. Each handle naming an account, and owners being members, are checked over
the built tree, against the people registry, and no team being claimed twice when what's wanted
of GitHub is planned.
"""

from typing import Annotated, Self

from pydantic import AfterValidator, model_validator

from treepos.framework.handle import Handle
from treepos.framework.holds import Held, Holds
from treepos.framework.many import Many
from treepos.framework.sets import Set
from treepos.framework.spec import Spec
from treepos.github.organization.model import WRITTEN, Permission
from treepos.github.organization.provider import OrgProviderSettings
from treepos.github.values.account_id import AccountId
from treepos.github.values.login import Login


def _written(permission: Permission) -> Permission:
    if permission not in WRITTEN:
        raise ValueError(f"an org's base permission is none or read, not {permission}")
    return permission


class OrganizationGitHub(OrgProviderSettings):
    login: Login
    owners: Set[Handle] = ()
    members: Set[Handle] = ()
    exclude_members: Set[Handle] = ()
    base_permission: Annotated[Permission, AfterValidator(_written)] = "none"
    members_can_create_repositories: bool = False


class OrganizationSpec(Spec):
    github: OrganizationGitHub
    break_glass: Set[Handle]
    suspended: Set[AccountId] = ()
    teams: Annotated[Many[Held], Holds("team")] = ()
    repositories: Annotated[Many[Held], Holds("repository")] = ()
    people: Annotated[Held | None, Holds("people")] = (
        None  # who each handle is, by convention a ref
    )

    @model_validator(mode="after")
    def _break_glass_are_owners(self) -> Self:
        if not self.break_glass:
            raise ValueError(
                "an org has at least one break-glass owner, whom treepos never demotes"
            )
        for handle in self.break_glass:
            if handle not in self.github.owners:
                raise ValueError(f"{handle!r} is break-glass, so must be in github.owners")
        return self

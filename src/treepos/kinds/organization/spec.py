"""`organization` 0.1: the org's own settings, its break-glass owners, and its teams.

The org's people registry, repositories, roles and variables arrive with their kinds, and the
rules that read the registry with it; until then, they're refused as unknown fields. So are its
provider fields, which come with the provider's schema. Of the rules on owners, this checks that a
break-glass owner is in `owners`; that they're current owners is read live, that owners are
members waits for member lists built from parts, and that no team is claimed twice is checked
over the built tree, since teams may arrive through refs.
"""

import re
from typing import Annotated, Literal, Self

from pydantic import AfterValidator, Field, model_validator

from treepos.framework.account_id import AccountId
from treepos.framework.handle import Handle
from treepos.framework.holds import Held, Holds
from treepos.framework.many import Many
from treepos.framework.sets import Set
from treepos.framework.spec import Spec

_LOGIN = re.compile(r"[A-Za-z0-9-]+")


def _login(login: str) -> str:
    # Letters, digits and hyphens; GitHub's exact rules aren't recorded, so this is unverified.
    if not _LOGIN.fullmatch(login):
        raise ValueError(f"{login!r} isn't an org login: letters, digits and hyphens")
    return login


type OrgLogin = Annotated[str, AfterValidator(_login)]


class Oidc(Spec):
    include_claim_keys: Set[str] = ("repository_owner_id", "repository_id", "context")


class Actions(Spec):
    oidc: Oidc = Oidc()


class OrganizationGitHub(Spec):
    login: OrgLogin
    owners: Set[Handle] = ()
    members: Set[Handle] = ()
    exclude_members: Set[Handle] = ()
    base_permission: Literal["none", "read"] = "none"
    members_can_create_repositories: bool = False
    actions: Actions = Actions()


class OrganizationSpec(Spec):
    github: OrganizationGitHub
    break_glass: Set[Handle]
    untracked: Literal["allow", "warn"] = "warn"
    hand_grants: Literal["revert", "report"] = "revert"
    suspended: Set[AccountId] = ()
    max_members: Annotated[int, Field(ge=1)] | None = None
    teams: Annotated[Many[Held], Holds("team")] = ()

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

"""`organization` 0.1: the org's own settings, its break-glass owners, its teams and repositories,
and the people registry its handles are read through.

The org's roles and variables arrive with their kinds; until then, they're refused as unknown
fields. So are its provider fields, which come with the provider's schema.

`hand_grants: report` is refused until reporting hand grants is built. Of the rules on owners,
this checks that a break-glass owner is in `owners`; that they're current
owners is read live. Each handle naming an account, and owners being members, are checked over
the built tree, against the people registry, and no team being claimed twice when what's wanted
of GitHub is planned.
"""

from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from treepos.framework.account_id import AccountId
from treepos.framework.handle import Handle
from treepos.framework.holds import Held, Holds
from treepos.framework.login import Login
from treepos.framework.many import Many
from treepos.framework.sets import Set
from treepos.framework.spec import Spec


class Oidc0_1(Spec):
    include_claim_keys: Set[str] = ("repository_owner_id", "repository_id", "context")


class Actions0_1(Spec):
    oidc: Oidc0_1 = Oidc0_1()


class OrganizationGitHub0_1(Spec):
    login: Login
    owners: Set[Handle] = ()
    members: Set[Handle] = ()
    exclude_members: Set[Handle] = ()
    base_permission: Literal["none", "read"] = "none"
    members_can_create_repositories: bool = False
    actions: Actions0_1 = Actions0_1()


class OrganizationSpec0_1(Spec):
    github: OrganizationGitHub0_1
    break_glass: Set[Handle]
    untracked: Literal["allow", "warn"] = "warn"
    hand_grants: Literal["revert", "report"] = "revert"
    suspended: Set[AccountId] = ()
    max_members: Annotated[int, Field(ge=1)] | None = None
    teams: Annotated[Many[Held], Holds("team")] = ()
    repositories: Annotated[Many[Held], Holds("repository")] = ()
    people: Annotated[Held | None, Holds("people")] = (
        None  # who each handle is, by convention a ref
    )

    @model_validator(mode="after")
    def _hand_grants_reverted(self) -> Self:
        if self.hand_grants == "report":
            raise ValueError(
                "hand_grants: report isn't built yet: for now, hand grants can only be reverted"
            )
        return self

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

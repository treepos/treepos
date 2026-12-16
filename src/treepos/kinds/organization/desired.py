"""What an org wants of GitHub: the org itself, with its base permission, who may create repos, in
every visibility at once, and its provider settings; treepos's mark properties, defined on its
first apply; and its members, each an owner or a plain member. Who it bars (`barred.py`) is removed
whatever else is wrong in its tree.

Only its node can want an org member: no other kind declares one, and a team's lists name only the
org's members, so no other file can be what lists one. Only the top file holds an org, so no
other node is one.

Its members are its `github.owners`, as owners, and what `github.members` names less
`github.exclude_members`, kept as every list is (`people.py`). With no registry built, no
member is read, and the registry's errors hold the org.
"""

from collections.abc import Iterator
from typing import Any

from treepos.framework.built import Built
from treepos.framework.tree import Barred, DesiredContext, OnlyHere, Wanted
from treepos.github.mark_properties.definitions import DEFINITIONS
from treepos.github.mark_properties.model import MarkProperties
from treepos.github.mark_properties.object_type import MARK_PROPERTIES_TYPE
from treepos.github.org_member.key import key
from treepos.github.org_member.model import OrgMember
from treepos.github.org_member.object_type import ORG_MEMBER_TYPE
from treepos.github.organization.model import Org
from treepos.github.organization.object_type import ORG_TYPE
from treepos.github.organization.provider import PROVIDER, OrgProviderSettings
from treepos.kinds.organization.barred import barred
from treepos.kinds.organization.people import member_accounts, org_registry
from treepos.kinds.organization.spec import OrganizationSpec
from treepos.kinds.people.resolve import accounts


def desired(org: Built, ctx: DesiredContext) -> Iterator[Wanted[Any] | Barred | OnlyHere]:
    spec: OrganizationSpec = org.placed.spec
    yield OnlyHere(ORG_MEMBER_TYPE)
    yield from (Barred(key(account)) for account in barred(org))
    yield Wanted(ORG_TYPE, _org(spec), org.node)
    yield Wanted(MARK_PROPERTIES_TYPE, MarkProperties(DEFINITIONS), org.node)
    names = org_registry(org)
    if names is None:
        return
    owners = accounts(names, spec.github.owners)
    for account in member_accounts(org, names):
        member = OrgMember(account, "owner" if account in owners else "member")
        yield Wanted(ORG_MEMBER_TYPE, member, org.node)


def _org(spec: OrganizationSpec) -> Org:
    github, creating = spec.github, spec.github.members_can_create_repositories
    return Org(
        default_repository_permission=github.base_permission,
        members_can_create_repositories=creating,
        members_can_create_public_repositories=creating,
        members_can_create_private_repositories=creating,
        provider=OrgProviderSettings(**{name: getattr(github, name) for name in PROVIDER}),
    )

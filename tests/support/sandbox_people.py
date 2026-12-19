"""The sandbox's two people: the owner, the sandbox token's own account, and the member, a spare
machine account with a token of its own (`TREEPOS_SANDBOX_MEMBER_TOKEN`), which the member tests
invite, add to teams and remove, and which accepts its own invitations.

The member token is a classic one with `write:org` and `repo:invite` (an invitee can't make a
fine-grained token for an org it hasn't joined), so it reaches every org the account is in: the
account belongs to no org but the sandbox's. Every helper refuses an org not named as a sandbox,
and to run at all where both tokens are one account, so removing the member never removes the
owner.
"""

import os
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import cache, partial
from typing import Any, cast

import pytest
from githubkit import GitHub
from githubkit.exception import RequestFailed

from tests.support.rate_limits import STOP, StoppingAtLimits
from tests.support.sandbox import (
    MARKS,
    SETTLES_WITHIN,
    eventually,
    refuse_unless_sandbox,
    sandbox,
)
from treepos.adapters.github_api.api.errors import NOT_FOUND
from treepos.adapters.github_api.githubkit_api.clients import client
from treepos.adapters.github_api.githubkit_api.org_members import OrgMembersClient
from treepos.adapters.github_api.githubkit_api.session import SessionClient
from treepos.adapters.github_api.githubkit_api.transport import Transport
from treepos.adapters.github_api.org_members import OrgMembersWriter
from treepos.github.org_member.model import OrgMember, Role
from treepos.github.org_member.operations import Invite, SetRole
from treepos.ports.sign_in import Account

MEMBER_TOKEN = os.environ.get("TREEPOS_SANDBOX_MEMBER_TOKEN")
_ROLES: dict[str, Role] = {"admin": "owner", "member": "member"}  # GitHub's, as treepos names them
LAGGING = (403, 404)  # what GitHub answers a write about an invitation or team it doesn't show yet
MEMBER_MARKS = [
    *MARKS,
    pytest.mark.invites,
    pytest.mark.skipif(not MEMBER_TOKEN, reason="no sandbox member: set its token"),
]


@dataclass(frozen=True)
class People:
    owner: Account  # the sandbox token's account, an owner of the org
    member: Account  # the spare account, never the owner


@cache
def people() -> People:
    """The two accounts, as their tokens sign in, refused where they're one."""
    owner = SessionClient(sandbox()[0]).identity()
    member = SessionClient(Transport(_member_client())).identity()
    assert owner.id != member.id, "the member token signs in as the owner: refusing"
    return People(owner, member)


def _member_client() -> GitHub[Any]:
    return client(MEMBER_TOKEN or "", retrying=StoppingAtLimits(schedule=()))


def taken(call: Callable[[], object]) -> None:
    """`call`, a write GitHub may not see the object of yet, made again while it answers so
    (`LAGGING`), until `SETTLES_WITHIN` has passed, when its failure is raised: so a token missing
    a scope fails only after that wait too. Once the org's invitations have run out, its failure is
    raised at once, as GitHub may be answering with the limit, never lagging."""
    if not eventually(partial(_took, call), bool):
        call()  # once more, for GitHub's own refusal


def _took(call: Callable[[], object]) -> bool:
    try:
        call()
    except RequestFailed as failed:
        if failed.response.status_code not in LAGGING or STOP.invitations is not None:
            raise
        return False
    return True


def join(org: str) -> None:
    """The member accepts its invitation to `org`, waited for until GitHub holds it a member."""
    refuse_unless_sandbox(org)
    member = _member_client()  # held: githubkit's namespaces hold their client only weakly
    accept = member.rest.orgs.update_membership_for_authenticated_user
    taken(partial(accept, org, data={"state": "active"}))
    if _state(eventually(lambda: _membership(org), lambda m: _state(m) == "active")) != "active":
        raise AssertionError(f"the member never joined {org} in {SETTLES_WITHIN}s")


def seed(org: str, members: Iterable[OrgMember]) -> None:
    """`org` holding these members beside the owner, as the two people can be: the owner as it is,
    and the member as wanted, or out of the org where it isn't. GitHub lets an org send 50
    invitations a day, so the member keeps what it has where that serves: a member's role is set,
    an invitation accepted, and the member invited only where it has to be."""
    refuse_unless_sandbox(org)
    them, writer = people(), OrgMembersWriter(OrgMembersClient(sandbox()[0]))
    wanted: OrgMember | None = None
    for each in members:
        if each.account == them.owner.id:
            assert (each.role, each.pending) == ("owner", False), "the owner is an owner already"
            continue
        assert each.account == them.member.id, f"no one in the sandbox is account {each.account}"
        wanted = each
    have = _settled(org)
    if wanted is None:
        leave(org)
    elif wanted.pending:
        if have != ("pending", wanted.role):
            leave(org)
            writer.run(org, Invite(wanted.account, wanted.role))
    else:
        if have is None:
            writer.run(org, Invite(wanted.account, wanted.role))
        if have is None or have[0] == "pending":
            join(org)
        if _settled(org) != ("active", wanted.role):
            writer.run(org, SetRole(wanted.account, wanted.role, expect={}))
            role = ("active", wanted.role)
            if eventually(lambda: _membership(org), lambda seen: seen == role) != role:
                raise AssertionError(f"the member's role in {org} never showed as {wanted.role}")


def leave(org: str) -> None:
    """The member out of `org`, invitation and all, as the owner removes it, waited for until GitHub
    holds no membership of it; one already out is left so, and none once the run has stopped at a
    rate limit (`rate_limits.py`)."""
    refuse_unless_sandbox(org)
    if STOP.stopped:
        return
    them = people()
    try:
        _, github = sandbox()  # held, as above
        github.rest.orgs.remove_membership_for_user(org, them.member.login)
    except RequestFailed as failed:
        if failed.response.status_code != NOT_FOUND:
            raise
    if eventually(lambda: _membership(org), lambda state: state is None) is not None:
        raise AssertionError(f"the member is still in {org} {SETTLES_WITHIN}s after removal")


def _membership(org: str) -> tuple[str, Role] | None:
    """The member's membership of `org`, as the owner reads it: whether it's `active` or `pending`,
    and its role, or none."""
    try:
        _, github = sandbox()  # held, as in `join`
        answer = github.rest.orgs.get_membership_for_user(org, people().member.login).json()
    except RequestFailed as failed:
        if failed.response.status_code == NOT_FOUND:
            return None
        raise
    found = cast(dict[str, object], answer)
    state, role = found.get("state"), found.get("role")
    if not isinstance(state, str) or not isinstance(role, str):
        raise AssertionError(f"GitHub's answer for the member's membership of {org}: {found}")
    if role not in _ROLES:
        raise AssertionError(f"the member holds a role in {org} no test gives it: {role}")
    return state, _ROLES[role]


def _settled(org: str) -> tuple[str, Role] | None:
    """The member's membership of `org` once two reads in a row agree, as a write just before may
    show late; the last read if they never do, which `seed` may act on, as each step after waits
    for what it does to show."""
    return eventually(lambda: _membership(org), lambda seen: seen == _membership(org))


def _state(membership: tuple[str, Role] | None) -> str | None:
    return None if membership is None else membership[0]

"""A team member's operation read back from the plan format, exactly as `describe` writes it."""

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.support.as_json import as_json

from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.team_member.describe import describe
from treepos.github.team_member.model import ROLES, Role
from treepos.github.team_member.operations import Add, Demote, Remove, TeamMemberOperation
from treepos.github.team_member.read_back import read_back

TEAMS = st.text(st.characters(codec="utf-8"), min_size=1, max_size=12)
ACCOUNTS = st.integers(1, 10**9)


def _demote(team: str, account: int) -> Demote:
    return Demote(team, account, expect={"role": "maintainer"})


def _remove(team: str, account: int, role: Role) -> Remove:
    return Remove(team, account, expect={"role": role})


OPERATIONS: st.SearchStrategy[TeamMemberOperation] = st.one_of(
    st.builds(Add, TEAMS, ACCOUNTS),
    st.builds(_demote, TEAMS, ACCOUNTS),
    st.builds(_remove, TEAMS, ACCOUNTS, st.sampled_from(ROLES)),
)
MEMBER = {"kind": "team_member", "org": "acme", "team": "devs", "account_id": 7}
DEMOTE = {"role": "member"}


@given(OPERATIONS)
def test_an_operation_reads_back_as_it_was_described(operation: TeamMemberOperation) -> None:
    assert as_json(read_back(describe(operation, "acme"), "acme")) == as_json(operation)


@pytest.mark.parametrize(
    ("described", "says"),
    [
        (Described("add", {**MEMBER, "org": "other"}, {"absent": True}, {}), "other"),
        (Described("add", {**MEMBER, "team": ""}, {"absent": True}, {}), "slug"),
        (Described("add", {**MEMBER, "account_id": True}, {"absent": True}, {}), "account_id"),
        (Described("add", {**MEMBER, "id": 3}, {"absent": True}, {}), "targets"),
        (Described("add", MEMBER, {}, {}), "absent"),
        (Described("add", MEMBER, {"absent": True}, {"role": "maintainer"}), "changes nothing"),
        (Described("add", MEMBER, {"absent": 1}, {}), "absent"),
        (Described("remove", MEMBER, {"role": "admin"}, {}), "role"),
        (Described("remove", MEMBER, {}, {}), "role"),
        (Described("update", MEMBER, {"role": "member"}, DEMOTE), "expects a maintainer"),
        (Described("update", MEMBER, {"role": "maintainer"}, {"role": "maintainer"}), "plain"),
        (Described("remove", MEMBER, {"role": "member"}, DEMOTE), "changes nothing"),
        (Described("rename", MEMBER, {"absent": True}, {}), "rename isn't"),
        (Described("add", {**MEMBER, "kind": "team"}, {"absent": True}, {}), "targets a team"),
    ],
    ids=[
        "another org",
        "no slug",
        "an id that's no number",
        "more in the target",
        "no precondition",
        "a change",
        "absent as a number",
        "a role GitHub has no",
        "no role expected",
        "a member made a member",
        "a maintainer made a maintainer",
        "a removal that changes something",
        "an op",
        "another kind",
    ],
)
def test_what_isnt_a_team_member_operation_in_the_org_is_refused(
    described: Described, says: str
) -> None:
    with pytest.raises(PlanError, match=says):
        read_back(described, "acme")

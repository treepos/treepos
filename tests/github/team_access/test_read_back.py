"""A team's access's operation read back from the plan format, exactly as `describe` writes it."""

import pytest
from hypothesis import given
from hypothesis import strategies as st
from tests.support.as_json import as_json

from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.team_access.describe import describe
from treepos.github.team_access.model import ROLES, Role
from treepos.github.team_access.operations import Change, Grant, Revoke, TeamAccessOperation
from treepos.github.team_access.read_back import read_back

NAMES = st.text(st.characters(codec="utf-8"), min_size=1, max_size=12)
ROLE = st.sampled_from(ROLES)


def _change(repo: str, team: str, role: Role, was: Role) -> Change:
    return Change(repo, team, role, expect={"role": was})


def _revoke(repo: str, team: str, was: Role) -> Revoke:
    return Revoke(repo, team, expect={"role": was})


OPERATIONS: st.SearchStrategy[TeamAccessOperation] = st.one_of(
    st.builds(Grant, NAMES, NAMES, ROLE),
    st.builds(_change, NAMES, NAMES, ROLE, ROLE),
    st.builds(_revoke, NAMES, NAMES, ROLE),
)
ACCESS = {"kind": "team_access", "org": "acme", "repo": "api", "team": "devs"}
ABSENT = {"absent": True}
WRITE = {"role": "write"}


@given(OPERATIONS)
def test_an_operation_reads_back_as_it_was_described(operation: TeamAccessOperation) -> None:
    assert as_json(read_back(describe(operation, "acme"), "acme")) == as_json(operation)


@pytest.mark.parametrize(
    ("described", "says"),
    [
        (Described("add", {**ACCESS, "org": "other"}, ABSENT, WRITE), "other"),
        (Described("add", {**ACCESS, "repo": ""}, ABSENT, WRITE), "repo by name"),
        (Described("add", {**ACCESS, "team": 3}, ABSENT, WRITE), "slug"),
        (Described("add", {**ACCESS, "id": 3}, ABSENT, WRITE), "targets"),
        (Described("add", ACCESS, {}, WRITE), "have none"),
        (Described("add", ACCESS, {"absent": 1}, WRITE), "have none"),
        (Described("add", ACCESS, ABSENT, {}), "sets role"),
        (Described("add", ACCESS, ABSENT, {"role": "owner"}), "not 'owner'"),
        (Described("update", ACCESS, {}, WRITE), "expects role"),
        (Described("update", ACCESS, WRITE, {"role": "write", "id": 3}), "sets role"),
        (Described("remove", ACCESS, {"role": "pull"}, {}), "not 'pull'"),
        (Described("remove", ACCESS, WRITE, WRITE), "changes nothing"),
        (Described("rename", ACCESS, ABSENT, {}), "rename isn't"),
        (Described("add", {**ACCESS, "kind": "team"}, ABSENT, WRITE), "targets a team"),
    ],
    ids=[
        "another org",
        "no repo",
        "a team that's no slug",
        "more in the target",
        "no precondition",
        "absent as a number",
        "no role set",
        "a role GitHub has no",
        "no role expected",
        "more changed",
        "GitHub's write name for a role",
        "a removal that changes something",
        "an op",
        "another kind",
    ],
)
def test_what_isnt_a_team_access_operation_in_the_org_is_refused(
    described: Described, says: str
) -> None:
    with pytest.raises(PlanError, match=says):
        read_back(described, "acme")

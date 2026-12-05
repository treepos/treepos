"""A team's operations read back from the plan format, as apply reads a plan."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.team.describe import describe
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, DeleteTeam, TeamOperation, UpdateTeam
from treepos.github.team.read_back import read_back

NAMES = st.text(st.sampled_from("abcXYZ -_é"), min_size=1, max_size=12)
PARENTS = st.none() | st.text(st.sampled_from("abc-"), min_size=1, max_size=8)
PRIVACY = st.sampled_from(["secret", "closed"])
IDS = st.integers(1, 10**9)
SLUGS = st.text(st.sampled_from("abc-"), min_size=1, max_size=8)


@st.composite
def every(draw: st.DrawFn) -> dict[str, object]:
    return {"name": draw(NAMES), "privacy": draw(PRIVACY), "parent": draw(PARENTS)}


@st.composite
def some(draw: st.DrawFn) -> dict[str, object]:
    settings = draw(every())
    kept = {k: v for k, v in settings.items() if draw(st.booleans())}
    return kept or {"privacy": settings["privacy"]}


def update(
    slug: str, changes: dict[str, object], live: dict[str, object], team_id: int
) -> UpdateTeam:
    return UpdateTeam(slug, changes=changes, expect={"id": team_id} | live)


def delete(slug: str, live: dict[str, object], team_id: int) -> DeleteTeam:
    return DeleteTeam(slug, expect={"id": team_id} | live)


OPERATIONS: st.SearchStrategy[TeamOperation] = st.one_of(
    st.builds(CreateTeam, st.builds(Team, name=NAMES, privacy=PRIVACY, parent=PARENTS)),
    st.builds(update, SLUGS, some(), every(), IDS),
    st.builds(delete, SLUGS, every(), IDS),
)


@given(OPERATIONS)
def test_an_operation_reads_back_as_it_was_described(operation: TeamOperation) -> None:
    assert read_back(describe(operation, "acme"), "acme") == operation


SEEN = {"id": 7, "name": "devs", "privacy": "closed", "parent": None}
CREATE = describe(CreateTeam(Team(name="devs", privacy="closed")), "acme")
UPDATE = describe(UpdateTeam("devs", changes={"privacy": "secret"}, expect=SEEN), "acme")
DELETE = describe(DeleteTeam("devs", expect=SEEN), "acme")


@pytest.mark.parametrize(
    ("described", "says"),
    [
        (Described("rename", CREATE.target, {}, {}), "rename"),
        (Described("create", {**CREATE.target, "org": "other"}, {"absent": True}, {}), "other"),
        (Described("create", CREATE.target, {}, CREATE.changes), "absent"),
        (
            Described(
                "create", CREATE.target, {"absent": True}, {**CREATE.changes, "privacy": "open"}
            ),
            "privacy",
        ),
        (
            Described("create", CREATE.target, {"absent": True}, {**CREATE.changes, "name": "ops"}),
            "sets parent, privacy, not name",
        ),
        (
            Described("create", {**CREATE.target, "slug": "x"}, {"absent": True}, CREATE.changes),
            "slug",
        ),
        (
            Described(
                "update", {"kind": "team", "slug": "devs"}, UPDATE.preconditions, UPDATE.changes
            ),
            "team_id",
        ),
        (Described("update", UPDATE.target, UPDATE.preconditions, {"colour": "red"}), "colour"),
        (Described("update", UPDATE.target, UPDATE.preconditions, {}), "changes nothing"),
        (Described("update", UPDATE.target, {"privacy": "closed"}, UPDATE.changes), "name"),
        (Described("delete", DELETE.target, {}, {}), "name, parent, privacy"),
        (
            Described("delete", {**DELETE.target, "kind": "repository"}, DELETE.preconditions, {}),
            "repository",
        ),
    ],
    ids=[
        "an op",
        "another org",
        "no absent",
        "a value",
        "a name in changes",
        "a target key",
        "no id",
        "a field",
        "no change",
        "partial preconditions",
        "no preconditions",
        "another kind",
    ],
)
def test_what_isnt_a_team_operation_in_the_org_is_refused_saying_why(
    described: Described, says: str
) -> None:
    with pytest.raises(PlanError, match=says):
        read_back(described, "acme")


PROVIDER_SEEN = {"id": 7, "name": "devs", "privacy": "secret", "parent": None, "description": ""}


@pytest.mark.parametrize(
    "operation",
    [
        CreateTeam(Team("devs", "secret", notification_setting="notifications_disabled")),
        UpdateTeam("devs", changes={"description": "The devs"}, expect=PROVIDER_SEEN),
    ],
    ids=["a create", "an update"],
)
def test_a_create_and_an_update_read_back_with_their_provider_settings(
    operation: TeamOperation,
) -> None:
    assert read_back(describe(operation, "acme"), "acme") == operation


def test_a_notification_setting_github_doesnt_have_is_a_plan_error() -> None:
    target = {"kind": "team", "org": "acme", "name": "devs"}
    changes = {"privacy": "secret", "parent": None, "notification_setting": "loud"}
    with pytest.raises(PlanError, match="notification_setting can't be 'loud'"):
        read_back(Described("create", target, {"absent": True}, changes), "acme")


def test_a_provider_setting_written_as_null_is_a_plan_error() -> None:
    target = {"kind": "team", "org": "acme", "name": "devs"}
    changes = {"privacy": "secret", "parent": None, "description": None}
    with pytest.raises(PlanError, match="description is written only with a value"):
        read_back(Described("create", target, {"absent": True}, changes), "acme")

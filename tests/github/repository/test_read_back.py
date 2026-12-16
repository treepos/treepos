"""A repo's operations read back from the plan format, exactly as written, and nothing else."""

import pytest
from tests.support.repo_operations import BY_ID, CASES, IDS, WRITTEN

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.repository.operations import RepoOperation
from treepos.github.repository.read_back import read_back

CREATE = {"kind": "repository", "org": "acme", "name": "api"}


@pytest.mark.parametrize(("operation", "described"), CASES, ids=IDS)
def test_each_operation_as_written_is_read_back_as_itself(
    operation: RepoOperation, described: Described
) -> None:
    assert read_back(described, "acme") == operation


UPDATING: dict[str, JSON] = {"name": "api", "visibility": "private", "topics": []}
NOT_A_TOPIC: list[JSON] = [1]
CREATING: dict[str, JSON] = {"visibility": "public", "topics": []}


@pytest.mark.parametrize(
    ("described", "says"),
    [
        (
            Described("create", CREATE | {"org": "other"}, {"absent": True}, CREATING),
            "names the org other, not acme",
        ),
        (
            Described("create", CREATE, {"absent": True}, CREATING | {"visibility": "secret"}),
            "visibility can't be 'secret'",
        ),
        (
            Described("create", CREATE, {"absent": True}, CREATING | {"topics": NOT_A_TOPIC}),
            "topics are a list of strings",
        ),
        (
            Described("create", CREATE, {"absent": True}, CREATING | {"archived": True}),
            "create sets topics, visibility, not",
        ),
        (Described("update", BY_ID, UPDATING, {}), "changes nothing"),
        (Described("update", BY_ID, UPDATING, {"has_wiki": "no"}), "has_wiki can't be 'no'"),
        (
            Described("update", BY_ID, UPDATING, {"has_downloads": True}),
            "has_downloads isn't a setting",
        ),
        (
            Described(
                "create", CREATE, {"absent": True}, CREATING | {"merge_commit_message": "PR_BODY"}
            ),
            "merge_commit_message needs merge_commit_title",
        ),
        (
            Described("update", BY_ID, {"name": "api"}, {"name": "b"}),
            "update expects name, topics, visibility, not name",
        ),
        (
            Described("mark", BY_ID, {"marks": None}, {"marks": {"treepos_tree": "1"}}),
            "marks are its treepos_owner",
        ),
        (
            # the shape a plan of result format 0.4.0 carries
            Described("mark", BY_ID, {"marks": None}, {"marks": WRITTEN | {"treepos_tree": "1"}}),
            "marks are its treepos_owner",
        ),
        (
            Described(
                "mark", BY_ID, {"marks": None}, {"marks": WRITTEN | {"treepos_status": "lost"}}
            ),
            "marks can't be read",
        ),
        (
            Described("mark", BY_ID, {"marks": None}, {"marks": WRITTEN | {"treepos_owner": None}}),
            "marks have no owner, and it names none",
        ),
        (
            Described("mark", BY_ID, {"marks": None}, {"owner": 7, "marks": WRITTEN}),
            "owner is a repo's name, not 7",
        ),
        (
            Described(
                "archive",
                BY_ID,
                {"marks": None, "archived": False},
                {"owner": "x", "marks": WRITTEN},
            ),
            "archive sets marks, not marks, owner",
        ),
        (
            Described("create", CREATE, {"absent": True}, CREATING | {"owner": "data"}),
            "marks are its treepos_owner",
        ),
        (Described("mark", BY_ID, {}, {"marks": WRITTEN}), "mark expects marks"),
        (
            Described("archive", BY_ID, {"marks": None, "archived": "no"}, {"marks": WRITTEN}),
            "archived is true or false",
        ),
        (Described("restore", BY_ID, {"archived": True}, {"marks": WRITTEN}), "changes nothing"),
        (Described("delete", BY_ID, {}, {}), "delete isn't an operation"),
        (
            Described("mark", BY_ID | {"kind": "team"}, {"marks": None}, {"marks": WRITTEN}),
            "targets a team, not a repo",
        ),
        (
            Described("mark", BY_ID | {"repo_id": "9"}, {"marks": None}, {"marks": WRITTEN}),
            "repo_id, a number",
        ),
    ],
    ids=[
        "another org",
        "a visibility a repo can't have",
        "a topic that isn't a string",
        "a setting a create doesn't set",
        "an update changing nothing",
        "a provider setting of the wrong type",
        "a provider setting github doesn't have",
        "a commit message without its title",
        "an update not expecting every setting",
        "marks missing",
        "marks with an old tree's mark too",
        "marks that don't parse",
        "marks with no owner, naming none",
        "an owner that isn't a name",
        "an archive naming an owner",
        "an owner without marks",
        "a mark not expecting the marks it read",
        "an archived flag that isn't true or false",
        "a restore changing something",
        "an op a repo hasn't",
        "another kind",
        "an ID that isn't a number",
    ],
)
def test_anything_else_is_refused_saying_why(described: Described, says: str) -> None:
    with pytest.raises(PlanError, match=says):
        read_back(described, "acme")

"""A repo's operations read back from the plan format, exactly as written, and nothing else."""

import pytest
from tests.support.repo_operations import BY_ID, CASES, IDS, VALUES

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


@pytest.mark.parametrize(
    "described",
    [
        Described(
            "create",
            CREATE | {"org": "other"},
            {"absent": True},
            {"visibility": "public", "topics": []},
        ),
        Described("create", CREATE, {"absent": True}, {"visibility": "secret", "topics": []}),
        Described("create", CREATE, {"absent": True}, {"visibility": "public", "topics": [1]}),
        Described(
            "create",
            CREATE,
            {"absent": True},
            {"visibility": "public", "topics": [], "archived": True},
        ),
        Described("update", BY_ID, {"name": "api", "visibility": "private", "topics": []}, {}),
        Described(
            "update",
            BY_ID,
            {"name": "api", "visibility": "private", "topics": []},
            {"has_wiki": "no"},
        ),
        Described(
            "update",
            BY_ID,
            {"name": "api", "visibility": "private", "topics": []},
            {"has_downloads": True},
        ),
        Described(
            "create",
            CREATE,
            {"absent": True},
            {"visibility": "public", "topics": [], "merge_commit_message": "PR_BODY"},
        ),
        Described("update", BY_ID, {"name": "api"}, {"name": "b"}),
        Described("mark", BY_ID, {"marks": None}, {"marks": {"treepos_tree": "1"}}),
        Described("mark", BY_ID, {"marks": None}, {"marks": VALUES | {"treepos_status": "lost"}}),
        Described("mark", BY_ID, {}, {"marks": VALUES}),
        Described("archive", BY_ID, {"marks": None, "archived": "no"}, {"marks": VALUES}),
        Described("restore", BY_ID, {"archived": True}, {"marks": VALUES}),
        Described("delete", BY_ID, {}, {}),
        Described("mark", BY_ID | {"kind": "team"}, {"marks": None}, {"marks": VALUES}),
        Described("mark", BY_ID | {"repo_id": "9"}, {"marks": None}, {"marks": VALUES}),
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
        "marks that don't parse",
        "a mark not expecting the marks it read",
        "an archived flag that isn't true or false",
        "a restore changing something",
        "an op a repo hasn't",
        "another kind",
        "an ID that isn't a number",
    ],
)
def test_anything_else_is_refused(described: Described) -> None:
    with pytest.raises(PlanError):
        read_back(described, "acme")

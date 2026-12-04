"""Each repo operation, and how the plan format writes it: shared by describe's and read_back's
tests, which check one is the other's inverse."""

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RepoOperation,
    RestoreRepo,
    SetMarks,
    UpdateRepo,
)
from treepos.github.repository.provider import ProviderSettings

MARKS = Marks("812044", "812044", "api")
VALUES: dict[str, JSON] = {
    "treepos_tree": "812044",
    "treepos_node": "812044",
    "treepos_handle": "api",
    "treepos_status": "managed",
    "treepos_marks": "1",
}
REMOVED = Marks("812044", "812044", "api", "removed")
REMOVED_VALUES: dict[str, JSON] = VALUES | {"treepos_status": "removed"}
BY_ID: dict[str, JSON] = {"kind": "repository", "repo_id": 9, "name": "api"}
SEEN = {"id": 9, "name": "api", "visibility": "private", "topics": ("config",)}

CASES: list[tuple[RepoOperation, Described]] = [
    (
        CreateRepo(Repo("api", "public", ("config",), marks=MARKS)),
        Described(
            "create",
            {"kind": "repository", "org": "acme", "name": "api"},
            {"absent": True},
            {"visibility": "public", "topics": ["config"], "marks": VALUES},
        ),
    ),
    (
        CreateRepo(Repo("api")),
        Described(
            "create",
            {"kind": "repository", "org": "acme", "name": "api"},
            {"absent": True},
            {"visibility": "private", "topics": []},
        ),
    ),
    (
        UpdateRepo("api", changes={"topics": ("a", "b")}, expect=SEEN),
        Described(
            "update",
            BY_ID,
            {"name": "api", "visibility": "private", "topics": ["config"]},
            {"topics": ["a", "b"]},
        ),
    ),
    (
        CreateRepo(
            Repo("api", provider=ProviderSettings(has_wiki=False, merge_commit_title="PR_TITLE"))
        ),
        Described(
            "create",
            {"kind": "repository", "org": "acme", "name": "api"},
            {"absent": True},
            {
                "visibility": "private",
                "topics": [],
                "has_wiki": False,
                "merge_commit_title": "PR_TITLE",
            },
        ),
    ),
    (
        UpdateRepo("api", changes={"has_wiki": False}, expect=SEEN | {"has_wiki": True}),
        Described(
            "update",
            BY_ID,
            {"name": "api", "visibility": "private", "topics": ["config"], "has_wiki": True},
            {"has_wiki": False},
        ),
    ),
    (
        SetMarks("api", MARKS, {"id": 9, "marks": None}),
        Described("mark", BY_ID, {"marks": None}, {"marks": VALUES}),
    ),
    (
        ArchiveRepo("api", REMOVED, {"id": 9, "marks": MARKS, "archived": False}),
        Described(
            "archive", BY_ID, {"marks": VALUES, "archived": False}, {"marks": REMOVED_VALUES}
        ),
    ),
    (
        RestoreRepo("api", {"id": 9, "archived": True}),
        Described("restore", BY_ID, {"archived": True}, {}),
    ),
]
IDS = [f"{described.op} {index}" for index, (_, described) in enumerate(CASES)]

"""Each repo operation, and how the plan format writes it: shared by describe's and read_back's
tests, which check one is the other's inverse."""

from dataclasses import replace

from tests.support.repo import MARKS, repo
from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RepoOperation,
    RestoreRepo,
    SetMarks,
    UpdateRepo,
)
from treepos.github.repository.owner import PendingOwner, RepoOwner
from treepos.github.repository.provider import ProviderSettings
from treepos.github.values import marks as properties

VALUES: dict[str, JSON] = {
    properties.TREE: "812044",
    properties.OWNER: "org",
    properties.HANDLE: "api",
    properties.STATUS: properties.MANAGED,
    properties.MARKS: properties.FORMAT,
}
REMOVED = replace(MARKS, status=properties.REMOVED)
REMOVED_VALUES: dict[str, JSON] = VALUES | {properties.STATUS: properties.REMOVED}
BY_ID: dict[str, JSON] = {"kind": "repository", "repo_id": 9, "name": "api"}
SEEN = {"id": 9, "name": "api", "visibility": "private", "topics": ("config",)}

CASES: list[tuple[RepoOperation, Described]] = [
    (
        CreateRepo(repo(visibility="public", topics=("config",), marks=MARKS)),
        Described(
            "create",
            {"kind": "repository", "org": "acme", "name": "api"},
            {"absent": True},
            {"visibility": "public", "topics": ["config"], "marks": VALUES},
        ),
    ),
    (
        CreateRepo(repo()),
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
        CreateRepo(repo(provider=ProviderSettings(has_wiki=False, merge_commit_title="PR_TITLE"))),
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
        SetMarks("api", replace(MARKS, owner=RepoOwner(7, "data")), {"id": 9, "marks": MARKS}),
        Described(
            "mark",
            BY_ID,
            {"marks": VALUES},
            {"owner": "data", "marks": VALUES | {properties.OWNER: "7"}},
        ),
    ),
    (
        CreateRepo(repo(marks=replace(MARKS, owner=PendingOwner("data")))),
        Described(
            "create",
            {"kind": "repository", "org": "acme", "name": "api"},
            {"absent": True},
            {
                "visibility": "private",
                "topics": [],
                "owner": "data",
                "marks": VALUES | {properties.OWNER: None},
            },
        ),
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

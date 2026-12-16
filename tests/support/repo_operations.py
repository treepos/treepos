"""Each repo operation, and how the plan format writes it: shared by describe's and read_back's
tests, which check one is the other's inverse."""

from tests.support.repo import MARKS, VALUES, repo
from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.github.repository.operations import (
    ArchiveRepo,
    CreateRepo,
    RepoOperation,
    RestoreRepo,
    SetProperties,
    UpdateRepo,
)
from treepos.github.repository.provider import ProviderSettings
from treepos.github.repository.repo_id import RepoId
from treepos.github.values import marks as properties

WRITTEN: dict[str, JSON] = {
    properties.OWNER: "org",
    properties.HANDLE: "api",
    properties.STATUS: properties.MANAGED,
    properties.MARKS: properties.FORMAT,
}
REMOVED = VALUES | {properties.STATUS: properties.REMOVED}
REMOVED_WRITTEN: dict[str, JSON] = WRITTEN | {properties.STATUS: properties.REMOVED}
BY_ID: dict[str, JSON] = {"kind": "repository", "repo_id": 9, "name": "api"}
SEEN = {"id": 9, "name": "api", "visibility": "private", "topics": ("config",)}

CASES: list[tuple[RepoOperation, Described]] = [
    (
        CreateRepo(repo(visibility="public", topics=("config",)), VALUES),
        Described(
            "create",
            {"kind": "repository", "org": "acme", "name": "api"},
            {"absent": True},
            {"visibility": "public", "topics": ["config"], "marks": WRITTEN},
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
        SetProperties("api", VALUES, {"id": 9, "marks": None}),
        Described("mark", BY_ID, {"marks": None}, {"marks": WRITTEN}),
    ),
    (
        SetProperties(
            "api", VALUES | {properties.OWNER: RepoId("data", 7)}, {"id": 9, "marks": MARKS}
        ),
        Described(
            "mark",
            BY_ID,
            {"marks": WRITTEN},
            {"owner": "data", "marks": WRITTEN | {properties.OWNER: "7"}},
        ),
    ),
    (
        CreateRepo(repo(), VALUES | {properties.OWNER: RepoId("data")}),
        Described(
            "create",
            {"kind": "repository", "org": "acme", "name": "api"},
            {"absent": True},
            {
                "visibility": "private",
                "topics": [],
                "owner": "data",
                "marks": WRITTEN | {properties.OWNER: None},
            },
        ),
    ),
    (
        ArchiveRepo("api", REMOVED, {"id": 9, "marks": MARKS, "archived": False}),
        Described(
            "archive", BY_ID, {"marks": WRITTEN, "archived": False}, {"marks": REMOVED_WRITTEN}
        ),
    ),
    (
        RestoreRepo("api", {"id": 9, "archived": True}),
        Described("restore", BY_ID, {"archived": True}, {}),
    ),
]
IDS = [f"{described.op} {index}" for index, (_, described) in enumerate(CASES)]

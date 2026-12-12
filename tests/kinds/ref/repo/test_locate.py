"""Where a `ref/repo` points."""

from typing import Any

import pytest
from tests.support.github_data import SHA
from tests.support.walk import built, built_ok, in_acme, written

from treepos.core.files import Branch, Commit, FileAt
from treepos.framework.parts import LocateError
from treepos.kinds.ref.repo.locate import locate

WITHIN = FileAt("org-tree", Branch("main"), ".treepos/base.yaml")


def repo_ref(at: dict[str, Any]) -> Any:
    return written("ref/repo", "web", repo="platform-config", path="repos/web.yaml", at=at)


@pytest.mark.parametrize(
    ("at", "revision"),
    [
        (written("revision/commit", sha=SHA), Commit(SHA)),
        (written("revision/branch", name="main"), Branch("main")),
    ],
)
def test_it_points_at_its_path_in_its_repo_at_its_revision(
    at: dict[str, Any], revision: Branch | Commit
) -> None:
    ref = built_ok(repo_ref(at))
    assert locate(ref, WITHIN, None).file == FileAt("platform-config", revision, "repos/web.yaml")


def test_a_repo_named_on_its_own_is_named_in_full_once_thats_known() -> None:
    ref = built_ok(repo_ref(written("revision/branch", name="main")))
    assert locate(ref, WITHIN, in_acme).file.repo == "acme/platform-config"


def test_it_may_point_at_another_owners_repo() -> None:
    document = written(
        "ref/repo",
        "web",
        repo="other-org/config",
        path="a.yaml",
        at=written("revision/branch", name="main"),
    )
    ref, _ = built(document)
    assert ref is not None
    assert locate(ref, WITHIN, in_acme).file.repo == "other-org/config"


def test_one_whose_revision_isnt_valid_points_nowhere() -> None:
    ref, findings = built(repo_ref(written("revision/commit", sha="abc")))
    assert [f.split(":")[0] for f in findings] == ["spec.at.spec.sha"]
    assert ref is not None
    with pytest.raises(LocateError, match="revision isn't valid"):
        locate(ref, WITHIN, None)


def test_it_points_with_the_renderer_it_names() -> None:
    at = written("revision/branch", name="main")
    ref = built_ok(
        written(
            "ref/repo", "web", repo="r", path="a.yaml", at=at, renderer=written("renderer/none")
        )
    )
    assert locate(ref, WITHIN, None).renderer == "renderer/none"

"""Where a `ref/file` points."""

import pytest
from tests.support.stub_kinds import kinds
from tests.support.walk import built, built_ok, written

from treepos.core.files import Branch, FileAt
from treepos.framework.parts import LocateError
from treepos.kinds.ref.file.locate import locate

KINDS = kinds()

WITHIN = FileAt("org-tree", Branch("main"), ".treepos/base.yaml")


def located(file: str) -> FileAt:
    ref, findings = built(written("ref/file", "docs", file=file), KINDS)
    assert (ref is not None, findings) == (True, [])
    assert ref is not None
    return locate(ref, WITHIN).file


def test_it_points_beside_the_file_its_written_in_in_the_same_repo_and_revision() -> None:
    at = located("./repos/docs.yaml")
    assert at == FileAt("org-tree", Branch("main"), ".treepos/repos/docs.yaml")


def test_out_of_the_repo_it_points_nowhere() -> None:
    with pytest.raises(LocateError, match="leaves the repo"):
        located("../../x.yaml")


def test_it_points_with_the_renderer_it_names() -> None:
    ref = built_ok(
        written("ref/file", "docs", file="d.yaml", renderer=written("renderer/none")), KINDS
    )
    assert locate(ref, WITHIN).renderer == "renderer/none"

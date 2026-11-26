"""The catalogue the engine ships."""

from treepos.catalogue import CATALOGUE


def test_the_shipped_catalogue_builds_with_every_kind() -> None:
    assert {"revision", "revision/branch", "revision/commit"} <= set(CATALOGUE.kinds)

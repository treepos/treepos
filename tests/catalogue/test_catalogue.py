"""The catalogue the engine ships."""

import pytest

from treepos.catalogue import CATALOGUE
from treepos.core.versions import Line, SemVer


def test_the_shipped_catalogue_builds_with_every_kind() -> None:
    assert {"revision", "revision/branch", "revision/commit"} <= set(CATALOGUE.kinds)


@pytest.mark.parametrize(
    ("holder", "field", "held"),
    [
        ("repository_config", "repositories", "repository"),
        ("repository", "config", "repository_config"),
        ("organization", "repositories", "repository"),
        ("runner", "top", "organization"),
    ],
)
def test_each_holder_above_a_0_2_config_has_a_0_2_that_takes_both_lines(
    holder: str, field: str, held: str
) -> None:
    old = CATALOGUE.definition(holder, SemVer.parse("0.1.0")).accepts[field][held]
    new = CATALOGUE.definition(holder, SemVer.parse("0.2.0")).accepts[field][held]
    assert (old, new) == (frozenset({Line(0, 1)}), frozenset({Line(0, 1), Line(0, 2)}))

"""A ruleset's diff: made where there's none, replaced whole by its ID where it isn't the one
declared, and nothing where it is."""

from dataclasses import replace

from treepos.github.ruleset.diff import diff
from treepos.github.ruleset.model import Ruleset
from treepos.github.ruleset.operations import CreateRuleset, UpdateRuleset

DESIRED = Ruleset("api", "treepos branch: main", ("refs/heads/main",), {"deletion": {}})


def test_one_not_there_is_made() -> None:
    assert diff(DESIRED, None) == (
        CreateRuleset("api", "treepos branch: main", ("refs/heads/main",), {"deletion": {}}),
    )


def test_one_as_declared_needs_nothing() -> None:
    assert diff(DESIRED, replace(DESIRED, id=7)) == ()


def test_one_otherwise_is_replaced_whole_by_its_id() -> None:
    live = replace(DESIRED, rules={"deletion": {}, "creation": {}}, bypass=({"a": 1},), id=7)
    assert diff(DESIRED, live) == (
        UpdateRuleset("api", "treepos branch: main", 7, ("refs/heads/main",), {"deletion": {}}),
    )

"""A ruleset is made where none has its name, and changed or deleted where the one its plan saw,
by ID, is still there."""

from treepos.github.ruleset.model import Ruleset
from treepos.github.ruleset.operations import CreateRuleset, DeleteRuleset, UpdateRuleset
from treepos.github.ruleset.precondition import unmet

NAME = "treepos branch: main"
LIVE = {"api/treepos branch: main": Ruleset("api", NAME, id=7)}


def test_one_is_made_only_where_none_has_its_name() -> None:
    assert unmet(CreateRuleset(Ruleset("api", NAME)), {}) is None
    assert unmet(CreateRuleset(Ruleset("API", NAME)), LIVE) is not None


def test_one_is_changed_or_deleted_only_where_its_id_is_still_there() -> None:
    assert unmet(UpdateRuleset(Ruleset("api", NAME), 7), LIVE) is None
    assert unmet(DeleteRuleset("api", NAME, 7), LIVE) is None
    assert unmet(UpdateRuleset(Ruleset("api", NAME), 8), LIVE) is not None
    assert unmet(DeleteRuleset("api", NAME, 7), {}) is not None

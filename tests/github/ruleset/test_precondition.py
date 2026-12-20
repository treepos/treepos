"""A ruleset is made where none has its name, and changed or deleted where the one its plan saw,
by ID, is still there, as its plan read it."""

from dataclasses import replace

from treepos.github.ruleset.model import Ruleset
from treepos.github.ruleset.operations import CreateRuleset, DeleteRuleset, UpdateRuleset
from treepos.github.ruleset.precondition import unmet

NAME = "treepos branch: main"
SEEN = Ruleset("api", NAME, ("refs/heads/main",), {"deletion": {}})
LIVE = {"api/treepos branch: main": replace(SEEN, id=7)}
WANTED = replace(SEEN, rules={"creation": {}})


def test_one_is_made_only_where_none_has_its_name() -> None:
    assert unmet(CreateRuleset(Ruleset("api", NAME)), {}) is None
    assert unmet(CreateRuleset(Ruleset("API", NAME)), LIVE) is not None


def test_one_is_changed_or_deleted_only_where_its_id_is_still_there() -> None:
    assert unmet(UpdateRuleset(WANTED, 7, SEEN), LIVE) is None
    assert unmet(DeleteRuleset(SEEN, 7), LIVE) is None
    assert unmet(UpdateRuleset(WANTED, 8, SEEN), LIVE) == (
        "api's ruleset treepos branch: main isn't the one its plan saw, ID 8, now"
    )
    assert unmet(DeleteRuleset(SEEN, 7), {}) == (
        "api's ruleset treepos branch: main isn't the one its plan saw, ID 7, now"
    )


def test_one_changed_by_hand_since_its_plan_is_neither_changed_nor_deleted() -> None:
    by_hand = {"api/treepos branch: main": replace(SEEN, id=7, enforcement="disabled")}
    said = "api's ruleset treepos branch: main isn't as its plan read it now"
    assert unmet(UpdateRuleset(WANTED, 7, SEEN), by_hand) == said
    assert unmet(DeleteRuleset(SEEN, 7), by_hand) == said

"""A ruleset waits for its repo and is within it; each nobody declares is deleted by its ID, with a
warning."""

from tests.support.repo import RUN

from treepos.core.codes import Code
from treepos.framework.notice import Notice
from treepos.github.ruleset.model import Ruleset
from treepos.github.ruleset.operations import CreateRuleset, DeleteRuleset
from treepos.github.ruleset.order import needs, remove, removing, within

NAME = "treepos branch: main"


def test_it_needs_and_is_within_its_repo_whatever_the_case() -> None:
    assert needs(CreateRuleset(Ruleset("API", NAME))) == (("repository", "api"),)
    assert within(Ruleset("API", NAME)) == (("repository", "api"),)


def test_each_undeclared_is_deleted_by_the_id_it_was_read_with_expecting_it_as_read() -> None:
    live = [Ruleset("api", NAME, id=7), Ruleset("web", "by hand", id=8)]
    assert remove(live, RUN) == (
        DeleteRuleset(Ruleset("api", NAME), 7),
        DeleteRuleset(Ruleset("web", "by hand"), 8),
    )


def test_each_deleted_is_warned_of() -> None:
    assert removing(DeleteRuleset(Ruleset("api", "by hand"), 8)) == (
        Notice(Code.RULESET_UNDECLARED, {"repo": "api", "name": "by hand"}),
    )

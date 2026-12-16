"""Entries under a policy: an entry is matched by its key, compared as its kind compares keys, and
never by its handle, a label; a key is written once in a list; and a holder's grant on the list an
entry is in opens the entry, less what a rule matching the entry takes out."""

from typing import Annotated, Any

import pytest
from tests.support.walk import written

from treepos.core.paths import NodePath
from treepos.framework.catalogue import Catalogue
from treepos.framework.errors import DefinitionError
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.spec import Spec
from treepos.kinds.policy import POLICY
from treepos.phases.compile.bounds import check_subtree_bounds
from treepos.phases.compile.tree import check_tree
from treepos.phases.compile.walk import build


class ChapterGitHub(Spec):
    name: str
    words: int = 1


class Chapter(Spec):
    github: ChapterGitHub


class BookGitHub(Spec):
    title: str
    pages: int = 1
    chapters: Annotated[Many[Held], Holds("chapter")] = ()


class Book(Spec):
    github: BookGitHub


class ShelfGitHub(Spec):
    books: Annotated[Many[Held], Holds("book")] = ()
    color: str = "oak"


class Shelf(Spec):
    github: ShelfGitHub = ShelfGitHub()


def _title(book: Book) -> str:
    return book.github.title


def _name(chapter: Chapter) -> str:
    return chapter.github.name


BOOK = Kind(name="book", role=Role.ENTRY, spec=Book, key=_title, compared=str.casefold)
CHAPTER = Kind(name="chapter", role=Role.ENTRY, spec=Chapter, key=_name)
SHELF = Kind(name="shelf", role=Role.OBJECT, spec=Shelf, node=True)
CATALOGUE = Catalogue.build([POLICY, SHELF, BOOK, CHAPTER])
SHELVES = {"handle": "shelves", "match": {"kind": "shelf"}, "writable": ["*"]}


def book(title: str, label: str | None = None, **github: Any) -> dict[str, Any]:
    return written("book", label, github={"title": title} | github)


def findings(
    *books: dict[str, Any], rules: list[dict[str, Any]] | None = None
) -> list[tuple[str, str]]:
    """What building a shelf of `books` finds, wrapped in a policy of `rules` if any are given,
    each where it's found."""
    shelf: dict[str, Any] = written("shelf", "oak", github={"books": list(books)})
    top = shelf if rules is None else written("policy", "p", rules=rules, child=shelf)
    outcome = build(top, catalogue=CATALOGUE, within=NodePath(), file_node=NodePath())
    tree = outcome.value
    checked = () if tree is None else (*check_tree(tree), *check_subtree_bounds(tree, frozenset()))
    return [(str(f.at), f.summary) for f in (*outcome.findings, *checked)]


def found(*books: dict[str, Any], rules: list[dict[str, Any]] | None = None) -> list[str]:
    return [summary for _, summary in findings(*books, rules=rules)]


def test_an_entry_kind_has_a_key_and_nothing_else_does() -> None:
    with pytest.raises(DefinitionError, match="an entry has a key"):
        Catalogue.build([Kind(name="book", role=Role.ENTRY, spec=Book)])
    with pytest.raises(DefinitionError, match="an entry has a key"):
        Catalogue.build([Kind(name="shelf", role=Role.OBJECT, spec=Shelf, key=str)])


def test_a_key_is_written_once_in_a_list_compared_as_its_kind_compares_keys() -> None:
    assert found(book("Dune"), book("Emma")) == []
    assert found(book("Dune"), book("DUNE")) == ["book DUNE is written twice here"]


def test_an_entrys_handle_is_a_label_which_may_repeat() -> None:
    assert found(book("Dune", "fav"), book("Emma", "fav")) == []


def test_a_rule_matches_an_entry_by_its_key_and_never_by_its_label() -> None:
    by_key = {"handle": "dune", "match": {"kind": "book", "key": "dune"}, "deny": True}
    by_label = {"handle": "fav", "match": {"kind": "book", "handle": "fav"}, "deny": True}
    rules = [SHELVES, by_key, by_label]
    assert found(book("Dune", "fav"), book("Emma", "fav"), rules=rules) == [
        "rule dune of policy p, by , denies book Dune"  # the policy stands at the root
    ]


def test_a_holders_grant_on_the_list_opens_its_entries() -> None:
    closed = [SHELVES | {"writable": ["github.color"]}]
    assert found(book("Dune", pages=3), rules=closed) == [  # the list, never each entry again
        "shelf oak's github.books isn't writable here: policy p doesn't allow it"
    ]
    assert found(book("Dune", pages=3), rules=[SHELVES]) == []


def test_a_bang_on_one_key_takes_a_field_out_of_that_entry_alone() -> None:
    no_pages = {
        "handle": "dune",
        "match": {"kind": "book", "key": "Dune"},
        "writable": ["!github.pages"],
    }
    findings = found(book("Dune", pages=3), book("Emma", pages=3), rules=[SHELVES, no_pages])
    assert findings == ["book Dune's github.pages isn't writable here: policy p doesn't allow it"]


def test_an_exclude_takes_an_entry_back_out_by_its_key() -> None:
    others = {
        "handle": "others",
        "match": {"kind": "book"},
        "exclude": {"key": "DUNE"},
        "deny": True,
    }
    assert found(book("Dune"), book("Emma"), rules=[SHELVES, others]) == [
        "rule others of policy p, by , denies book Emma"
    ]


def test_a_key_never_matches_an_object() -> None:
    oak = {"handle": "oak", "match": {"kind": "shelf", "key": "oak"}, "deny": True}
    assert found(rules=[SHELVES, oak]) == []


def test_a_required_rule_matches_an_entry_by_its_key() -> None:
    keep = {"handle": "keep", "match": {"kind": "book", "key": "Dune"}, "required": True}
    assert found(book("Dune"), rules=[SHELVES, keep]) == []
    assert len(found(book("Emma"), rules=[SHELVES, keep])) == 1


def test_an_entry_in_an_entry_is_opened_through_both_holders() -> None:
    no_words = {
        "handle": "one",
        "match": {"kind": "chapter", "key": "One"},
        "writable": ["!github.words"],
    }
    chapters = [written("chapter", github={"name": n, "words": 2}) for n in ("One", "Two")]
    assert found(book("Dune", chapters=chapters), rules=[SHELVES, no_words]) == [
        "chapter One's github.words isn't writable here: policy p doesn't allow it"
    ]


def test_a_policy_around_an_entry_takes_it_as_any_object() -> None:
    policies = {"handle": "policies", "match": {"kind": "policy"}, "writable": ["*"]}
    titles = {"handle": "titles", "match": {"kind": "book"}, "writable": ["github.title"]}
    inner = written("policy", "inner", rules=[titles], child=book("Dune", pages=3))
    assert found(inner, rules=[SHELVES, policies]) == [
        "book Dune's github.pages isn't writable here: policy inner doesn't allow it"
    ]


def test_a_key_written_twice_is_found_at_the_entry_inside_a_pass_through() -> None:
    policies = {"handle": "policies", "match": {"kind": "policy"}, "writable": ["*"]}
    books = {"handle": "books", "match": {"kind": "book"}, "writable": ["*"]}
    inner = written("policy", "inner", rules=[books], child=book("dune"))
    duplicate = findings(book("Dune"), inner, rules=[SHELVES, policies])
    assert duplicate == [
        ("spec.child.spec.github.books[1].spec.child", "book dune is written twice here")
    ]


def test_a_policy_around_an_inner_entry_takes_it_as_any_object() -> None:
    policies = {"handle": "policies", "match": {"kind": "policy"}, "writable": ["*"]}
    names = {"handle": "names", "match": {"kind": "chapter"}, "writable": ["github.name"]}
    one = written("chapter", github={"name": "One", "words": 2})
    inner = written("policy", "inner", rules=[names], child=one)
    assert found(book("Dune", chapters=[inner]), rules=[SHELVES, policies]) == [
        "chapter One's github.words isn't writable here: policy inner doesn't allow it"
    ]

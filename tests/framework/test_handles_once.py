"""Each object a holder holds has a handle of its own among those of its kind, and each entry a key
of its own, compared as its kind compares keys; an entry's handle is a label, which may repeat."""

from typing import Annotated, Any

from tests.support.walk import built_ok, written

from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.framework.handles_once import handles_once
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.spec import Spec


class Shelf(Spec):
    lamps: Annotated[Many[Held], Holds("lamp")] = ()
    vases: Annotated[Many[Held], Holds("vase")] = ()
    books: Annotated[Many[Held], Holds("book")] = ()


class Book(Spec):
    title: str


class Wrap(Spec):
    child: Held


def _title(book: Book) -> str:
    return book.title


CATALOGUE = Catalogue.build(
    [
        Kind(name="shelf", role=Role.OBJECT, spec=Shelf),
        Kind(name="lamp", role=Role.OBJECT, spec=Spec),
        Kind(name="vase", role=Role.OBJECT, spec=Spec),
        Kind(name="book", role=Role.ENTRY, spec=Book, key=_title, compared=str.casefold),
        Kind(name="wrap", role=Role.PASS_THROUGH, spec=Wrap),
    ]
)


def shelf(**held: list[dict[str, Any]]) -> Built:
    return built_ok(written("shelf", "oak", **held), CATALOGUE)


def book(title: str, label: str | None = None) -> dict[str, Any]:
    return written("book", label, title=title)


def wrap(child: dict[str, Any]) -> dict[str, Any]:
    return written("wrap", "guard", child=child)


def test_an_object_with_an_earlier_ones_handle_is_a_problem_at_its_handle() -> None:
    [found] = handles_once(shelf(lamps=[written("lamp", h) for h in ("a", "b", "a")]))
    assert str(found.at) == "spec.lamps[2].handle"
    assert "lamp a is declared twice here" in found.params["problem"]


def test_every_field_is_held_to_it() -> None:
    [found] = handles_once(shelf(vases=[written("vase", "a"), written("vase", "a")]))
    assert str(found.at) == "spec.vases[1].handle"


def test_another_kinds_handle_is_no_clash() -> None:
    assert (
        list(handles_once(shelf(lamps=[written("lamp", "a")], vases=[written("vase", "a")]))) == []
    )


def test_a_repeat_inside_a_pass_through_is_found_at_its_own_handle() -> None:
    [found] = handles_once(shelf(lamps=[written("lamp", "a"), wrap(written("lamp", "a"))]))
    assert str(found.at) == "spec.lamps[1].spec.child.handle"


def test_an_entrys_key_written_again_as_its_kind_compares_keys_is_a_problem_at_the_entry() -> None:
    assert list(handles_once(shelf(books=[book("Dune"), book("Emma")]))) == []
    [found] = handles_once(shelf(books=[book("Dune"), book("DUNE")]))
    assert (str(found.at), found.params["problem"]) == (
        "spec.books[1]",
        "book DUNE is written twice here",
    )


def test_an_entrys_handle_is_a_label_which_may_repeat() -> None:
    assert list(handles_once(shelf(books=[book("Dune", "fav"), book("Emma", "fav")]))) == []


def test_a_key_written_again_inside_a_pass_through_is_found_at_the_entry() -> None:
    [found] = handles_once(shelf(books=[book("Dune"), wrap(book("dune"))]))
    assert str(found.at) == "spec.books[1].spec.child"

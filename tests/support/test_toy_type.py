"""The toy object type: its given parts are its own, and the rest does nothing."""

from collections.abc import Sequence

from tests.support.toy_type import RUN, toy_type
from treepos.framework.described import Described
from treepos.framework.run import Run


def upper(word: str) -> str:
    return word.upper()


def made(desired: str, live: str | None) -> tuple[str, ...]:
    return (desired,)


def unchanged(desired: str, live: str | None) -> tuple[str, ...]:
    return ()


def all_of(lives: Sequence[str], run: Run) -> tuple[str, ...]:
    return tuple(lives)


def test_what_a_test_gives_is_the_types_own() -> None:
    kind = toy_type("word", upper, made)
    assert (kind.name, kind.address("a"), kind.diff("a", None)) == ("word", "A", ("a",))


def test_a_hook_a_test_gives_replaces_the_inert_one() -> None:
    kind = toy_type("word", upper, unchanged, remove=all_of)
    assert kind.remove(["a", "b"], RUN) == ("a", "b")


def test_the_hooks_a_test_leaves_out_do_nothing() -> None:
    kind = toy_type("word", upper, unchanged)
    assert kind.remove(["a"], RUN) == ()
    assert kind.describe("op", "acme") == Described("toy", {}, {}, {})
    assert kind.read_back(Described("toy", {}, {}, {}), "acme") is None
    assert kind.unmet("op", {"a": "a"}) is None
    assert (kind.needs("op"), kind.provides("op")) == ((), ())

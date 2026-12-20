"""A policy's checks across what it passes through: distinct and required, and never a check
weighed against an ancestor's.

Each case reads example kinds declared here, so none rests on a shipped kind's fields: a shelf holds
books and wings, a wing holds an annex, which holds books, and a book may hold its readers, a value.
The shelf, a wing and an annex are nodes.
"""

from typing import Annotated, Any, Literal

from tests.support.trees import DELEGATION, policy
from tests.support.walk import built_ok, written

from treepos.core.codes import Code, Effect
from treepos.core.paths import NodePath
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.spec import Spec
from treepos.kinds.policy import POLICY
from treepos.phases.compile.bounds import check_subtree_bounds
from treepos.phases.compile.walk import build


class Readers(Spec):
    names: Many[str] = ()


class BookGitHub(Spec):
    name: str
    privacy: Literal["secret", "closed"] | None = None
    readers: Annotated[Held | None, Holds("readers")] = None


class Book(Spec):
    github: BookGitHub


class Annex(Spec):
    books: Annotated[Many[Held], Holds("book")] = ()


class Named(Spec):
    name: str


class Wing(Spec):
    github: Named
    annex: Annotated[Held | None, Holds("annex")] = None


class Shelf(Spec):
    books: Annotated[Many[Held], Holds("book")] = ()
    wings: Annotated[Many[Held], Holds("wing")] = ()


KINDS = Catalogue.build(
    [
        POLICY,
        Kind(name="shelf", role=Role.OBJECT, spec=Shelf, node=True),
        Kind(name="wing", role=Role.OBJECT, spec=Wing, node=True),
        Kind(name="annex", role=Role.OBJECT, spec=Annex, node=True),
        Kind(name="book", role=Role.OBJECT, spec=Book),
        Kind(name="readers", role=Role.VALUE, spec=Readers),
    ]
)
BOOKS: dict[str, Any] = {"handle": "books", "match": {"kind": "book"}, "writable": ["*"]}
READERS: dict[str, Any] = {"handle": "readers", "match": {"kind": "readers"}, "writable": ["*"]}
EVERYTHING: dict[str, Any] = {"handle": "all", "match": {"kind": "*"}, "writable": ["*"]}


def book(name: str, *readers: str, **github: Any) -> dict[str, Any]:
    """Book `name`, with `github` over its settings, and its `readers` if it has any."""
    if readers:
        github["readers"] = {"kind": "readers", "spec": {"names": list(readers)}}
    return written("book", name, github={"name": name} | github)


def shelf(**spec: Any) -> dict[str, Any]:
    return written("shelf", "acme", **spec)


def west_wing(*books: dict[str, Any]) -> dict[str, Any]:
    """Wing west, whose annex holds `books`."""
    annex = written("annex", "west", books=list(books))
    return written("wing", "west", github={"name": "west"}, annex=annex)


def found(*books: dict[str, Any]) -> list[tuple[Code, str, str]]:
    """Each finding a shelf of `books` makes as compile checks it."""
    return found_in(shelf(books=list(books)))


def found_in(top: dict[str, Any]) -> list[tuple[Code, str, str]]:
    """Each finding `top` makes as compile checks it: as each object is read, then across each
    subtree, knowing the nodes those hold."""
    walked = build(top, catalogue=KINDS, within=NodePath(), file_node=NodePath())
    assert walked.value is not None
    held = frozenset(f.node for f in walked.findings if f.effect is Effect.NODE)
    findings = (*walked.findings, *check_subtree_bounds(walked.value, held))
    return [(f.code, str(f.at), f.summary) for f in findings]


def codes(found_: list[tuple[Code, str, str]]) -> list[Code]:
    return [code for code, _, _ in found_]


def test_distinct_counts_the_values_at_its_path_across_every_match_below_nested_ones_too() -> None:
    at_most_one = READERS | {"distinct": {"path": "names[]", "max": 1}}
    assert found(policy("p", book("devs", "will"), BOOKS, at_most_one)) == []
    assert found(policy("p", book("devs", "will", "ann"), BOOKS, at_most_one)) == [
        (
            Code.POLICY_VIOLATION,
            "spec.books[0].spec.child",
            "2 values at names[] below policy p, by acme, whose rule readers allows at most 1",
        )
    ]


def test_an_ancestors_distinct_still_holds_where_a_policy_below_allows_more() -> None:
    five = READERS | {"distinct": {"path": "names[]", "max": 5}}
    one = READERS | {"distinct": {"path": "names[]", "max": 1}}
    inner = policy("inner", book("devs", "will", "ann"), BOOKS, five)
    assert found(policy("outer", inner, BOOKS, one, DELEGATION)) == [
        (
            Code.POLICY_VIOLATION,
            "spec.books[0].spec.child.spec.child",
            "2 values at names[] below policy outer, by acme, whose rule readers allows at most 1",
        )
    ]


def test_distinct_counts_the_values_of_every_object_below_together() -> None:
    west = west_wing(book("devs", "will"), book("ops", "ann"))
    one = {
        "handle": "readers",
        "match": {"kind": "readers"},
        "distinct": {"path": "names[]", "max": 1},
    }
    assert found_in(shelf(wings=[policy("p", west, EVERYTHING, one)])) == [
        (
            Code.POLICY_VIOLATION,
            "spec.wings[0].spec.child",
            "2 values at names[] below policy p, by acme, whose rule readers allows at most 1",
        )
    ]


def test_a_required_rule_is_met_by_any_match_below_a_nested_one_too() -> None:
    required = {"handle": "some-readers", "match": {"kind": "readers"}, "required": True}
    assert found(policy("p", book("devs", "will"), BOOKS, READERS, required)) == []
    keep_ops = {"handle": "keep-ops", "match": {"kind": "book", "handle": "ops"}, "required": True}
    assert found(policy("p", book("devs"), BOOKS, keep_ops)) == [
        (
            Code.POLICY_VIOLATION,
            "spec.books[0].spec.child",
            "nothing below policy p, by acme, is what its rule keep-ops requires",
        )
    ]


def test_an_ancestors_required_rule_still_holds_where_a_policy_below_requires_nothing() -> None:
    keep_ops = {"handle": "keep-ops", "match": {"kind": "book", "handle": "ops"}, "required": True}
    inner = policy("inner", book("devs"), BOOKS)
    assert found(policy("outer", inner, BOOKS, keep_ops, DELEGATION)) == [
        (
            Code.POLICY_VIOLATION,
            "spec.books[0].spec.child.spec.child",
            "nothing below policy outer, by acme, is what its rule keep-ops requires",
        )
    ]


def test_a_rule_requiring_and_denying_a_match_fails_with_or_without_one() -> None:
    both = {"handle": "ops", "match": {"kind": "book", "handle": "ops"}, "required": True}
    both |= {"deny": True}
    assert found(policy("p", book("devs"), BOOKS, both)) == [
        (
            Code.POLICY_VIOLATION,
            "spec.books[0].spec.child",
            "nothing below policy p, by acme, is what its rule ops requires",
        )
    ]
    assert found(policy("p", book("ops"), BOOKS, both)) == [
        (
            Code.POLICY_VIOLATION,
            "spec.books[0].spec.child",
            "rule ops of policy p, by acme, denies book ops",
        )
    ]


def test_neither_is_checked_where_a_node_below_is_held_even_by_a_refused_write() -> None:
    keep_ops = {"handle": "keep-ops", "match": {"kind": "book", "handle": "ops"}, "required": True}
    held = frozenset({NodePath()})  # the node the walk puts these objects in
    top = built_ok(shelf(books=[policy("p", book("devs"), BOOKS, keep_ops)]), KINDS)
    assert check_subtree_bounds(top, held) == ()
    names_only = BOOKS | {"writable": ["github.name"]}
    refused = found(policy("p", book("devs", privacy="closed"), names_only, keep_ops))
    assert codes(refused) == [Code.POLICY_VIOLATION]  # the refused write, which holds the shelf
    assert "isn't writable" in refused[0][2]


def names(*globs: str) -> dict[str, Any]:
    return BOOKS | {"validate": [{"path": "github.name", "glob": list(globs)}]}


def test_a_glob_wider_than_an_ancestors_is_no_error_and_the_ancestors_glob_still_holds() -> None:
    wider = names("*")
    outer = names("platform-*", "platform")
    assert found(policy("outer", policy("inner", book("platform"), wider), outer, DELEGATION)) == []
    [(code, at, summary)] = found(
        policy("outer", policy("inner", book("ops"), wider), outer, DELEGATION)
    )
    assert (code, at) == (
        Code.POLICY_VIOLATION,
        "spec.books[0].spec.child.spec.child.spec.github.name",
    )
    assert summary == "book ops's github.name fails rule books of policy outer, by acme"


def privacy(**keywords: Any) -> dict[str, Any]:
    return BOOKS | {"validate": [{"path": "github.privacy", **keywords}]}


def test_a_check_looser_than_an_ancestors_is_no_warning_and_both_run() -> None:
    either = privacy(**{"in": ["closed", "secret"]})
    closed = privacy(const="closed")
    assert (
        found(
            policy(
                "outer", policy("inner", book("devs", privacy="closed"), either), closed, DELEGATION
            )
        )
        == []
    )
    [(code, _, summary)] = found(
        policy("outer", policy("inner", book("devs", privacy="secret"), either), closed, DELEGATION)
    )
    assert (code, summary) == (
        Code.POLICY_VIOLATION,
        "book devs's github.privacy fails rule books of policy outer, by acme",
    )


def test_a_required_rule_is_met_only_by_a_match_its_when_holds_on() -> None:
    closed = [{"path": "github.privacy", "const": "closed"}]
    a_closed_book = {"handle": "a-closed-book", "match": {"kind": "book", "when": closed}}
    required = a_closed_book | {"required": True}
    assert found(policy("p", book("devs", privacy="closed"), BOOKS, required)) == []
    assert found(policy("p", book("devs", privacy="secret"), BOOKS, required)) == [
        (
            Code.POLICY_VIOLATION,
            "spec.books[0].spec.child",
            "nothing below policy p, by acme, is what its rule a-closed-book requires",
        )
    ]


def a_policy(rule: str, **match: Any) -> dict[str, Any]:
    """A rule requiring a policy, of `match` over its kind."""
    return {"handle": rule, "match": {"kind": "policy"} | match, "required": True}


def test_neither_a_policy_nor_one_above_it_is_in_its_own_subtree() -> None:
    alone = policy("p", book("devs"), BOOKS, a_policy("a-policy"))
    assert found(alone) == [
        (
            Code.POLICY_VIOLATION,
            "spec.books[0].spec.child",
            "nothing below policy p, by acme, is what its rule a-policy requires",
        )
    ]
    inner = policy("inner", book("devs"), BOOKS, a_policy("a-policy"))
    assert found(policy("outer", inner, BOOKS, DELEGATION)) == [
        (
            Code.POLICY_VIOLATION,
            "spec.books[0].spec.child.spec.child",
            "nothing below policy inner, by acme, is what its rule a-policy requires",
        )
    ]


def test_every_policy_inside_is_in_the_subtree_not_only_the_next() -> None:
    mid = policy("mid", policy("inner", book("devs"), BOOKS, DELEGATION), BOOKS, DELEGATION)
    both = (a_policy("has-mid", handle="mid"), a_policy("has-inner", handle="inner"))
    assert found(policy("outer", mid, BOOKS, DELEGATION, *both)) == []


def test_a_policy_in_a_nested_node_is_in_the_subtree_at_that_nodes_depth() -> None:
    west = west_wing(policy("inner", book("devs"), BOOKS))
    in_the_annex = a_policy("has-inner", handle="inner", depth=1)
    assert found_in(shelf(wings=[policy("p", west, EVERYTHING, in_the_annex)])) == []
    in_the_wing = a_policy("has-inner", handle="inner", depth=0)
    assert found_in(shelf(wings=[policy("p", west, EVERYTHING, in_the_wing)])) == [
        (
            Code.POLICY_VIOLATION,
            "spec.wings[0].spec.child",
            "nothing below policy p, by acme, is what its rule has-inner requires",
        )
    ]


def test_a_policy_the_policy_wraps_directly_is_at_depth_0() -> None:
    inner = policy("inner", shelf(books=[book("devs")]), EVERYTHING)
    at_the_child = a_policy("has-inner", handle="inner", depth=0)
    assert found_in(policy("p", inner, EVERYTHING, DELEGATION, at_the_child)) == []


def test_a_matchs_depth_is_how_many_nodes_below_the_policys_child_it_is() -> None:
    top = shelf(wings=[west_wing(book("devs", "will"))])

    def found_needing(kind: str, depth: int) -> list[tuple[Code, str]]:
        """Each finding's code and place: a policy at the root names no node to say it's by."""
        need = {"handle": "need", "match": {"kind": kind, "depth": depth}, "required": True}
        return [(code, at) for code, at, _ in found_in(policy("p", top, EVERYTHING, need))]

    unmet = [(Code.POLICY_VIOLATION, "spec.child")]
    assert found_needing("shelf", 0) == []  # the child itself
    assert (found_needing("wing", 0), found_needing("wing", 1)) == (unmet, [])
    assert (found_needing("annex", 1), found_needing("annex", 2)) == (unmet, [])
    # a book isn't a node, so its readers are as deep as the annex holding it
    assert (found_needing("readers", 1), found_needing("readers", 2)) == (unmet, [])


def test_a_distincts_depth_counts_only_the_matches_down_to_it() -> None:
    west = west_wing(book("devs", "will"), book("ops", "ann"))

    def one(depth: int) -> dict[str, Any]:
        match = {"kind": "readers", "depth": depth}
        return READERS | {"match": match, "distinct": {"path": "names[]", "max": 1}}

    assert found_in(shelf(wings=[policy("p", west, EVERYTHING, one(0))])) == []
    assert found_in(shelf(wings=[policy("p", west, EVERYTHING, one(1))])) == [
        (
            Code.POLICY_VIOLATION,
            "spec.wings[0].spec.child",
            "2 values at names[] below policy p, by acme, whose rule readers allows at most 1",
        )
    ]


def test_one_value_over_a_distincts_max_is_said_as_one() -> None:
    none = READERS | {"distinct": {"path": "names[]", "max": 0}}
    assert found(policy("p", book("devs", "will"), BOOKS, none)) == [
        (
            Code.POLICY_VIOLATION,
            "spec.books[0].spec.child",
            "1 value at names[] below policy p, by acme, whose rule readers allows at most 0",
        )
    ]

"""A policy's defaults: what they fill on the objects below, as each is read, and what's wrong.

Each case wraps a book, or a wing's annex, in policies, reads it, and looks at the object as it ends
up and at what's found. What's read is example kinds declared here, so no case rests on a shipped
kind's fields but a ref's own: a shelf, a node, holds books and wings; a book may hold its readers,
a value; a wing, a node too, holds an annex, which holds chapters, entries, and may have a plan.
"""

from typing import Annotated, Any, Literal, Self

import pytest
from pydantic import model_validator
from tests.support.trees import DELEGATION, policy
from tests.support.walk import written

from treepos.core.outcome import Outcome
from treepos.core.paths import NodePath
from treepos.framework.bounded import Bounded, Written
from treepos.framework.built import Built
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.pass_through import Wrapping
from treepos.framework.placed import Placed
from treepos.framework.sets import Set
from treepos.framework.spec import Spec
from treepos.kinds.policy import POLICY
from treepos.kinds.policy.bounds import bounds
from treepos.kinds.ref import REF
from treepos.kinds.ref.file import REF_FILE
from treepos.kinds.renderer import RENDERER
from treepos.kinds.renderer.none import RENDERER_NONE
from treepos.phases.compile.validate import validate
from treepos.phases.compile.walk import build


class Readers(Spec):
    names: Many[str] = ()


class BookGitHub(Spec):
    name: str
    parent: str | None = None
    privacy: Literal["secret", "closed"] | None = None
    description: str | None = None
    readers: Annotated[Held | None, Holds("readers")] = None

    @model_validator(mode="after")
    def _secret_only_at_the_top(self) -> Self:
        if self.privacy == "secret" and self.parent is not None:
            raise ValueError("a secret book has no parent")
        return self


class Book(Spec):
    github: BookGitHub
    previously: Set[str] = ()


class Section(Spec):
    title: str
    page: int | None = None


class ChapterGitHub(Spec):
    name: str
    sections: Many[Section] = ()


class Chapter(Spec):
    github: ChapterGitHub


class Plan(Spec):
    steps: Many[Section] = ()


class AnnexGitHub(Spec):
    visibility: Literal["private", "public"] = "private"
    topics: Set[str] = ()
    has_wiki: bool | None = None
    plan: Plan | None = None
    chapters: Annotated[Many[Held], Holds("chapter")] = ()


class Annex(Spec):
    github: AnnexGitHub = AnnexGitHub()


class Named(Spec):
    name: str


class Wing(Spec):
    github: Named
    annex: Annotated[Held | None, Holds("annex")] = None


class Shelf(Spec):
    books: Annotated[Many[Held], Holds("book")] = ()
    wings: Annotated[Many[Held], Holds("wing")] = ()


def _name(chapter: Chapter) -> str:
    return chapter.github.name


KINDS = Catalogue.build(
    [
        POLICY,
        REF,
        REF_FILE,
        RENDERER,
        RENDERER_NONE,
        Kind(name="shelf", role=Role.OBJECT, spec=Shelf, node=True),
        Kind(name="wing", role=Role.OBJECT, spec=Wing, node=True),
        Kind(name="annex", role=Role.OBJECT, spec=Annex),
        Kind(name="book", role=Role.OBJECT, spec=Book),
        Kind(name="chapter", role=Role.ENTRY, spec=Chapter, key=_name),
        Kind(name="readers", role=Role.VALUE, spec=Readers),
    ]
)
BOOKS = {"handle": "books", "match": {"kind": "book"}, "writable": ["*"]}
AT = "spec.books[0].spec.child.spec.github"


def book(name: str, **github: Any) -> dict[str, Any]:
    return written("book", name, github={"name": name} | github)


def shelf(**spec: Any) -> dict[str, Any]:
    return written("shelf", "acme", **spec)


def read(top: dict[str, Any]) -> tuple[Built, list[tuple[str, str]]]:
    outcome = build(top, catalogue=KINDS, within=NodePath(), file_node=NodePath())
    assert outcome.value is not None
    return outcome.value, [(str(f.at), f.summary) for f in outcome.findings]


def defaulted(*defaults: dict[str, Any], rule: dict[str, Any] = BOOKS) -> dict[str, Any]:
    return rule | {"defaults": list(defaults)}


def a_book(wrapped: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]]]:
    """Book devs's GitHub settings as it ends up, wrapped as `wrapped` says, and what's found."""
    top, found = read(shelf(books=[wrapped]))
    [devs] = [c.built for c in top.children if c.built.placed.definition.name == "book"]
    return devs.placed.spec.github.model_dump(), found


def an_annex(annex: dict[str, Any], *rules: dict[str, Any]) -> tuple[Built, list[tuple[str, str]]]:
    """Wing west's annex as it ends up, `annex` wrapped in a policy of `rules`, and what's found."""
    west = written("wing", "west", github={"name": "west"}, annex=policy("p", annex, *rules))
    top, found = read(shelf(wings=[west]))
    [wing] = [c.built for c in top.children]
    [built] = [c.built for c in wing.children]
    return built, found


def test_a_default_fills_a_field_the_file_leaves_unwritten() -> None:
    rule = defaulted({"path": "github.description", "value": "Platform"})
    github, found = a_book(policy("p", book("devs"), rule))
    assert (github["description"], found) == ("Platform", [])


def test_a_written_value_stands_whatever_its_value_null_included() -> None:
    rule = defaulted({"path": "github.description", "value": "Platform"})
    assert a_book(policy("p", book("devs", description="Ours"), rule))[0]["description"] == "Ours"
    assert a_book(policy("p", book("devs", description=None), rule))[0]["description"] is None


def test_the_nearest_policy_fills_first_then_each_rule_in_file_order() -> None:
    outer = defaulted({"path": "github.description", "value": "outer"})
    inner_first = defaulted({"path": "github.description", "value": "first"})
    inner_second = defaulted(
        {"path": "github.description", "value": "second"},
        {"path": "github.privacy", "value": "secret"},
        rule=BOOKS | {"handle": "second"},
    )
    inner = policy("inner", book("devs"), inner_first, inner_second)
    github, found = a_book(policy("outer", inner, outer, DELEGATION))
    assert (github["description"], github["privacy"], found) == ("first", "secret", [])


def test_a_default_a_policy_above_doesnt_allow_is_an_error_and_fills_nothing() -> None:
    outer = BOOKS | {"writable": ["*", "!github.description"]}
    inner = policy("inner", book("devs"), defaulted({"path": "github.description", "value": "x"}))
    github, found = a_book(policy("outer", inner, outer, DELEGATION))
    assert github["description"] is None
    assert found == [
        (
            "spec.books[0].spec.child.spec.child.spec.github.description",
            "book devs's github.description isn't filled with the default \"x\" from rule books of"
            " policy inner, by acme: policy outer above it doesn't allow it",
        )
    ]


def test_a_default_on_a_path_its_own_policy_keeps_closed_is_a_fixed_value() -> None:
    fixed = defaulted(
        {"path": "github.privacy", "value": "closed"},
        rule=BOOKS | {"writable": ["*", "!github.privacy"]},
    )
    github, found = a_book(policy("p", book("devs"), fixed))
    assert (github["privacy"], found) == ("closed", [])
    github, found = a_book(policy("p", book("devs", privacy="secret"), fixed))
    assert github["privacy"] == "secret"  # as written: the finding holds its node
    assert found == [
        (
            f"{AT}.privacy",
            "book devs's github.privacy isn't writable here: policy p doesn't allow it",
        )
    ]


def test_a_default_never_fills_a_field_holding_objects() -> None:
    readers: dict[str, Any] = {"kind": "readers", "spec": {}}
    filled: list[tuple[str, Any]] = [("github.readers", readers), ("github.readers.spec", {})]
    for path, value in filled:
        _, found = a_book(policy("p", book("devs"), defaulted({"path": path, "value": value})))
        [(at, summary)] = found
        assert at == f"{AT}.{path.removeprefix('github.')}"
        assert "a default never fills a field holding objects" in summary


def test_a_default_the_kind_refuses_is_the_defaults_error_and_fills_nothing() -> None:
    rule = defaulted(
        {"path": "github.privacy", "value": "secret"},
        {"path": "github.description", "value": "x"},
    )
    github, found = a_book(policy("p", book("devs", parent="Platform"), rule))
    assert (github["privacy"], github["description"]) == (None, None)
    [(_, summary)] = found
    assert summary.startswith("book devs isn't valid with the default")
    assert '"secret" from rule books' in summary


def test_a_default_naming_a_field_the_kind_lacks_is_refused_naming_it() -> None:
    rule = defaulted({"path": "github.wiki", "value": False})
    _, [(at, summary)] = a_book(policy("p", book("devs"), rule))
    assert at == f"{AT}.wiki"
    assert "the default false from rule books of policy p, by acme" in summary


def test_an_object_not_valid_as_written_is_filled_by_nothing() -> None:
    rule = defaulted({"path": "github.description", "value": "x"})
    top = shelf(books=[policy("p", book("devs", privacy="open"), rule)])
    found = build(top, catalogue=KINDS, within=NodePath(), file_node=NodePath()).findings
    assert [f.code.value for f in found] == ["schema_invalid"]


def test_a_check_on_a_filled_value_runs_and_its_failure_names_the_default() -> None:
    rule = defaulted({"path": "github.privacy", "value": "secret"}) | {
        "validate": [{"path": "github.privacy", "const": "closed"}]
    }
    _, found = a_book(policy("p", book("devs"), rule))
    assert found == [
        (
            f"{AT}.privacy",
            "book devs's github.privacy fails rule books of policy p, by acme; the value is the"
            ' default "secret" from rule books of policy p, by acme',
        )
    ]


def test_a_default_creates_the_mappings_on_its_way() -> None:
    annexes = {
        "handle": "annexes",
        "match": {"kind": "annex"},
        "writable": ["*"],
        "defaults": [{"path": "github.topics", "value": ["platform"]}],
    }
    built, found = an_annex(written("annex", "west"), annexes)
    assert (built.placed.spec.github.topics, found) == (("platform",), [])


def test_a_value_written_on_the_way_stops_a_default_under_it() -> None:
    rule = defaulted({"path": "github.description.text", "value": "x"})
    github, found = a_book(policy("p", book("devs", description="Ours"), rule))
    assert (github["description"], found) == ("Ours", [])


def test_the_nearest_policy_above_that_refuses_a_default_is_named() -> None:
    closed = BOOKS | {"writable": ["*", "!github.description"]}
    inner = policy("inner", book("devs"), defaulted({"path": "github.description", "value": "x"}))
    middle = policy("middle", inner, closed, DELEGATION)
    _, found = a_book(policy("outer", middle, closed, DELEGATION))
    assert [s for _, s in found if "isn't filled" in s] == [
        "book devs's github.description isn't filled with the default \"x\" from rule books of"
        " policy inner, by acme: policy middle above it doesn't allow it"
    ]


def configured(written_github: dict[str, Any], *defaults: dict[str, Any]) -> tuple[Any, list[Any]]:
    """Wing west's annex's GitHub settings as they end up, written with `written_github` below a
    policy's `defaults`, and what's found."""
    annexes = {"handle": "annexes", "match": {"kind": "annex"}, "writable": ["*"]}
    annex = written("annex", "west", github=written_github)
    built, found = an_annex(annex, annexes | {"defaults": list(defaults)})
    return built.placed.spec.github, found


def test_a_written_list_or_mapping_is_never_merged_into() -> None:
    github, found = configured(
        {"topics": ["ours"]}, {"path": "github.topics", "value": ["platform"]}
    )
    assert (github.topics, found) == (("ours",), [])
    github, _ = configured({"topics": ["ours"]}, {"path": "github", "value": {"has_wiki": False}})
    assert github.has_wiki is None


def test_a_written_list_stops_a_default_naming_a_field_in_it() -> None:
    github, found = configured({"topics": ["ours"]}, {"path": "github.topics.name", "value": "x"})
    assert (github.topics, found) == (("ours",), [])


def test_a_warning_only_a_default_causes_is_found() -> None:
    _, found = configured({}, {"path": "github.topics", "value": ["a", "a"]})
    assert [at for at, _ in found] == ["spec.wings[0].spec.annex.spec.child.spec.github.topics"]


def test_a_refs_own_fields_are_never_filled() -> None:
    renderer: dict[str, Any] = {"kind": "renderer/none", "spec": {}}
    rule = {
        "handle": "refs",
        "match": {"kind": "ref/*"},
        "defaults": [{"path": "renderer", "value": renderer}],
    }
    wrapper = validate(policy("p", book("devs"), rule), catalogue=KINDS, node=NodePath()).value
    spec: dict[str, object] = {"file": "devs.yaml"}
    ref = {"kind": "ref/file", "handle": "devs", "spec": spec}
    placed = validate(ref, catalogue=KINDS, node=NodePath()).value
    assert wrapper is not None
    assert placed is not None

    def never(_: dict[str, object]) -> Outcome[Placed[Any] | None]:
        raise AssertionError("a ref is never validated again")

    chain = [Wrapping(Built(wrapper, NodePath()), 0)]
    assert bounds(chain, Written(placed, spec, never)) == Bounded(placed)


@pytest.mark.parametrize("kept_first", [False, True], ids=["kept rule last", "kept rule first"])
def test_a_default_with_brackets_fills_each_element_that_leaves_it_unwritten(
    kept_first: bool,
) -> None:
    kept = {"handle": "kept", "match": {"kind": "book"}, "deny": False}
    filling = {
        "handle": "policies",
        "match": {"kind": "policy"},
        "writable": ["*"],
        "defaults": [{"path": "rules[].deny", "value": True}],
    }
    inner = policy("inner", book("devs"), *((kept, BOOKS) if kept_first else (BOOKS, kept)))
    _, found = read(shelf(books=[policy("outer", inner, BOOKS, filling)]))
    assert found == [  # rule books is filled, and rule kept keeps what it writes
        (
            "spec.books[0].spec.child.spec.child",
            "rule books of policy inner, by acme, denies book devs",
        )
    ]


def test_a_default_on_each_element_its_policy_keeps_closed_is_a_fixed_value_for_each() -> None:
    def chapter_pages(*sections: dict[str, Any]) -> tuple[list[Any], list[str]]:
        chapter = {
            "kind": "chapter",
            "spec": {"github": {"name": "one", "sections": list(sections)}},
        }
        annex = written("annex", "west", github={"chapters": [chapter]})
        rules = [
            {"handle": "annexes", "match": {"kind": "annex"}, "writable": ["*"]},
            {
                "handle": "pages",
                "match": {"kind": "chapter"},
                "writable": ["*", "!github.sections[].page"],
                "defaults": [{"path": "github.sections[].page", "value": 15}],
            },
        ]
        built, found = an_annex(annex, *rules)
        [one] = [c.built for c in built.children]
        sections_now = one.placed.spec.github.sections
        return [(s.title, s.page) for s in sections_now], [summary for _, summary in found]

    assert chapter_pages({"title": "intro"}, {"title": "end"}) == (
        [("intro", 15), ("end", 15)],
        [],
    )
    assert chapter_pages({"title": "intro"}, {"title": "end", "page": 1})[1] == [
        "chapter one's github.sections[].page isn't writable here: policy p doesn't allow it"
    ]


def test_a_default_with_brackets_finds_its_list_however_deep() -> None:
    steps = {"plan": {"steps": [{"title": "draft"}, {"title": "ship"}]}}
    github, found = configured(steps, {"path": "github.plan.steps[].page", "value": 15})
    assert ([(s.title, s.page) for s in github.plan.steps], found) == (
        [("draft", 15), ("ship", 15)],
        [],
    )


def test_a_default_with_brackets_fills_nothing_where_there_is_no_list() -> None:
    rule = defaulted({"path": "previously[].x", "value": 1})
    assert a_book(policy("p", book("devs"), rule))[1] == []


def test_a_default_steps_into_each_element_of_each_nested_list() -> None:
    named = BOOKS | {"validate": [{"path": "github.name", "glob": ["*"]}]}
    filling = {
        "handle": "policies",
        "match": {"kind": "policy"},
        "writable": ["*"],
        "defaults": [{"path": "rules[].validate[].const", "value": "ops"}],
    }
    inner = policy("inner", book("devs"), named)
    _, found = read(shelf(books=[policy("outer", inner, BOOKS, filling)]))
    assert [summary for _, summary in found] == [
        "book devs's github.name fails rule books of policy inner, by acme"
    ]


def test_a_rules_defaults_fill_only_where_it_matches_the_object_as_written() -> None:
    closing = defaulted({"path": "github.privacy", "value": "closed"})
    closed: dict[str, Any] = {
        "handle": "closed",
        "match": {"kind": "book", "when": [{"path": "github.privacy", "const": "closed"}]},
        "defaults": [{"path": "github.description", "value": "Closed"}],
    }
    github, _ = a_book(policy("p", book("devs"), closing, closed))
    assert (github["privacy"], github["description"]) == ("closed", None)
    github, _ = a_book(policy("p", book("devs", privacy="closed"), closing, closed))
    assert github["description"] == "Closed"


def test_a_rules_when_met_by_its_kinds_default_lets_its_defaults_fill() -> None:
    private = {"path": "github.visibility", "const": "private"}
    annexes = {
        "handle": "annexes",
        "match": {"kind": "annex", "when": [private]},
        "writable": ["*"],
        "defaults": [{"path": "github.topics", "value": ["internal"]}],
    }
    built, found = an_annex(written("annex", "west"), annexes)
    assert (built.placed.spec.github.topics, found) == (("internal",), [])


def test_a_policy_above_lets_a_default_fill_where_its_rule_matches_the_object_as_written() -> None:
    closed = [{"path": "github.privacy", "const": "closed"}]
    outer = {"handle": "closed", "match": {"kind": "book", "when": closed}, "writable": ["*"]}
    inner = defaulted({"path": "github.description", "value": "Ours"})

    def wrapped(**github: Any) -> dict[str, Any]:
        return policy("outer", policy("inner", book("devs", **github), inner), outer, DELEGATION)

    github, found = a_book(wrapped(privacy="closed"))
    assert (github["description"], found) == ("Ours", [])
    github, found = a_book(wrapped(privacy="secret"))
    assert github["description"] is None
    assert any("isn't filled with" in summary and "policy outer" in summary for _, summary in found)


def test_a_default_never_meets_the_when_of_the_policy_above_that_lets_it_fill() -> None:
    closed = [{"path": "github.privacy", "const": "closed"}]
    outer = {"handle": "closed", "match": {"kind": "book", "when": closed}, "writable": ["*"]}
    closing = defaulted({"path": "github.privacy", "value": "closed"})
    wrapped = policy("outer", policy("inner", book("devs"), closing), outer, DELEGATION)
    github, found = a_book(wrapped)
    assert github["privacy"] is None
    assert any(
        "github.privacy isn't filled with" in summary and "policy outer" in summary
        for _, summary in found
    )

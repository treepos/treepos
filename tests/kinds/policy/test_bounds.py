"""A policy chain's verdict on what's below it: writable fields, the policies' defaults, and checks,
on each object as it's read, and on a ref before it's fetched.

Each case wraps what's read in policies and reads it, as example kinds declared here, so none rests
on a shipped kind's fields. A chain's verdict reads a shelf, which holds books and wings; a wing
holds an annex, which holds books and chapters. The shelf, a wing and an annex are nodes; chapters
and a book's members are entries. A ref's reads realms and widgets, through the shipped refs.
"""

import json
from functools import partial
from typing import Annotated, Any, Literal

import pytest
from pydantic import ValidationInfo, field_validator
from tests.support.trees import DELEGATION, policy
from tests.support.walk import read_files, written

from treepos.core.codes import Code
from treepos.core.files import Branch, FileAt
from treepos.core.findings import Finding
from treepos.core.paths import NodePath
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.sets import Set
from treepos.framework.spec import Spec
from treepos.kinds.policy import POLICY
from treepos.kinds.ref import REF
from treepos.kinds.ref.file import REF_FILE
from treepos.kinds.renderer import RENDERER
from treepos.kinds.renderer.none import RENDERER_NONE
from treepos.phases.compile.walk import build


class Named(Spec):
    name: str


class Member(Spec):
    github: Named


class Part(Spec):
    title: str
    chapters: Annotated[Many[Held], Holds("chapter")] = ()


class BookGitHub(Spec):
    name: str
    tags: Set[str] = ()
    parts: tuple[Part, ...] = ()
    privacy: Literal["secret", "closed"] | None = None
    description: str = ""
    members: Annotated[Many[Held], Holds("member")] = ()

    @field_validator("description")
    @classmethod
    def _unsaid_if_secret(cls, description: str, info: ValidationInfo) -> str:
        if description and info.data.get("privacy") == "secret":
            raise ValueError("a secret book has no description")
        return description


class Book(Spec):
    github: BookGitHub
    previously: Set[str] = ()


class Chapter(Spec):
    github: Named


class AnnexGitHub(Spec):
    visibility: Literal["private", "public"] | None = None
    chapters: Annotated[Many[Held], Holds("chapter")] = ()


class Annex(Spec):
    github: AnnexGitHub = AnnexGitHub()
    books: Annotated[Many[Held], Holds("book")] = ()


class Wing(Spec):
    github: Named
    annex: Annotated[Held | None, Holds("annex")] = None


class Shelf(Spec):
    books: Annotated[Many[Held], Holds("book")] = ()
    wings: Annotated[Many[Held], Holds("wing")] = ()


def _name(entry: Member | Chapter) -> str:
    return entry.github.name


KINDS = Catalogue.build(
    [
        POLICY,
        Kind(name="shelf", role=Role.OBJECT, spec=Shelf, node=True),
        Kind(name="wing", role=Role.OBJECT, spec=Wing, node=True),
        Kind(name="annex", role=Role.OBJECT, spec=Annex, node=True),
        Kind(name="book", role=Role.OBJECT, spec=Book),
        Kind(name="chapter", role=Role.ENTRY, spec=Chapter, key=_name),
        Kind(name="member", role=Role.ENTRY, spec=Member, key=_name),
    ]
)
BOOKS = {"handle": "books", "match": {"kind": "book"}}
RULES = "spec.books[0].spec.child.spec.rules"


def book(name: str, *, previously: list[str] | None = None, **github: Any) -> dict[str, Any]:
    spec: dict[str, Any] = {"github": {"name": name} | github}
    if previously is not None:
        spec["previously"] = previously
    return written("book", name, **spec)


def shelf(**spec: Any) -> dict[str, Any]:
    return written("shelf", "acme", **spec)


def verdict(*books: dict[str, Any]) -> list[tuple[str, str]]:
    return verdict_in(shelf(books=list(books)))


def verdict_in(top: dict[str, Any]) -> list[tuple[str, str]]:
    found = build(top, catalogue=KINDS, within=NodePath(), file_node=NodePath()).findings
    assert all(f.code is Code.POLICY_VIOLATION for f in found)
    return [(str(f.at), f.summary) for f in found]


def with_a_book_one_node_below(book_depth: int) -> list[tuple[str, str]]:
    """What a policy around wing west says of book devs, which its annex, a node, holds one node
    below the policy's child, where the policy's grant for books reaches `book_depth`."""
    west = written(
        "wing",
        "west",
        github={"name": "west"},
        annex=written("annex", "west", books=[book("devs")]),
    )
    rules = [
        {"handle": "wings", "match": {"kind": "wing"}, "writable": ["*"]},
        {"handle": "annexes", "match": {"kind": "annex", "depth": 1}, "writable": ["*"]},
        {"handle": "books", "match": {"kind": "book", "depth": book_depth}, "writable": ["*"]},
    ]
    return verdict_in(shelf(wings=[policy("p", west, *rules)]))


def said(found: list[tuple[str, str]], at: str, *parts: str) -> bool:
    """Whether a finding at `at` has each of `parts` in its summary."""
    return any(where == at and all(part in summary for part in parts) for where, summary in found)


def test_with_no_rules_nothing_below_may_be_written() -> None:
    assert verdict(policy("p", book("devs"))) == [
        (
            "spec.books[0].spec.child.spec.github.name",
            "book devs's github.name isn't writable here: policy p doesn't allow it",
        )
    ]


def test_a_rule_makes_its_kinds_fields_writable_and_its_checks_run_on_the_values() -> None:
    names = BOOKS | {
        "writable": ["*"],
        "validate": [{"path": "github.name", "glob": ["platform-*"]}],
    }
    assert verdict(policy("p", book("platform-devs"), names)) == []
    assert verdict(policy("p", book("devs"), names)) == [
        (
            "spec.books[0].spec.child.spec.github.name",
            "book devs's github.name fails rule books of policy p, by acme",
        )
    ]


def test_a_check_failing_on_a_refused_write_is_left_to_the_refusal() -> None:
    rule = BOOKS | {
        "writable": ["*", "!github.privacy"],
        "validate": [
            {"path": "github.privacy", "in": ["closed"]},
            {"path": "github.description", "const": "Ours"},
        ],
    }
    found = verdict(policy("p", book("devs", privacy="secret"), rule))
    assert [summary for _, summary in found] == [
        "book devs's github.privacy isn't writable here: policy p doesn't allow it",
        "book devs's github.description fails rule books of policy p, by acme",
    ]


def test_only_a_check_on_a_refused_path_or_under_it_is_left_to_the_refusal() -> None:
    rule = BOOKS | {
        "writable": ["github.*"],
        "validate": [
            {"path": "previously[]", "const": "z"},  # each refused element: left
            {"path": "previously", "includes": ["z"]},  # the list holding them: reported
            {"path": "github.*", "const": "z"},  # nothing under it refused: reported
        ],
    }
    found = verdict(policy("p", book("devs", previously=["a", "b"]), rule))
    assert [summary for _, summary in found] == [
        "book devs's previously[] isn't writable here: policy p doesn't allow it",
        "book devs's previously fails rule books of policy p, by acme",
        "book devs's github.* fails rule books of policy p, by acme",
    ]


def test_every_policy_above_applies_at_once_and_the_nearest_refusing_is_named() -> None:
    outer = BOOKS | {"writable": ["*"]}
    inner = BOOKS | {"writable": ["github.name"]}
    wrapped = policy(
        "outer", policy("inner", book("devs", privacy="closed"), inner), outer, DELEGATION
    )
    [(at, summary)] = verdict(wrapped)
    assert at == "spec.books[0].spec.child.spec.child.spec.github.privacy"
    assert "policy inner doesn't allow it" in summary


def test_a_policy_below_another_is_written_only_where_a_rule_makes_policies_writable() -> None:
    outer = BOOKS | {"writable": ["*"]}
    found = verdict(
        policy("outer", policy("inner", book("devs"), BOOKS | {"writable": ["*"]}), outer)
    )
    assert said(found, f"{RULES}[0].handle", "policy inner's rules[].handle isn't writable")
    assert said(found, f"{RULES}[0].writable[0]", "policy inner's rules[].writable[] isn't")


def test_a_rule_that_denies_its_kind_fails_every_match() -> None:
    deny = BOOKS | {"deny": True}
    assert (
        "spec.books[0].spec.child",
        "rule books of policy p, by acme, denies book devs",
    ) in verdict(policy("p", book("devs"), deny))


def test_a_rule_that_denies_its_kind_and_checks_it_fails_every_match_and_each_check() -> None:
    checked = BOOKS | {"deny": True, "validate": [{"path": "github.privacy", "const": "secret"}]}
    found = verdict(policy("p", book("devs", privacy="closed"), checked | {"writable": ["*"]}))
    assert found == [
        ("spec.books[0].spec.child", "rule books of policy p, by acme, denies book devs"),
        (
            "spec.books[0].spec.child.spec.github.privacy",
            "book devs's github.privacy fails rule books of policy p, by acme",
        ),
    ]


def test_a_rules_handle_and_exclude_choose_what_it_applies_to() -> None:
    only_ops = {
        "handle": "ops",
        "match": {"kind": "book", "handle": "o*"},
        "writable": ["*"],
        "validate": [{"path": "github.privacy", "const": "secret"}],
    }
    assert verdict(policy("p", book("devs"), only_ops, BOOKS | {"writable": ["*"]})) == []
    excluded = only_ops | {"exclude": {"handle": "ops"}}
    assert (
        verdict(policy("p", book("ops", privacy="closed"), excluded, BOOKS | {"writable": ["*"]}))
        == []
    )


@pytest.mark.parametrize(
    "outer",
    [["github.name"], ["*", "!github.privacy"]],
    ids=["an ancestor not granting it", "an ancestor taking it out"],
)
@pytest.mark.parametrize("granted", ["github.privacy", "github"])
def test_a_grant_wider_than_an_ancestors_is_no_error_and_the_ancestor_still_refuses_the_write(
    outer: list[str], granted: str
) -> None:
    inner = BOOKS | {"writable": [granted]}
    below = policy("inner", book("devs", privacy="closed"), inner)
    found = verdict(policy("outer", below, BOOKS | {"writable": outer}, DELEGATION))
    assert (
        "spec.books[0].spec.child.spec.child.spec.github.privacy",
        "book devs's github.privacy isn't writable here: policy outer doesn't allow it",
    ) in found
    assert not any(at.startswith(RULES) for at, _ in found)


def test_a_grant_at_depth_0_refuses_a_write_one_node_below() -> None:
    assert with_a_book_one_node_below(0) == [
        (
            "spec.wings[0].spec.child.spec.annex.spec.books[0].spec.github.name",
            "book devs's github.name isn't writable here: policy p doesn't allow it",
        )
    ]


def test_a_grant_at_depth_1_allows_it() -> None:
    assert with_a_book_one_node_below(1) == []


BASE = FileAt("org-tree", Branch("main"), ".treepos/base.yaml")
DOCS = BASE.beside("widgets/docs.yaml")
SUB = BASE.beside("sub.yaml")


class Realm(Spec):
    realms: Annotated[Many[Held], Holds("realm")] = ()
    widgets: Annotated[Many[Held], Holds("widget")] = ()


class Widget(Spec):
    pass


REFS = Catalogue.build(
    [
        POLICY,
        REF,
        REF_FILE,
        RENDERER,
        RENDERER_NONE,
        Kind(name="realm", role=Role.OBJECT, spec=Realm, node=True),
        Kind(name="widget", role=Role.OBJECT, spec=Widget),
    ]
)
realm, widget, wrap = (partial(written, kind) for kind in ("realm", "widget", "policy"))


def file_ref(handle: str, file: str) -> dict[str, Any]:
    return written("ref/file", handle, file=file)


def read(files: dict[FileAt, dict[str, Any]]) -> list[Finding]:
    """The findings of reading `BASE`, with `files` for the refs to read."""
    texts = {at: json.dumps(content) for at, content in files.items()}
    return list(read_files(texts, BASE, catalogue=REFS).findings)


def refused(findings: list[Finding]) -> list[tuple[Code, FileAt | None, str]]:
    return [(f.code, f.file, str(f.at)) for f in findings]


DENY_REFS = {"handle": "no-refs", "match": {"kind": "ref/*"}, "deny": True}
VIOLATION = Code.POLICY_VIOLATION


def test_a_ref_a_rule_denies_is_refused_at_the_ref_and_never_fetched() -> None:
    wrapped = wrap("p", rules=[DENY_REFS], child=file_ref("docs", "widgets/docs.yaml"))
    findings = read({BASE: realm("acme", widgets=[wrapped])})  # docs.yaml isn't there to fetch
    assert refused(findings) == [(VIOLATION, BASE, "spec.widgets[0].spec.child")]
    assert "no-refs" in findings[0].summary  # which rule refused it


def test_a_rules_checks_run_on_a_refs_own_fields_before_its_fetched() -> None:
    only_widgets = {
        "handle": "widget-files",
        "match": {"kind": "ref/file"},
        "validate": [{"path": "file", "glob": ["widgets/*"]}],
    }
    inside = wrap("p", rules=[only_widgets], child=file_ref("docs", "widgets/docs.yaml"))
    assert read({BASE: realm("acme", widgets=[inside]), DOCS: widget("docs")}) == []
    outside = wrap("p", rules=[only_widgets], child=file_ref("docs", "docs.yaml"))
    findings = read({BASE: realm("acme", widgets=[outside])})  # nor is docs.yaml there to fetch
    assert refused(findings) == [(VIOLATION, BASE, "spec.widgets[0].spec.child.spec.file")]


def test_a_ref_written_in_the_node_a_policys_child_is_is_at_depth_0() -> None:
    at_the_child = DENY_REFS | {"match": {"kind": "ref/*", "handle": "inner", "depth": 0}}
    realms = {"handle": "realms", "match": {"kind": "realm"}, "writable": ["*"]}
    wrapped = wrap("p", rules=[at_the_child, realms], child=file_ref("sub", "sub.yaml"))
    findings = read(
        {
            BASE: realm("acme", realms=[wrapped]),
            SUB: realm("sub", widgets=[file_ref("inner", "widgets/docs.yaml")]),
        }
    )
    assert refused(findings) == [(VIOLATION, SUB, "spec.widgets[0]")]


def test_a_policy_outside_another_has_the_node_below_both_at_depth_0() -> None:
    at_the_child = {"handle": "here", "match": {"kind": "realm", "depth": 0}, "deny": True}
    policies = {"handle": "policies", "match": {"kind": "policy"}, "writable": ["*"]}
    inner = wrap("inner", child=realm("x"))
    outer = wrap("outer", rules=[at_the_child, policies], child=inner)
    findings = read({BASE: realm("acme", realms=[outer])})
    assert refused(findings) == [(VIOLATION, BASE, "spec.realms[0].spec.child.spec.child")]


def test_the_ref_a_policys_child_is_is_the_childs_own_at_depth_0() -> None:
    own = DENY_REFS | {"match": {"kind": "ref/*", "depth": 0}}
    wrapped = wrap("p", rules=[own], child=file_ref("sub", "sub.yaml"))
    findings = read({BASE: realm("acme", realms=[wrapped])})
    assert refused(findings) == [(VIOLATION, BASE, "spec.realms[0].spec.child")]


def test_a_ref_in_a_node_written_below_the_policys_child_is_at_that_nodes_depth() -> None:
    at_the_child = DENY_REFS | {"match": {"kind": "ref/*", "depth": 0}}
    realms = {"handle": "realms", "match": {"kind": "realm"}, "writable": ["*"]}
    deeper = realm("deeper", widgets=[file_ref("docs", "widgets/docs.yaml")])
    wrapped = wrap("p", rules=[at_the_child, realms], child=realm("sub", realms=[deeper]))
    assert read({BASE: realm("acme", realms=[wrapped]), DOCS: widget("docs")}) == []


def test_a_refs_own_fields_are_never_refused_as_not_writable_since_its_field_governs_it() -> None:
    wrapped = wrap("p", child=file_ref("docs", "widgets/docs.yaml"))  # no rules: nothing writable
    assert read({BASE: realm("acme", widgets=[wrapped]), DOCS: widget("docs")}) == []


def test_a_bang_reaches_only_what_its_own_rule_matches() -> None:
    rules = (
        BOOKS | {"writable": ["*"]},
        {
            "handle": "ops",
            "match": {"kind": "book", "handle": "ops"},
            "writable": ["!github.privacy"],
        },
    )
    assert verdict(policy("p", book("devs", privacy="closed"), *rules)) == []
    found = verdict(policy("p", book("ops", privacy="closed"), *rules))
    assert found == [
        (
            "spec.books[0].spec.child.spec.github.privacy",
            "book ops's github.privacy isn't writable here: policy p doesn't allow it",
        )
    ]


def test_a_refused_list_of_values_is_refused_once_for_its_elements() -> None:
    found = verdict(
        policy("p", book("devs", previously=["a", "b"]), BOOKS | {"writable": ["github.*"]})
    )
    assert found == [
        (
            "spec.books[0].spec.child.spec.previously[0]",
            "book devs's previously[] isn't writable here: policy p doesn't allow it",
        )
    ]


def test_each_element_may_be_writable_while_the_list_written_empty_isnt() -> None:
    elements = BOOKS | {"writable": ["github.*", "previously[]"]}
    assert verdict(policy("p", book("devs", previously=["a"]), elements)) == []
    found = verdict(policy("p", book("devs", previously=[]), elements))
    assert [summary for _, summary in found] == [
        "book devs's previously isn't writable here: policy p doesn't allow it"
    ]


def test_a_writable_path_reaching_into_a_field_holding_objects_is_refused() -> None:
    reaching = BOOKS | {"writable": ["*", "!github.members.spec"]}
    found = verdict(policy("p", book("devs"), reaching))
    assert [summary for _, summary in found] == [
        "rule books of policy p, by acme, writes !github.members.spec, which reaches into"
        " github.members, a field holding objects: a rule on their own kind says what's writable"
        " on them"
    ]


def test_a_bang_rule_takes_out_nothing_from_what_it_excludes() -> None:
    rules = (
        BOOKS | {"writable": ["*"]},
        BOOKS | {"handle": "closed", "exclude": {"handle": "ops"}, "writable": ["!github.privacy"]},
    )
    assert verdict(policy("p", book("ops", privacy="closed"), *rules)) == []
    assert len(verdict(policy("p", book("devs", privacy="closed"), *rules))) == 1


def test_a_refused_field_of_every_element_is_refused_once_named_by_its_path() -> None:
    second = BOOKS | {"handle": "names", "writable": ["github.name"]}
    inner = policy("inner", book("devs"), BOOKS | {"writable": ["*"]}, second)
    policies = {
        "handle": "policies",
        "match": {"kind": "policy"},
        "writable": ["child", "rules[].handle", "rules[].match"],
    }
    found = verdict(policy("outer", inner, BOOKS | {"writable": ["*"]}, policies))
    assert [s for _, s in found] == [
        "policy inner's rules[].writable[] isn't writable here: policy outer doesn't allow it"
    ]


@pytest.mark.parametrize("entry", ["!github.members.*", "github.members.spec"])
def test_any_step_under_a_field_holding_objects_is_refused(entry: str) -> None:
    found = verdict(policy("p", book("devs"), BOOKS | {"writable": ["*", entry]}))
    assert [(at, f"writes {entry}, which reaches into github.members" in s) for at, s in found] == [
        ("spec.books[0].spec.child", True)
    ]


def test_a_step_under_a_field_holding_objects_in_each_element_of_a_list_is_refused() -> None:
    reaching = BOOKS | {"writable": ["*", "github.parts[].chapters.spec"]}
    assert [s for _, s in verdict(policy("p", book("devs"), reaching))] == [
        "rule books of policy p, by acme, writes github.parts[].chapters.spec, which reaches into"
        " github.parts.chapters, a field holding objects: a rule on their own kind says what's"
        " writable on them"
    ]


def test_a_field_holding_objects_may_itself_be_writable() -> None:
    assert (
        verdict(policy("p", book("devs"), BOOKS | {"writable": ["github.*", "github.members"]}))
        == []
    )


CLOSED = [{"path": "github.privacy", "const": "closed"}]


def test_a_rule_whose_when_doesnt_hold_grants_and_checks_nothing() -> None:
    # Its grant covers the field its when reads, so the child may write that field only as closed.
    closed_books = {
        "handle": "closed",
        "match": {"kind": "book", "when": CLOSED},
        "writable": ["*"],
        "validate": [{"path": "github.name", "glob": ["platform-*"]}],
    }
    assert verdict(policy("p", book("platform-devs", privacy="closed"), closed_books)) == []
    found = verdict(policy("p", book("devs", privacy="secret"), closed_books))
    assert [summary for _, summary in found] == [
        "book devs's github.name isn't writable here: policy p doesn't allow it",
        "book devs's github.privacy isn't writable here: policy p doesn't allow it",
    ]


def test_a_rule_matches_on_a_value_a_policys_default_fills() -> None:
    closing = BOOKS | {
        "writable": ["github.name"],
        "defaults": [{"path": "github.privacy", "value": "closed"}],
    }
    denied = {"handle": "no-closed", "match": {"kind": "book", "when": CLOSED}, "deny": True}
    assert verdict(policy("p", book("devs"), closing, denied)) == [
        ("spec.books[0].spec.child", "rule no-closed of policy p, by acme, denies book devs")
    ]


def test_an_excludes_when_takes_out_each_object_it_holds_on() -> None:
    secret = {
        "handle": "secret",
        "match": {"kind": "book"},
        "validate": [{"path": "github.privacy", "const": "secret"}],
        "exclude": {"when": [{"path": "github.description", "glob": ["legacy*"]}]},
    }
    legacy = book("devs", privacy="closed", description="legacy book")
    assert verdict(policy("p", legacy, secret, BOOKS | {"writable": ["*"]})) == []
    assert said(
        verdict(policy("p", book("devs", privacy="closed"), secret, BOOKS | {"writable": ["*"]})),
        "spec.books[0].spec.child.spec.github.privacy",
        "fails rule secret",
    )


def test_a_rules_when_reads_a_value_its_file_writes_even_where_that_write_is_refused() -> None:
    names = BOOKS | {"writable": ["github.name"]}
    denied = {"handle": "no-closed", "match": {"kind": "book", "when": CLOSED}, "deny": True}
    found = verdict(policy("p", book("devs", privacy="closed"), names, denied))
    assert [summary for _, summary in found] == [
        "book devs's github.privacy isn't writable here: policy p doesn't allow it",
        "rule no-closed of policy p, by acme, denies book devs",
    ]


CHAPTER = {"kind": "chapter", "spec": {"github": {"name": "one"}}}


def in_a_wing(annex: dict[str, Any]) -> list[tuple[str, str]]:
    """What's said of `annex` as wing west's."""
    return verdict_in(shelf(wings=[written("wing", "west", github={"name": "west"}, annex=annex)]))


def test_a_holders_when_decides_whether_its_grant_opens_its_entries() -> None:
    def annex_of(visibility: str) -> list[tuple[str, str]]:
        annex = written("annex", "west", github={"visibility": visibility, "chapters": [CHAPTER]})
        private = {"path": "github.visibility", "const": "private"}
        annexes = {
            "handle": "private",
            "match": {"kind": "annex", "when": [private]},
            "writable": ["*"],
        }
        return in_a_wing(policy("p", annex, annexes))

    assert annex_of("private") == []
    refused = [summary for _, summary in annex_of("public")]
    assert "annex west's github.chapters isn't writable here: policy p doesn't allow it" in refused
    assert not any("chapter one" in summary for summary in refused)


def test_a_when_met_only_by_a_policys_default_grants_what_the_file_writes() -> None:
    annex = written("annex", "west", github={"chapters": [CHAPTER]})
    public = {
        "handle": "public",
        "match": {"kind": "annex"},
        "defaults": [{"path": "github.visibility", "value": "public"}],
    }
    opened = {
        "handle": "opened",
        "match": {"kind": "annex", "when": [{"path": "github.visibility", "const": "public"}]},
        "writable": ["*"],
    }
    assert in_a_wing(policy("p", annex, public, opened)) == []


def filling(*defaults: tuple[str, Any]) -> dict[str, Any]:
    """A rule for books, writing anything, with `defaults`, each a path and its value."""
    return BOOKS | {"writable": ["*"], "defaults": [{"path": p, "value": v} for p, v in defaults]}


def test_an_error_after_a_warning_the_defaults_cause_names_only_the_default_behind_it() -> None:
    rule = filling(("github.tags", ["a", "a"]), ("github.privacy", "open"))
    [(at, summary)] = verdict(policy("p", book("devs"), rule))
    assert at == "spec.books[0].spec.child.spec.github.privacy"
    assert summary.startswith(
        'book devs isn\'t valid with the default "open" from rule books of policy p, by acme, which'
        " fill nothing: "
    )


def test_an_error_at_no_path_a_default_fills_names_every_default() -> None:
    rule = filling(("github.privacy", "secret"), ("previously", ["x"]))
    assert verdict(policy("p", book("devs", description="ours"), rule)) == [
        (
            "spec.books[0].spec.child.spec.github.description",
            'book devs isn\'t valid with the default "secret" from rule books of policy p, by acme'
            ' and the default ["x"] from rule books of policy p, by acme, which fill nothing: a'
            " secret book has no description",
        )
    ]


@pytest.mark.parametrize(
    ("repeated", "filled"), [("github.tags", "previously"), ("previously", "github.tags")]
)
def test_a_warning_as_written_isnt_the_defaults_beside_a_warning_that_is(
    repeated: str, filled: str
) -> None:
    as_written = book("devs", **{repeated.removeprefix("github."): ["a", "a"]})
    top = shelf(books=[policy("p", as_written, filling((filled, ["b", "b"])))])
    found = build(top, catalogue=KINDS, within=NodePath(), file_node=NodePath()).findings
    assert sorted((f.code, str(f.at)) for f in found) == sorted(
        (Code.VALUE_REPEATED, f"spec.books[0].spec.child.spec.{path}")
        for path in (repeated, filled)
    )

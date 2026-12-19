"""Every kind the catalogue holds, in every field that holds it and as the top file's object,
written inline, through a ref, through a ref to a file holding only a ref, inside a policy, as a
policy around a ref, and as a ref to a file holding a policy: each compiles to the tree inline
does, with the policy around the object written.

How a ref or a policy is read is the walk's, tested on toy kinds in
`tests/phases/compile/test_refs.py`; this holds the shipped kinds to it, so a kind or field added
later is covered too."""

import copy
import json
from collections.abc import Callable, Iterator
from typing import Any, cast

import pytest
from tests.support.org import organization
from tests.support.people import account, people
from tests.support.trees import member_list, policy, team
from tests.support.walk import compiled, written

from treepos.catalogue import CATALOGUE
from treepos.core.codes import Severity
from treepos.core.files import Branch, FileAt
from treepos.framework.built import Built
from treepos.framework.holds import holding_fields
from treepos.framework.kind import Role
from treepos.kinds.organization.top import TOP

type Document = dict[str, Any]
type Files = dict[str, Document]
type Path = tuple[str, ...]  # an object's place in the tree: the field holding it at each level

REPO, MAIN = "org-tree", Branch("main")
BASE = ".treepos/base.yaml"
EVERYTHING = {"handle": "everything", "match": {"kind": "*"}, "writable": ["*"]}
POLICY = "p"  # the policy a form writes, around the object


def described(document: Document, description: str) -> Document:
    return document | {"description": description}


# One of each kind a field holds, as written, with a handle so a ref can name it, and a description
# and a setting of its own, so a form that loses either shows. Each list field an org or a config
# holds is written, so `_put` adds to it.
EXAMPLES: dict[str, Document] = {
    "organization": described(
        organization(
            people=people(), teams=[], repositories=[], github={"blog": "https://acme.test"}
        ),
        "The org",
    ),
    "team": described(team("devs", "will", previously=["builders"]), "A team"),
    "repository": described(
        written("repository", "demo", github={"name": "demo"}, previously=["old"]), "A repo"
    ),
    # It declares a team, so it's a node of its own wherever it's written: one a ref brings in
    # from a file of its own always is.
    "repository_config": described(
        written(
            "repository_config",
            "demo",
            github={"description": "A demo", "access": {"teams": []}, "branches": []},
            teams=[team("qa", "will")],
            repositories=[],
        ),
        "A config",
    ),
    "people": described(people(), "Everyone"),
    "account": described(account("carol", 4, display_name="Carol"), "An account"),
    "member_source/list": described(member_list(["will"]) | {"handle": "devs-members"}, "Members"),
    # an entry, labelled so a ref can name it, its identity its pattern
    "branch_rule": described(
        written(
            "branch_rule",
            "main",
            github={"name": "main", "patterns": ["main"], "signed_commits": True},
        ),
        "A branch rule",
    ),
    # an entry, its identity its team: qa, which the config example declares
    "team_access": described(
        written("team_access", "qa", github={"team": "qa", "role": "maintain"}), "A team's access"
    ),
}

# Where each holder kind stands in an org that compiles, given the holder as written.
PLACES: dict[str, Callable[[Document], Document]] = {
    "organization": lambda holder: holder,
    "team": lambda holder: organization(people=people(), teams=[holder]),
    "repository": lambda holder: organization(people=people(), repositories=[holder]),
    # in repo site, its config's handle the repo's, so neither is the repo it may hold
    "repository_config": lambda holder: organization(
        people=people(),
        repositories=[
            written(
                "repository", "site", github={"name": "site"}, config=holder | {"handle": "site"}
            )
        ],
    ),
    "people": lambda holder: organization(people=holder),
}

# Fields left out, and why: a ref's own. They're never refs (`test_refs.py`), and what they hold
# only says where the ref's file is and how it's read: neither they nor the ref are in the tree, so
# a policy written there bounds nothing, and there's no object of theirs to compare.
NOT_COMPOSED = {("ref/file", "renderer"), ("ref/repo", "renderer"), ("ref/repo", "at")}


def _fields() -> Iterator[tuple[str, str, str]]:
    """Every holder kind, field and concrete kind the field takes, the top file's included."""
    for kind in TOP.kinds:
        yield "top", "", kind
    for holder in CATALOGUE.kinds:
        definition = CATALOGUE.definition(holder)
        if definition.kind.role is Role.CONTRACT:
            continue
        for path, holds in holding_fields(definition.spec).items():
            for held in holds.kinds:
                for kind in CATALOGUE.implementations(held) or (held,):
                    yield holder, path, kind


FIELDS = [(h, p, k) for h, p, k in _fields() if (h, p) not in NOT_COMPOSED]


def _put(holder: Document, path: str, held: Document) -> Document:
    """`holder` with `held` in its field at `path`: added to a list, or as the value."""
    placed = copy.deepcopy(holder)
    *outer, last = path.split(".")
    spec = placed["spec"]
    for name in outer:
        spec = spec.setdefault(name, {})
    current = spec.get(last)
    spec[last] = [*current, held] if isinstance(current, list) else held
    return placed


def ref(handle: str, file: str) -> Document:
    return described(written("ref/file", handle, file=file), "A ref")


def around(child: Document) -> Document:
    return described(policy(POLICY, child, EVERYTHING), "A policy")


# Each form: what's written at the field, and the files beside the top one it reads.
FORMS: dict[str, Callable[[Document], tuple[Document, Files]]] = {
    "inline": lambda held: (held, {}),
    "ref": lambda held: (ref(held["handle"], "held.yaml"), {"held.yaml": held}),
    "ref-to-ref": lambda held: (
        ref(held["handle"], "a.yaml"),
        {"a.yaml": ref(held["handle"], "b.yaml"), "b.yaml": held},
    ),
    "policy": lambda held: (around(held), {}),
    "policy-around-ref": lambda held: (
        around(ref(held["handle"], "held.yaml")),
        {"held.yaml": held},
    ),
    "ref-to-policy": lambda held: (ref(held["handle"], "held.yaml"), {"held.yaml": around(held)}),
}


def written_as(holder: str, path: str, kind: str, form: str) -> Files:
    """The tree's files, the top one at `BASE`, with `kind` written in `form` at the field."""
    at_field, beside = FORMS[form](copy.deepcopy(EXAMPLES[kind]))
    top = at_field if holder == "top" else PLACES[holder](_put(EXAMPLES[holder], path, at_field))
    return {BASE: top} | {f".treepos/{name}": document for name, document in beside.items()}


def compile_files(files: Files) -> tuple[Built, list[str]]:
    """The tree, and each error compiling it makes: a warning another check adds isn't this
    test's."""
    texts = {path: json.dumps(document) for path, document in files.items()}
    outcome = compiled({REPO: {MAIN: texts}}, FileAt(REPO, MAIN, BASE), holds=TOP)
    errors = [f for f in outcome.findings if f.code.info.severity is Severity.ERROR]
    said = [f"{f.code.value} {f.at}: {f.summary}" for f in errors]
    assert outcome.value is not None, said
    return outcome.value, said


def shape(built: Built) -> tuple[Any, ...]:
    """What an object is, wherever it was written: its kind, handle, description, node and spec
    but for what its fields hold, which are its children, each by its field."""
    placed = built.placed
    spec: dict[str, Any] = placed.spec.model_dump(mode="json", by_alias=True)
    for path in holding_fields(placed.definition.spec):
        *outer, last = path.split(".")
        inner = spec
        for name in outer:
            inner = cast(dict[str, Any], inner.get(name) or {})
        inner.pop(last, None)
    children = tuple((str(child.at), shape(child.built)) for child in built.children)
    return (placed.definition.name, placed.handle, placed.description, built.node, spec, children)


def _objects(built: Built, path: Path = ()) -> Iterator[tuple[Path, Built]]:
    yield path, built
    for child in built.children:
        yield from _objects(child.built, (*path, str(child.at)))


def policies(tree: Built) -> list[tuple[Path, str | None, str | None]]:
    """Each pass-through in the tree, by its handle and description, with the place of the object
    it's around."""
    return [
        (path, wrapper.placed.handle, wrapper.placed.description)
        for path, built in _objects(tree)
        for wrapper in built.wrapped_by
    ]


def place_of(tree: Built, kind: str, handle: str) -> Path:
    """Where the one object of `kind` with `handle` is in the tree."""
    (path,) = (
        path
        for path, built in _objects(tree)
        if (built.placed.definition.name, built.placed.handle) == (kind, handle)
    )
    return path


@pytest.mark.parametrize("form", [form for form in FORMS if form != "inline"])
@pytest.mark.parametrize(
    ("holder", "path", "kind"), FIELDS, ids=[f"{h}.{p}={k}" if p else h for h, p, k in FIELDS]
)
def test_each_kind_compiles_to_the_same_tree_however_its_written(
    holder: str, path: str, kind: str, form: str
) -> None:
    inline, inline_errors = compile_files(written_as(holder, path, kind, "inline"))
    assert inline_errors == []
    tree, errors = compile_files(written_as(holder, path, kind, form))
    assert errors == []
    assert shape(tree) == shape(inline)
    around_it = [(place_of(inline, kind, EXAMPLES[kind]["handle"]), POLICY, "A policy")]
    assert policies(tree) == (around_it if "policy" in form else [])


def test_every_kind_a_field_holds_has_an_example_and_every_holder_a_place() -> None:
    assert {kind for _, _, kind in FIELDS} <= set(EXAMPLES)
    assert {holder for holder, _, _ in FIELDS} - {"top"} <= set(PLACES)


def test_each_field_left_out_is_still_one_the_catalogue_has() -> None:
    assert {(holder, path) for holder, path, _ in _fields()} >= NOT_COMPOSED

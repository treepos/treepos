"""Stubs of the shipped kinds: each in its kind's place in the tree, holding only what it holds,
and taking nothing else."""

from typing import Any

import pytest

from tests.support.stub_kinds import GENERIC, STUBS, kinds
from tests.support.walk import built, built_codes, built_ok, written
from treepos.catalogue import CATALOGUE
from treepos.core.codes import Code
from treepos.core.paths import NodePath
from treepos.framework.holds import holding_fields
from treepos.framework.kind import Kind
from treepos.kinds.team import TEAM

NAMES = [stub.name for stub in STUBS]


def test_every_shipped_kind_is_stubbed_or_generic() -> None:
    assert sorted(NAMES + [kind.name for kind in GENERIC]) == list(CATALOGUE.kinds)


@pytest.mark.parametrize("stub", STUBS, ids=NAMES)
def test_a_stub_is_in_its_kinds_place_in_the_tree(stub: Kind[Any]) -> None:
    kind = CATALOGUE.definition(stub.name).kind
    assert (stub.role, stub.node, stub.node_when) == (kind.role, kind.node, kind.node_when)


@pytest.mark.parametrize("stub", STUBS, ids=NAMES)
def test_a_stub_holds_only_what_its_kind_holds_in_the_same_fields(stub: Kind[Any]) -> None:
    held = holding_fields(CATALOGUE.definition(stub.name).spec)
    assert holding_fields(stub.spec).items() <= held.items()


def test_a_stub_takes_nothing_else() -> None:
    written_org = written("organization", "acme", github={"login": "acme"})
    assert built_codes(written_org, kinds()) == [("spec.github", Code.UNKNOWN_FIELD)]


def test_a_stub_config_is_a_node_where_its_kind_would_be() -> None:
    config = written("repository_config", "api", teams=[written("team", "devs")])
    repo, _ = built(written("repository", "api", config=config), kinds())
    assert repo is not None
    [team] = (c.built for c in repo.children[0].built.children)
    assert team.node == NodePath(("api",))


def test_the_kinds_a_test_gives_are_real_and_the_rest_stubs() -> None:
    catalogue = kinds(TEAM)
    assert catalogue.definition("team").kind is TEAM
    assert catalogue.definition("organization").kind in STUBS
    built_ok(
        written("organization", "acme", teams=[written("team", "devs", github={"name": "devs"})]),
        catalogue,
    )

"""When a repository's config is a node: when it declares repos or teams, or a ref brings it in
from a file of its own; otherwise it's content of the node whose file holds it."""

import json
from typing import Any

from tests.support.walk import built, written

from treepos.adapters.memory_source import MemorySource
from treepos.adapters.renderer_none.renderer import NoneRenderer
from treepos.catalogue import CATALOGUE
from treepos.core.files import Branch, FileAt
from treepos.core.paths import NodePath
from treepos.phases.compile.reading import Reading
from treepos.phases.compile.tree import compile_tree

ACME = NodePath(("acme",))


def org(*repositories: dict[str, Any]) -> dict[str, Any]:
    return written(
        "organization",
        "acme",
        github={"login": "acme", "owners": ["will"]},
        break_glass=["will"],
        repositories=list(repositories),
    )


def repo(handle: str, **config: Any) -> dict[str, Any]:
    return written(
        "repository",
        handle,
        github={"name": handle},
        config=written("repository_config", handle, **config),
    )


def test_a_config_declaring_teams_is_a_node_named_by_the_repos_handle() -> None:
    team = written("team", "devs", github={"name": "devs"})
    tree, findings = built(org(repo("platform", teams=[team])))
    assert findings == []
    assert tree is not None
    [repository] = tree.children
    config = repository.built.children[0].built
    assert (repository.built.node, config.node, config.children[0].built.node) == (
        ACME,
        ACME.child("platform"),
        ACME.child("platform"),
    )


def test_a_config_declaring_nothing_is_content_of_the_node_whose_file_holds_it() -> None:
    tree, _ = built(org(repo("docs", github={"topics": ["docs"]})))
    assert tree is not None
    assert tree.children[0].built.children[0].built.node == ACME


def test_a_config_a_ref_brings_in_from_its_own_file_is_a_node_whatever_it_declares() -> None:
    top = FileAt("org-tree", Branch("main"), ".treepos/org.yaml")
    config_ref = written("ref/file", "docs", file="docs.yaml")
    docs = written("repository", "docs", github={"name": "docs"}, config=config_ref)
    files = {
        top.path: json.dumps(org(docs)),
        ".treepos/docs.yaml": json.dumps(written("repository_config", "docs")),
    }
    reading = Reading(
        catalogue=CATALOGUE,
        source=MemorySource({top.repo: {top.revision: files}}),
        renderers={"renderer/none": NoneRenderer()},
    )
    tree = compile_tree(top, reading, file_node=NodePath()).value
    assert tree is not None
    config = tree.children[0].built.children[0].built
    assert (config.node, config.file_node) == (ACME.child("docs"), ACME.child("docs"))


def test_a_policy_around_a_config_that_is_a_node_has_the_configs_node_as_its_childs() -> None:
    ref = written("ref/file", "devs", file="devs.yaml")
    deny = {"handle": "here", "match": {"kind": "ref/*", "depth": 0}, "deny": True}
    config = written("repository_config", "platform", teams=[ref])
    wrapped = written("policy", "p", rules=[deny], child=config)
    platform = written("repository", "platform", github={"name": "platform"}, config=wrapped)
    _, findings = built(org(platform))
    assert findings == [
        "spec.repositories[0].spec.config.spec.child.spec.teams[0]:"
        " rule here of policy p, by acme, denies ref/file devs"
    ]

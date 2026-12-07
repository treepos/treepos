"""What a repository wants of GitHub: its repo, and where its settings are written."""

import json
from typing import Any

from tests.support.org import organization
from tests.support.walk import ACME, read_files, written

from treepos.core.files import Branch, FileAt
from treepos.framework.identity import Identity
from treepos.framework.tree import TreeContext, Wanted
from treepos.kinds.repository.desired import desired

TOP = FileAt("org-tree", Branch("main"), ".treepos/org.yaml")
REF = written("ref/file", "docs", file="docs.yaml")


def wanted(*, docs_yaml: dict[str, Any] | None = None, **spec: Any) -> Wanted[Any]:
    """What repo docs, declared in node acme, wants, with `docs_yaml` in the file beside."""
    repo = written("repository", "docs", github={"name": "docs"}, **spec)
    files = {TOP: json.dumps(organization(repositories=[repo]))}
    if docs_yaml is not None:
        files[TOP.beside("docs.yaml")] = json.dumps(docs_yaml)
    tree = read_files(files, TOP).value
    assert tree is not None
    ctx = TreeContext(tree=tree, identity=Identity("812044", ACME))
    [docs] = ctx.of_kind("repository")
    [only] = desired(docs, ctx)
    return only


def test_a_repo_with_no_config_written_is_whole() -> None:
    assert wanted().whole


def test_a_repos_settings_are_written_in_its_configs_node_not_the_one_it_is_declared_in() -> None:
    repo = wanted(config=REF, docs_yaml=written("repository_config", "docs"))
    assert (repo.node, repo.settings_node, repo.whole) == (ACME, ACME.child("docs"), True)


def test_a_repo_whose_written_config_wasnt_built_isnt_whole() -> None:
    assert not wanted(config=REF).whole  # docs.yaml doesn't exist

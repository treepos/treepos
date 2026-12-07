"""What a repository wants of GitHub: its repo, whose settings are its config's content."""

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


def wanted(config: dict[str, Any] | None, file: dict[str, Any] | None = None) -> Wanted[Any]:
    """What repo docs, in node acme, wants, with `config` written in it and `file` in docs.yaml."""
    held = {} if config is None else {"config": config}
    repo = written("repository", "docs", github={"name": "docs"}, **held)
    files = {TOP: json.dumps(organization(repositories=[repo]))}
    if file is not None:
        files[TOP.beside("docs.yaml")] = json.dumps(file)
    tree = read_files(files, TOP).value
    assert tree is not None
    [docs] = TreeContext(tree=tree).of_kind("repository")
    [only] = desired(docs, TreeContext(tree=tree, identity=Identity("812044", ACME)))
    return only


def config(**github: Any) -> dict[str, Any]:
    return written("repository_config", "docs", github=github)


def test_a_repo_with_no_config_written_has_each_settings_default() -> None:
    repo = wanted(None)
    assert (repo.whole, repo.content, repo.model.visibility, repo.model.topics) == (
        True,
        None,
        "private",
        (),
    )


def test_a_repos_settings_are_content_of_its_configs_node_and_the_repo_of_its_declarers() -> None:
    repo = wanted(REF, config(topics=["guides"]))
    assert (repo.node, repo.content, repo.whole) == (ACME, ACME.child("docs"), True)
    assert repo.model.topics == ("guides",)


def test_a_repo_whose_written_config_wasnt_built_isnt_whole() -> None:
    unreadable, invalid = wanted(REF), wanted(REF, config(colour="red"))
    invalid_in_place = wanted(config(colour="red"))
    assert [repo.whole for repo in (unreadable, invalid, invalid_in_place)] == [False] * 3

"""What a repository wants of GitHub: its repo, where its settings are written, and the node it
declares repos in."""

import json
from typing import Any

import pytest
from tests.support.repo import RUN
from tests.support.stub_kinds import kinds
from tests.support.walk import ACME, read_files, written

from treepos.core.files import Branch, FileAt
from treepos.core.paths import NodePath
from treepos.framework.tree import DesiredContext, Wanted
from treepos.github.team_access.model import TeamAccess
from treepos.github.team_access.object_type import TEAM_ACCESS_TYPE
from treepos.kinds.branch_rule import BRANCH_RULE
from treepos.kinds.repository import REPOSITORY
from treepos.kinds.repository.desired import desired
from treepos.kinds.repository_config import REPOSITORY_CONFIG
from treepos.kinds.team_access import TEAM_ACCESS

TOP = FileAt("org-tree", Branch("main"), ".treepos/org.yaml")
REF = written("ref/file", "docs", file="docs.yaml")
REPO = written("repository", "etl", github={"name": "etl"})  # a repo a config declares
KINDS = kinds(REPOSITORY, REPOSITORY_CONFIG, BRANCH_RULE, TEAM_ACCESS)


def wanted(*, docs_yaml: dict[str, Any] | None = None, **spec: Any) -> Wanted[Any]:
    """What repo docs, declared in node acme, wants, with `docs_yaml` in the file beside."""
    repo = written("repository", "docs", github={"name": "docs"}, **spec)
    files = {TOP: json.dumps(written("organization", "acme", repositories=[repo]))}
    if docs_yaml is not None:
        files[TOP.beside("docs.yaml")] = json.dumps(docs_yaml)
    tree = read_files(files, TOP, catalogue=KINDS).value
    assert tree is not None
    ctx = DesiredContext(tree=tree, run=RUN)
    [docs] = [r for r in ctx.of_kind("repository") if r.placed.handle == "docs"]
    [only] = desired(docs, ctx)
    return only


def test_its_former_names_are_addresses_once_and_never_its_name_now() -> None:
    assert wanted(previously=["Old", "old", "DOCS", "older"]).former == ("old", "older")


def test_a_repo_with_no_config_written_is_whole() -> None:
    assert wanted().whole


def test_a_repo_whose_config_is_in_a_file_of_its_own_opens_the_configs_node() -> None:
    repo = wanted(config=REF, docs_yaml=written("repository_config", "docs"))
    assert (repo.node, repo.declares, repo.whole) == (ACME, ACME.child("docs"), True)


@pytest.mark.parametrize(
    ("config", "declares"),
    [
        (None, None),
        (written("repository_config", "docs"), None),
        (written("repository_config", "docs", repositories=[REPO]), ACME.child("docs")),
        (written("repository_config", "docs", teams=[written("team", "devs")]), ACME.child("docs")),
        (
            written(
                "policy",
                "p",
                rules=[],
                child=written("repository_config", "docs", repositories=[REPO]),
            ),
            ACME.child("docs"),
        ),
    ],
    ids=["no config", "inline", "declaring repos", "declaring teams", "inside a policy"],
)
def test_a_repo_opens_its_configs_node_only_where_its_config_is_one(
    config: dict[str, Any] | None, declares: NodePath | None
) -> None:
    assert wanted(**({} if config is None else {"config": config})).declares == declares


def test_a_repo_whose_written_config_wasnt_built_isnt_whole() -> None:
    assert not wanted(config=REF).whole  # docs.yaml doesn't exist


def test_each_team_its_config_grants_access_is_wanted_by_slug_where_the_config_is() -> None:
    access = written("team_access", github={"team": "Platform Devs", "role": "maintain"})
    config = written("repository_config", "docs", github={"access": {"teams": [access]}})
    repo = written("repository", "docs", github={"name": "Docs"}, config=config)
    files = {TOP: json.dumps(written("organization", "acme", repositories=[repo]))}
    tree = read_files(files, TOP, catalogue=KINDS).value
    assert tree is not None
    ctx = DesiredContext(tree=tree, run=RUN)
    [docs] = ctx.of_kind("repository")
    [_, granted] = desired(docs, ctx)
    assert (granted.type, granted.model, granted.node) == (
        TEAM_ACCESS_TYPE,
        TeamAccess("Docs", "platform-devs", "maintain"),
        ACME,
    )

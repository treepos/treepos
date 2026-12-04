"""`runner` 0.1: `top` and the credential so far, and every setting not built yet refused."""

import pytest
from tests.support.walk import built, written

from treepos.catalogue import CATALOGUE


@pytest.mark.parametrize("field", ["provider", "renderers", "ref_depth", "checks", "unmanaged"])
def test_a_setting_not_built_yet_is_refused_never_ignored(field: str) -> None:
    _, findings = built(written("runner", "acme-runner", tree="812044", top={}, **{field: {}}))
    assert any("isn't a field of runner" in finding for finding in findings)


@pytest.mark.parametrize(
    ("tree", "says"),
    [({}, "spec.tree: is required"), ({"tree": "Acme_1"}, "'Acme_1' isn't a tree ID")],
    ids=["missing", "not a tree ID"],
)
def test_the_runner_declares_its_trees_id(tree: dict[str, str], says: str) -> None:
    _, findings = built(written("runner", "acme-runner", top={}, **tree))
    assert any(says in finding for finding in findings)


def test_the_runner_is_no_node_so_its_top_is_the_trees_root() -> None:
    assert not CATALOGUE.is_node("runner")


def secret(name: str) -> dict[str, object]:
    return written("runner_secret/environment_secret", secret=name)


def test_the_runner_holds_the_trees_credential_with_its_keys() -> None:
    credential = written(
        "credential/fine_grained_pat",
        keys=[{"from": secret("TREEPOS_TOKEN")}, {"from": secret("TREEPOS_BACKUP")}],
        account="acme-treepos",
    )
    top = written(
        "organization", "acme", github={"login": "acme", "owners": ["will"]}, break_glass=["will"]
    )
    runner, findings = built(
        written("runner", "acme-runner", tree="812044", top=top, credential=credential)
    )
    assert findings == []
    assert runner is not None
    [held] = [child for child in runner.children if str(child.at) == "credential"]
    keys = [str(child.at) for child in held.built.children]
    assert keys == ["keys[0].from", "keys[1].from"]


def test_a_key_read_from_what_isnt_a_runner_secret_is_refused() -> None:
    credential = written(
        "credential/fine_grained_pat", keys=[{"from": written("renderer/none")}], account="bot"
    )
    _, findings = built(
        written("runner", "acme-runner", tree="812044", top={}, credential=credential)
    )
    assert any("keys[0].from" in finding for finding in findings)

"""What every credential has: its keys, each read from a runner secret, held by the runner."""

from tests.support.org import organization
from tests.support.walk import built, built_ok, written


def secret(name: str) -> dict[str, object]:
    return written("runner_secret/environment_secret", secret=name)


def test_the_runner_holds_the_trees_credential_with_its_keys() -> None:
    credential = written(
        "credential/fine_grained_pat",
        keys=[{"from": secret("TREEPOS_TOKEN")}, {"from": secret("TREEPOS_BACKUP")}],
        account="acme-treepos",
    )
    top = organization()
    runner = built_ok(
        written("runner", "acme-runner", tree="812044", top=top, credential=credential)
    )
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

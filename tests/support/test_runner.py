"""The runner and credential a test writes: each builds with no findings."""

from tests.support.org import organization
from tests.support.runner import app, pat, runner, secret
from tests.support.walk import built_ok
from treepos.core.paths import FieldPath


def test_a_runner_reads_tree_812044_through_its_top_and_has_no_credential_unless_given() -> None:
    tree = built_ok(runner(organization()))
    assert tree.child(FieldPath(("credential",))) is None
    assert runner(organization(), tree="9")["spec"]["tree"] == "9"


def test_a_runner_signs_in_with_the_credential_it_is_given() -> None:
    tree = built_ok(runner(organization(), credential=pat("bot", "KEY")))
    assert tree.child(FieldPath(("credential",))) is not None


def test_a_pat_is_its_account_and_a_key_from_each_secret_in_order() -> None:
    assert pat("bot", "FIRST", "SECOND")["spec"] == {
        "account": "bot",
        "keys": [{"from": secret("FIRST")}, {"from": secret("SECOND")}],
    }
    built_ok(pat("bot", "FIRST"))


def test_an_app_installation_is_its_app_and_a_key_from_each_secret_with_the_spec_over_it() -> None:
    written = app(123, "APP_KEY", installation_id=9)
    assert (written["spec"]["app_id"], written["spec"]["installation_id"]) == (123, 9)
    assert written["spec"]["keys"] == [{"from": secret("APP_KEY")}]
    built_ok(written)


def test_a_secret_is_an_environment_secret_of_the_name() -> None:
    assert secret("KEY") == {"kind": "runner_secret/environment_secret", "spec": {"secret": "KEY"}}

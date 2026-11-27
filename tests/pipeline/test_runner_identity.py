"""The runner's own account, which a plan never removes from the org."""

from treepos.pipeline.runner_identity import spared


def test_the_runners_account_is_spared_as_an_org_member() -> None:
    assert spared(7) == frozenset({("org_member", "7")})


def test_live_state_read_as_no_account_spares_nothing() -> None:
    assert spared(None) == frozenset()

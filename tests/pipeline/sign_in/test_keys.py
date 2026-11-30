"""A credential's keys, each read from the runner secret it names, in order, or the run stops."""

import pytest
from tests.support.walk import built, written

from treepos.framework.built import Built
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.sign_in.keys import keys


def credential(*secrets: str) -> Built:
    tree, findings = built(
        written(
            "credential/fine_grained_pat",
            account="bot",
            keys=[{"from": written("runner_secret/environment_secret", secret=s)} for s in secrets],
        )
    )
    assert (findings, tree is not None) == ([], True)
    assert tree is not None
    return tree


def test_each_key_is_read_from_its_secret_in_order_and_where_never_names_its_text() -> None:
    read = list(keys(credential("FIRST", "SECOND"), {"FIRST": "k-1", "SECOND": "k-2"}))
    assert read == [
        (1, "k-1", "key 1's secret FIRST"),
        (2, "k-2", "key 2's secret SECOND"),
    ]


def test_a_secret_that_isnt_set_stops_the_run_never_skipping_the_key() -> None:
    read = keys(credential("FIRST", "SECOND"), {"FIRST": "k-1"})
    assert next(read)[0] == 1
    with pytest.raises(BootstrapError, match="key 2's secret SECOND isn't set"):
        next(read)

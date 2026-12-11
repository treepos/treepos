"""A credential's keys, each read from the environment secret it names, in order, or the run
stops."""

import pytest

from treepos.adapters.host.secrets import HostSecrets
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.sign_in.keys import keys
from treepos.ports.sign_in import Key


def host(environ: dict[str, str]) -> HostSecrets:
    return HostSecrets(environ=environ)


def test_each_key_is_read_from_its_secret_in_order_and_where_never_names_its_text() -> None:
    read = list(keys(["FIRST", "SECOND"], host({"FIRST": "k-1", "SECOND": "k-2"})))
    assert read == [
        Key(1, "k-1", "key 1's secret FIRST"),
        Key(2, "k-2", "key 2's secret SECOND"),
    ]


def test_a_secret_that_isnt_set_stops_the_run_never_skipping_the_key() -> None:
    read = keys(["FIRST", "SECOND"], host({"FIRST": "k-1"}))
    assert next(read).number == 1
    with pytest.raises(BootstrapError, match="key 2's secret SECOND isn't set"):
        next(read)


def test_secrets_that_cant_be_read_stop_the_run() -> None:
    with pytest.raises(BootstrapError, match="TREEPOS_SECRETS isn't JSON"):
        next(keys(["FIRST"], host({"TREEPOS_SECRETS": "{not json", "FIRST": "k-1"})))

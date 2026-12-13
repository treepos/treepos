"""A credential's keys, each read from the environment variable its place names, in order, or the
run stops."""

import pytest

from treepos.adapters.host.secrets import HostSecrets
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.sign_in.keys import keys
from treepos.ports.sign_in import Key


def host(environ: dict[str, str]) -> HostSecrets:
    return HostSecrets(environ=environ)


def test_each_key_is_read_from_its_variable_in_order_and_where_never_names_its_text() -> None:
    read = list(keys(["FIRST", "SECOND"], host({"FIRST": "k-1", "SECOND": "k-2"})))
    assert read == [
        Key(1, "k-1", "key 1's variable FIRST"),
        Key(2, "k-2", "key 2's variable SECOND"),
    ]


@pytest.mark.parametrize("environ", [{}, {"SECOND": ""}], ids=["unset", "empty"])
def test_a_variable_unset_or_empty_stops_the_run_never_skipping_the_key(
    environ: dict[str, str],
) -> None:
    read = keys(["FIRST", "SECOND"], host({"FIRST": "k-1", **environ}))
    assert next(read).number == 1
    with pytest.raises(BootstrapError, match="key 2's variable SECOND isn't set, or is empty"):
        next(read)

"""`account`: a handle bound to one GitHub account, by its ID."""

from typing import Any

import pytest
from pydantic import ValidationError
from tests.support.stub_kinds import kinds
from tests.support.walk import built_ok, written

from treepos.framework.sets import READ_ONCE
from treepos.kinds.account import ACCOUNT
from treepos.kinds.account.spec import AccountSpec

KINDS = kinds(ACCOUNT)


def spec(**fields: Any) -> AccountSpec:
    return AccountSpec.model_validate({"id": 1000002} | fields)


def test_an_account_is_its_id_with_a_name_to_display_and_earlier_handles() -> None:
    account = spec(display_name="Alice Wong", aliases=["ally"])
    assert (account.id, account.display_name, account.aliases) == (
        1000002,
        "Alice Wong",
        ("ally",),
    )


def test_an_alias_written_again_is_read_once_as_config() -> None:
    written = {"id": 1000002, "aliases": ["ally", "al", "ally"]}
    assert AccountSpec.model_validate(written, context=READ_ONCE).aliases == ("ally", "al")


def test_what_it_leaves_out_defaults_to_nothing() -> None:
    assert (spec().display_name, spec().aliases) == (None, ())


@pytest.mark.parametrize(
    "fields",
    [
        {"host": "github.com"},
        {"id": 0},
        {"id": "1000002"},
        {"aliases": ["Ally"]},
        {"login": "alice"},
    ],
    ids=[
        "a host",
        "id 0",
        "id as text",
        "an alias",
        "a username",
    ],
)
def test_an_account_written_wrongly_is_refused(fields: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        spec(**fields)


def test_an_account_is_an_object_with_a_handle() -> None:
    account = built_ok(written("account", "alice", id=1000002), KINDS)
    assert account.placed.handle == "alice"

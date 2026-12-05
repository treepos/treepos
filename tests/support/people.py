"""The people registry a test names handles from: `will` (account 1), `alice` (2, also `ally`)
and `bob` (3), and `hank` (9) retired, all on github.com."""

from collections.abc import Sequence
from typing import Any

from tests.support.walk import written

WILL = 1  # `will`'s account ID, the owner every test org has


def account(handle: str, id: int, **spec: Any) -> dict[str, Any]:
    """A written `account` on github.com, with `spec` over its host and the rest."""
    return written("account", handle, **({"host": "github.com", "id": id} | spec))


def people(
    accounts: Sequence[dict[str, Any]] | None = None,
    retired: Sequence[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """A written `people` registry that builds: `accounts` and `retired` where given, else those
    the module names."""
    live = (
        accounts
        if accounts is not None
        else [
            account("will", WILL),
            account("alice", 2, aliases=["ally"]),
            account("bob", 3),
        ]
    )
    gone = retired if retired is not None else [account("hank", 9)]
    return written("people", "acme-people", accounts=list(live), retired=list(gone))

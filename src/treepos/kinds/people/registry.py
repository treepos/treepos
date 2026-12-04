"""The registry as config reads it, on one host: the account each name is, or that it's retired.

A handle or an alias names a live account's ID; a retired account's handle and aliases name no
account, and are known as retired, so config can tell a leaver from a handle nobody has.
"""

from dataclasses import dataclass

from treepos.framework.built import Built
from treepos.kinds.account.spec_0_1 import AccountSpec0_1


@dataclass(frozen=True)
class Registry:
    _accounts: dict[str, int]  # each live name on the host, to its account's ID
    _retired: frozenset[str]  # each retired name on the host

    def account(self, handle: str) -> int | None:
        """The ID of the live account `handle` names, if any."""
        return self._accounts.get(handle)

    def retired(self, handle: str) -> bool:
        return handle in self._retired


def registry(people: Built, host: str) -> Registry:
    """`people`'s accounts on `host`. Its own rules keep each name to one account."""
    accounts: dict[str, int] = {}
    retired: set[str] = set()
    for child in people.children:
        spec: AccountSpec0_1 = child.built.placed.spec
        if spec.host != host:
            continue
        names = (str(child.built.placed.handle), *spec.aliases)
        if child.at.parts[0] == "retired":
            retired.update(names)
        else:
            accounts.update(dict.fromkeys(names, spec.id))
    return Registry(accounts, frozenset(retired))

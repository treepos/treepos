"""`account` 0.1: who a handle is on one host, by the account's ID there, never its username.

The username is display-only, so a renamed account changes nothing and someone who takes an old
username gains nothing.
"""

from treepos.framework.account_id import AccountId
from treepos.framework.handle import Handle
from treepos.framework.host import HostName
from treepos.framework.sets import Set
from treepos.framework.spec import Spec


class AccountSpec0_1(Spec):
    host: HostName
    id: AccountId
    display_name: str | None = None  # display only
    aliases: Set[Handle] = ()  # earlier handles, kept after a rename, which name this account too

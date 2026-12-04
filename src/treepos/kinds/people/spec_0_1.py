"""`people` 0.1: every current account, and the accounts of people who left.

A retired account resolves to no one, and its handle and aliases can't be given to anyone new.
"""

from typing import Annotated

from treepos.framework.holds import Held, Holds
from treepos.framework.many import Many
from treepos.framework.spec import Spec


class PeopleSpec0_1(Spec):
    accounts: Annotated[Many[Held], Holds("account")]
    retired: Annotated[Many[Held], Holds("account")] = ()

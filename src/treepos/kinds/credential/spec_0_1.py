"""What every credential has, in the contract's 0.1: the keys it signs in with.

Keys are interchangeable, for one identity, and tried in order. A key's expiry, if anyone wants it
in the file, is a comment. `decryption` arrives with the managed secrets it derives keys for;
until then it's refused as an unknown field, never ignored.
"""

from typing import Annotated

from pydantic import Field

from treepos.framework.holds import Held, Holds
from treepos.framework.many import Many
from treepos.framework.spec import Spec


class Key0_1(Spec):
    from_: Annotated[Held, Holds("runner_secret")] = Field(alias="from")  # where it's read from


class CredentialSpec0_1(Spec):
    keys: Many[Key0_1] = ()

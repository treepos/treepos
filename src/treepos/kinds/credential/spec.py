"""What every credential has: the keys it signs in with.

Keys are interchangeable, for one identity, and tried in order. A key's expiry, if anyone wants it
in the file, is a comment. `decryption` arrives with the managed secrets it derives keys for;
until then it's refused as an unknown field, never ignored.
"""

from typing import Annotated

from pydantic import Field

from treepos.framework.holds import Held, Holds
from treepos.framework.many import Many
from treepos.framework.spec import Spec
from treepos.ports.sign_in import Credential


class Key(Spec):
    from_: Annotated[Held, Holds("runner_secret")] = Field(alias="from")  # where it's read from


class CredentialSpec(Spec):
    keys: Many[Key] = ()

    def signs_in_as(self) -> Credential:
        """What a run signs in as. Each implementation says which."""
        raise NotImplementedError

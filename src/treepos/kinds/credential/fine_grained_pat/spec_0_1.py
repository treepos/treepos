"""`credential/fine_grained_pat` 0.1: the machine account the tokens belong to, and the tokens.

Its account is a machine account, never a person's own, which config doesn't manage; each key is
one of its tokens.
"""

from typing import Self

from pydantic import model_validator

from treepos.framework.login import Login
from treepos.kinds.credential.spec_0_1 import CredentialSpec0_1


class FineGrainedPatSpec0_1(CredentialSpec0_1):
    account: Login

    @model_validator(mode="after")
    def _keys_set(self) -> Self:
        if not self.keys:
            raise ValueError("a fine-grained PAT signs in with keys: list at least one")
        return self

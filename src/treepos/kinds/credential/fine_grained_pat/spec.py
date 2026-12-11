"""`credential/fine_grained_pat`: the machine account the tokens belong to, and the tokens.

Its account is a machine account, never a person's own, which config doesn't manage; each key is
one of its tokens.
"""

from typing import Self

from pydantic import model_validator

from treepos.github.values.login import Login
from treepos.kinds.credential.spec import CredentialSpec
from treepos.ports.sign_in import FineGrainedPat


class FineGrainedPatSpec(CredentialSpec):
    account: Login

    @model_validator(mode="after")
    def _keys_set(self) -> Self:
        if not self.keys:
            raise ValueError("a fine-grained PAT signs in with keys: list at least one")
        return self

    def signs_in_as(self) -> FineGrainedPat:
        return FineGrainedPat(self.account)

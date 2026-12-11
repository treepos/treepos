"""`credential/app_installation`: the App, its installation, and its private keys.

The installation, when it's left out, is looked up for the nearest org each run; each key is one
of the App's private keys.
"""

from typing import Annotated, Self

from pydantic import Field, model_validator

from treepos.kinds.credential.spec import CredentialSpec
from treepos.ports.sign_in import AppInstallation


class AppInstallationSpec(CredentialSpec):
    app_id: Annotated[int, Field(ge=1)]
    installation_id: Annotated[int, Field(ge=1)] | None = None

    @model_validator(mode="after")
    def _keys_set(self) -> Self:
        if not self.keys:
            raise ValueError("an App signs in with its private keys: list at least one")
        return self

    def signs_in_as(self) -> AppInstallation:
        return AppInstallation(self.app_id, self.installation_id)

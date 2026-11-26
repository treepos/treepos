"""The envelope every object is written in: kind, version, handle, description and spec."""

from typing import Any

from pydantic import BaseModel, create_model, field_validator

from treepos.framework.handle import Handle
from treepos.framework.spec import STRICT, Spec


class Envelope(BaseModel):
    """The fields every object is written with. `spec` is typed per kind and version."""

    model_config = STRICT

    kind: str
    version: str
    handle: Handle | None = None
    description: str | None = None
    spec: Spec

    @field_validator("handle", "description", mode="before")
    @classmethod
    def _not_null(cls, value: object) -> object:
        """An optional field is left out, never written as null, as `spec` never is."""
        if value is None:
            raise ValueError("leave it out rather than writing null")
        return value


def envelope_for(name: str, spec: type[Spec], *, needs_handle: bool) -> type[Envelope]:
    """The envelope of one kind's line: its spec, and whether its handle is required."""
    handle: Any = (Handle, ...) if needs_handle else (Handle | None, None)
    return create_model(name, __base__=Envelope, handle=handle, spec=(spec, ...))

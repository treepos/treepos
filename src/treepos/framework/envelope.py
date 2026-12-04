"""The envelope every object is written in: kind, version, handle, description and spec."""

from typing import Any

from pydantic import BaseModel, Field, create_model, field_validator
from pydantic.config import JsonDict
from pydantic.json_schema import SkipJsonSchema

from treepos.framework.handle import Handle
from treepos.framework.spec import STRICT, Spec


def _left_out(schema: JsonDict) -> None:
    """An optional envelope field's schema: a value when it's written, and no default to write."""
    schema.pop("default", None)


def _optional() -> Any:
    return Field(default=None, json_schema_extra=_left_out)


class Envelope(BaseModel):
    """The fields every object is written with. `spec` is typed per kind and version."""

    model_config = STRICT

    kind: str
    version: str
    handle: Handle | SkipJsonSchema[None] = _optional()
    description: str | SkipJsonSchema[None] = _optional()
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
    handle: Any = (Handle, ...) if needs_handle else (Handle | SkipJsonSchema[None], _optional())
    return create_model(name, __base__=Envelope, handle=handle, spec=(spec, ...))

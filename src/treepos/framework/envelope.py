"""The envelope every object is written in: kind, handle, description and spec."""

from typing import Any

from pydantic import BaseModel, Field, create_model
from pydantic.config import JsonDict

from treepos.framework.handle import Handle
from treepos.framework.spec import STRICT, Spec


def _left_out(schema: JsonDict) -> None:
    """An optional envelope field's schema: a value when it's written, and no default to write."""
    schema.pop("default", None)


def _optional() -> Any:
    return Field(default=None, json_schema_extra=_left_out)


class Envelope(BaseModel):
    """The fields every object is written with. `spec` is typed per kind."""

    model_config = STRICT

    kind: str
    handle: Handle | None = _optional()  # null, as YAML writes nothing, is left out
    description: str | None = _optional()
    spec: Spec


def envelope_for(name: str, spec: type[Spec], *, needs_handle: bool) -> type[Envelope]:
    """The envelope of one kind: its spec, and whether its handle is required."""
    handle: Any = (Handle, ...) if needs_handle else (Handle | None, _optional())
    return create_model(name, __base__=Envelope, handle=handle, spec=(spec, ...))

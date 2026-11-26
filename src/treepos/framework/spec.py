"""What every spec and model is: frozen, strict, and closed to fields it doesn't define."""

from pydantic import BaseModel, ConfigDict

STRICT = ConfigDict(frozen=True, strict=True, extra="forbid")


class Spec(BaseModel):
    """A version's spec, or a kind's model."""

    model_config = STRICT

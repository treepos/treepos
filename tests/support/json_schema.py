"""Whether a JSON Schema takes a value, for checking that what pydantic writes for a type or model
agrees with its validator."""

from collections.abc import Mapping
from typing import Any

from jsonschema import Draft202012Validator
from pydantic import TypeAdapter


def takes(schema: Mapping[str, Any], value: Any) -> bool:
    # jsonschema's stubs leave its deprecated two-argument overload untyped
    return Draft202012Validator(schema).is_valid(value)  # pyright: ignore[reportUnknownMemberType]


def schema_takes(adapter: TypeAdapter[Any], value: Any) -> bool:
    return takes(adapter.json_schema(), value)

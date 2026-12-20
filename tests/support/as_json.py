"""A value written as JSON, to compare two values of one shape where Python's `==` would blur
types: `True == 1`, `1 == 1.0` and `0.0 == -0.0`, which JSON writes apart. A dataclass or a model is
written as its class's name and its fields, so two classes with the same fields stay apart; a set
as a list of its elements in the order of their JSON, so equal sets write the same whatever order
they were made in; and a mapping's keys as text, as JSON writes them."""

import json
from collections.abc import Set
from dataclasses import fields, is_dataclass
from typing import cast

from pydantic import BaseModel


def as_json(value: object) -> str:
    return json.dumps(value, sort_keys=True, default=_plain)


def _plain(value: object) -> object:
    if is_dataclass(value) and not isinstance(value, type):
        return {type(value).__name__: {f.name: getattr(value, f.name) for f in fields(value)}}
    if isinstance(value, BaseModel):
        return {type(value).__name__: dict(value)}
    if isinstance(value, set | frozenset):
        return sorted(cast(Set[object], value), key=as_json)
    raise TypeError(f"{type(value).__name__} has no JSON form here")

"""What a plan holds for the org: a change to its settings, as data, which expects the values its
plan read, re-checked by apply before writing."""

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class UpdateOrg:
    changes: Mapping[str, object]
    expect: Mapping[str, object]


type OrgOperation = UpdateOrg

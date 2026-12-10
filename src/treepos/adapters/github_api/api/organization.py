"""The org itself, as GitHub's REST API reads and changes it."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class OrgData:
    plan: str | None  # as GitHub names it; none where the signed-in account can't see it
    settings: dict[str, object]  # by GitHub's name, as GitHub answered


class OrgApi(Protocol):
    def org(self, org: str) -> OrgData: ...

    def update_org(self, org: str, changes: Mapping[str, object]) -> None: ...

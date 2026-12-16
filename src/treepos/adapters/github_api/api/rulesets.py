"""A repo's branch rulesets, as GitHub's REST API lists, reads and changes them."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from treepos.core.json import JSON


@dataclass(frozen=True)
class RulesetData:
    """A branch ruleset as GitHub's REST API gives it."""

    id: int
    name: str
    enforcement: str | None
    include: tuple[str, ...]  # its `conditions.ref_name.include`
    exclude: tuple[str, ...]  # and `exclude`
    rules: Mapping[str, Mapping[str, JSON]]  # by type, its parameters
    bypass: tuple[JSON, ...] | None  # none where GitHub doesn't say, as to a token not an admin


class RulesetsApi(Protocol):
    def rulesets(self, org: str, repo: str) -> list[RulesetData]:
        """The repo's own branch rulesets, each read in full, every page."""
        ...

    def create_ruleset(self, org: str, repo: str, body: Mapping[str, JSON]) -> None: ...

    def update_ruleset(
        self, org: str, repo: str, ruleset_id: int, body: Mapping[str, JSON]
    ) -> None: ...

    def delete_ruleset(self, org: str, repo: str, ruleset_id: int) -> None: ...

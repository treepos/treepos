"""What a plan holds for a ruleset, one operation each, as data: one is made, replaced whole by
the one declared, or deleted. A change or a deletion names the ruleset by the ID its plan saw."""

from dataclasses import dataclass

from treepos.github.ruleset.model import Rules


@dataclass(frozen=True)
class CreateRuleset:
    repo: str
    name: str
    include: tuple[str, ...]
    rules: Rules


@dataclass(frozen=True)
class UpdateRuleset:
    repo: str
    name: str
    id: int
    include: tuple[str, ...]
    rules: Rules


@dataclass(frozen=True)
class DeleteRuleset:
    repo: str
    name: str
    id: int


type RulesetOperation = CreateRuleset | UpdateRuleset | DeleteRuleset

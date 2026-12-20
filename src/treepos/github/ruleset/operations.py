"""What a plan holds for a ruleset, one operation each, as data: one is made, replaced whole by
the one declared, or deleted. A make or a change carries the ruleset as it's to be, all of it; a
change or a deletion names the ruleset by the ID its plan saw, and expects it as its plan read it,
less that ID."""

from dataclasses import dataclass

from treepos.github.ruleset.model import Ruleset


@dataclass(frozen=True)
class CreateRuleset:
    ruleset: Ruleset

    @property
    def repo(self) -> str:
        return self.ruleset.repo

    @property
    def name(self) -> str:
        return self.ruleset.name


@dataclass(frozen=True)
class UpdateRuleset:
    ruleset: Ruleset
    id: int
    expect: Ruleset

    @property
    def repo(self) -> str:
        return self.ruleset.repo

    @property
    def name(self) -> str:
        return self.ruleset.name


@dataclass(frozen=True)
class DeleteRuleset:
    expect: Ruleset
    id: int

    @property
    def repo(self) -> str:
        return self.expect.repo

    @property
    def name(self) -> str:
        return self.expect.name


type RulesetOperation = CreateRuleset | UpdateRuleset | DeleteRuleset

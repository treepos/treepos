"""Rulesets in the in-memory GitHub, with GitHub's rules for them.

The rules are the rulesets contract's (tests/contracts/rulesets.py): each managed repo's branch
rulesets are listed as written, each with the ID it was made with, but on a repo the org's plan
offers none (`repository/offers.py`), where GitHub neither lists nor makes them; one is made only
on a repo that's there, and no two in a repo share a name (unverified); a change replaces its
name, refs and rules whole, clearing its bypass actors and enforcing it; changing or deleting one
that isn't there is refused. A ruleset is kept by its repo's ID, so it stays with a renamed repo.
"""

from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import assert_never

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.repository.address import at
from treepos.github.repository.model import Repo
from treepos.github.repository.offers import offered
from treepos.github.ruleset.address import address
from treepos.github.ruleset.model import Ruleset
from treepos.github.ruleset.operations import (
    CreateRuleset,
    DeleteRuleset,
    RulesetOperation,
    UpdateRuleset,
)
from treepos.ports.github import ReadError, WriteRefused


class RulesetsReader:
    def __init__(self, github: MemoryGitHub, managed: Callable[[Repo], bool]) -> None:
        self._github, self._managed = github, managed

    def read(self, org: str) -> Mapping[str, Ruleset]:
        repos, held = self._github.repos(org), self._github.rulesets(org)
        found = [
            replace(ruleset, repo=repo.name)
            for repo_id, repo in repos.items()
            if self._managed(repo) and offered(self._github.plans.get(org), repo.visibility)
            for ruleset in held.get(repo_id, {}).values()
        ]
        return {address(ruleset): ruleset for ruleset in found}


class RulesetsWriter:
    def __init__(self, github: MemoryGitHub) -> None:
        self._github = github

    def run(self, org: str, operation: RulesetOperation) -> None:
        try:
            repos, held = self._github.repos(org), self._github.rulesets(org)
        except ReadError as error:
            raise WriteRefused(str(error)) from error
        repo = next((r for r in repos.values() if at(r.name) == at(operation.repo)), None)
        if repo is None or repo.id is None:
            raise WriteRefused(f"there's no repo {operation.repo}")
        if not offered(self._github.plans.get(org), repo.visibility):
            raise WriteRefused(f"{repo.name} can't have rulesets on the org's plan")
        rulesets = held.setdefault(repo.id, {})
        match operation:
            case CreateRuleset(name=name, include=include, rules=rules):
                if any(r.name == name for r in rulesets.values()):
                    raise WriteRefused(f"{repo.name} has a ruleset named {name} already")
                made = self._github.new_ruleset_id()
                rulesets[made] = Ruleset(repo.name, name, include, rules, id=made)
            case UpdateRuleset(id=ruleset_id, name=name, include=include, rules=rules):
                if ruleset_id not in rulesets:
                    raise WriteRefused(f"{repo.name} has no ruleset {ruleset_id}")
                rulesets[ruleset_id] = Ruleset(repo.name, name, include, rules, id=ruleset_id)
            case DeleteRuleset(id=ruleset_id):
                if rulesets.pop(ruleset_id, None) is None:
                    raise WriteRefused(f"{repo.name} has no ruleset {ruleset_id}")
            case _:
                assert_never(operation)

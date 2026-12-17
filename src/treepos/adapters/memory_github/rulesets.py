"""Rulesets in the in-memory GitHub, with GitHub's rules for them.

The rules are the rulesets contract's (tests/contracts/rulesets.py): each managed repo's branch
rulesets, and no others, are listed as written, each with the ID it was made with, but on a repo the
org's plan offers none (`repository/offers.py`), where GitHub neither lists nor makes them; one is
made only on a repo that's there, covering no ref it leaves out, and no two in a repo share a name;
a make or a change sets all of it, whole, as given, but an org admin's bypass actor is kept with no
ID; changing or deleting one that isn't there is refused. A ruleset is kept by its repo's ID, so it
stays with a renamed repo.
"""

from collections.abc import Callable, Mapping
from dataclasses import replace
from typing import assert_never

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.core.json import JSON
from treepos.github.repository.address import at
from treepos.github.repository.model import Repo
from treepos.github.repository.offers import offered
from treepos.github.ruleset.address import address
from treepos.github.ruleset.model import BRANCH, Ruleset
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
            if ruleset.target == BRANCH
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
        if isinstance(operation, CreateRuleset | UpdateRuleset):
            both = set(operation.ruleset.include) & set(operation.ruleset.exclude)
            if both:
                raise WriteRefused(f"{repo.name}'s ruleset covers and leaves out {sorted(both)}")
        match operation:
            case CreateRuleset(ruleset=ruleset):
                if any(r.name == ruleset.name for r in rulesets.values()):
                    raise WriteRefused(f"{repo.name} has a ruleset named {ruleset.name} already")
                made = self._github.new_ruleset_id()
                rulesets[made] = _kept(replace(ruleset, repo=repo.name, id=made))
            case UpdateRuleset(ruleset=ruleset, id=ruleset_id):
                if ruleset_id not in rulesets:
                    raise WriteRefused(f"{repo.name} has no ruleset {ruleset_id}")
                rulesets[ruleset_id] = _kept(replace(ruleset, repo=repo.name, id=ruleset_id))
            case DeleteRuleset(id=ruleset_id):
                if rulesets.pop(ruleset_id, None) is None:
                    raise WriteRefused(f"{repo.name} has no ruleset {ruleset_id}")
            case _:
                assert_never(operation)


def _kept(ruleset: Ruleset) -> Ruleset:
    """`ruleset` as GitHub keeps it: an org admin's bypass actor with no ID, whatever was sent."""
    return replace(ruleset, bypass=tuple(_actor(a) for a in ruleset.bypass))


def _actor(actor: JSON) -> JSON:
    if isinstance(actor, dict) and actor.get("actor_type") == "OrganizationAdmin":
        return {**actor, "actor_id": None}
    return actor

"""The in-memory GitHub's rulesets, against the rulesets contract."""

from collections.abc import Iterable
from dataclasses import replace

import pytest
from tests.contracts.repos import VALUES, tree_manages
from tests.contracts.rulesets import ORG, REPO, RulesetsContract, created

from treepos.adapters.memory_github.rulesets import RulesetsReader, RulesetsWriter
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.github.repository.model import Repo
from treepos.github.ruleset.model import Ruleset
from treepos.github.ruleset.operations import RulesetOperation
from treepos.ports.github import Reader, Writer, WriteRefused


class TestMemoryRulesets(RulesetsContract):
    def make(self, rulesets: Iterable[Ruleset]) -> tuple[Reader[Ruleset], Writer[RulesetOperation]]:
        github = MemoryGitHub(orgs=[ORG])
        github.seed_repos(ORG, [Repo(REPO, "public", properties=VALUES)])
        writer = RulesetsWriter(github)
        for ruleset in rulesets:
            writer.run(ORG, created(ruleset))
            [held] = github.rulesets(ORG).values()
            made = max(held)
            held[made] = replace(ruleset, id=made)
        return RulesetsReader(github, tree_manages), writer


def test_on_github_free_a_repo_that_isnt_public_has_none_listed_or_made() -> None:
    github = MemoryGitHub(orgs=[ORG])
    github.seed_repos(ORG, [Repo(REPO, "private", properties=VALUES)])
    [repo_id] = github.repos(ORG)
    github.rulesets(ORG)[repo_id] = {7: Ruleset(REPO, "by hand", id=7)}  # as a live state seeds
    assert RulesetsReader(github, tree_manages).read(ORG) == {}
    with pytest.raises(WriteRefused):
        RulesetsWriter(github).run(ORG, created(Ruleset(REPO, "main")))

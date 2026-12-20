"""The fake of GitHub's repository rulesets endpoints, over the in-memory GitHub's rulesets writer.

It owns how GitHub's REST API shows and takes a ruleset: a body read as GitHub reads it, all of it
kept as sent, and only branch rulesets listed, as the client asks for. A body that isn't a ruleset
is a 422, and a repo or a ruleset that isn't there a 404.
"""

from collections.abc import Mapping
from dataclasses import replace
from typing import cast

from tests.support.api_errors import not_found, unprocessable
from tests.support.fake_github_api.shared import SharedFake
from treepos.adapters.github_api.api.rulesets import RulesetData
from treepos.adapters.memory_github.rulesets import RulesetsWriter
from treepos.core.json import JSON
from treepos.github.repository.address import at
from treepos.github.ruleset.model import BRANCH, Ruleset
from treepos.github.ruleset.operations import CreateRuleset, RulesetOperation, UpdateRuleset

TARGETS = ("branch", "tag", "push")
ENFORCEMENTS = ("active", "evaluate", "disabled")


class FakeRulesetsApi:
    def __init__(self, shared: SharedFake) -> None:
        self.shared = shared

    def rulesets(self, org: str, repo: str) -> list[RulesetData]:
        self.shared.call("rulesets", org, repo)
        return [
            RulesetData(
                r.id or 0, r.name, r.target, r.enforcement, r.include, r.exclude, r.rules, r.bypass
            )
            for r in self._held(org, repo).values()
            if r.target == BRANCH
        ]

    def create_ruleset(self, org: str, repo: str, body: Mapping[str, JSON]) -> None:
        self.shared.call_writing("create_ruleset", org, repo, body)
        self._held(org, repo)
        self._write(org, CreateRuleset(_read(repo, body)))

    def update_ruleset(
        self, org: str, repo: str, ruleset_id: int, body: Mapping[str, JSON]
    ) -> None:
        self.shared.call_writing("update_ruleset", org, repo, ruleset_id, body)
        held = self._held(org, repo)
        if ruleset_id not in held:
            raise not_found()
        self._write(
            org, UpdateRuleset(_read(repo, body), ruleset_id, replace(held[ruleset_id], id=None))
        )

    def delete_ruleset(self, org: str, repo: str, ruleset_id: int) -> None:
        self.shared.call_writing("delete_ruleset", org, repo, ruleset_id)
        held = self._held(org, repo)
        if held.pop(ruleset_id, None) is None:
            raise not_found()

    def _write(self, org: str, operation: RulesetOperation) -> None:
        writer = RulesetsWriter(self.shared.github)
        self.shared.write(lambda: writer.run(org, operation))

    def _held(self, org: str, repo: str) -> dict[int, Ruleset]:
        """The rulesets of repo `repo`, by ID, or a 404 where the org or repo isn't there."""
        self.shared.known(org)
        for repo_id, each in self.shared.github.repos(org).items():
            if at(each.name) == at(repo):
                return self.shared.github.rulesets(org).setdefault(repo_id, {})
        raise not_found()


def _read(repo: str, body: Mapping[str, JSON]) -> Ruleset:
    """The ruleset a body sets on repo `repo`, as GitHub reads it; a 422 where it's none."""
    name, target, enforcement = body.get("name"), body.get("target"), body.get("enforcement")
    conditions, bypass, rules = (
        body.get("conditions"),
        body.get("bypass_actors", []),
        body.get("rules"),
    )
    if not isinstance(name, str) or target not in TARGETS or enforcement not in ENFORCEMENTS:
        raise unprocessable("Invalid ruleset")
    ref_name = conditions.get("ref_name") if isinstance(conditions, dict) else None
    include = ref_name.get("include") if isinstance(ref_name, dict) else None
    exclude = ref_name.get("exclude", []) if isinstance(ref_name, dict) else None
    if not (isinstance(include, list) and isinstance(exclude, list)):
        raise unprocessable("Invalid ruleset")
    if not isinstance(bypass, list) or not isinstance(rules, list):
        raise unprocessable("Invalid ruleset")
    by_type: dict[str, Mapping[str, JSON]] = {}
    for rule in rules:
        if not isinstance(rule, dict) or not isinstance(kind := rule.get("type"), str):
            raise unprocessable("Invalid rule")
        parameters = rule.get("parameters", {})
        by_type[kind] = cast(dict[str, JSON], parameters) if isinstance(parameters, dict) else {}
    return Ruleset(
        repo,
        name,
        tuple(str(i) for i in include),
        by_type,
        tuple(bypass),
        str(enforcement),
        exclude=tuple(str(e) for e in exclude),
        target=str(target),
    )

"""The fake of GitHub's repository rulesets endpoints, over the in-memory GitHub's rulesets writer.

It owns how GitHub's REST API shows and takes a ruleset: a body's name, refs and rules list read as
GitHub reads them, and its refs left out, bypass actors and enforcement kept as sent, so an adapter
sending the wrong ones is read back with them. A repo or a ruleset that isn't there is a 404.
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
from treepos.github.ruleset.model import Ruleset
from treepos.github.ruleset.operations import CreateRuleset, UpdateRuleset


class FakeRulesetsApi:
    def __init__(self, shared: SharedFake) -> None:
        self.shared = shared

    def rulesets(self, org: str, repo: str) -> list[RulesetData]:
        self.shared.call("rulesets", org, repo)
        return [
            RulesetData(r.id or 0, r.name, r.enforcement, r.include, r.exclude, r.rules, r.bypass)
            for r in self._held(org, repo).values()
        ]

    def create_ruleset(self, org: str, repo: str, body: Mapping[str, JSON]) -> None:
        self.shared.call_writing("create_ruleset", org, repo, body)
        self._held(org, repo)
        name, include, rules = _read(body)
        writer = RulesetsWriter(self.shared.github)
        self.shared.write(lambda: writer.run(org, CreateRuleset(repo, name, include, rules)))
        self._kept_as_sent(org, repo, name, body)

    def update_ruleset(
        self, org: str, repo: str, ruleset_id: int, body: Mapping[str, JSON]
    ) -> None:
        self.shared.call_writing("update_ruleset", org, repo, ruleset_id, body)
        if ruleset_id not in self._held(org, repo):
            raise not_found()
        name, include, rules = _read(body)
        operation = UpdateRuleset(repo, name, ruleset_id, include, rules)
        writer = RulesetsWriter(self.shared.github)
        self.shared.write(lambda: writer.run(org, operation))
        self._kept_as_sent(org, repo, name, body)

    def delete_ruleset(self, org: str, repo: str, ruleset_id: int) -> None:
        self.shared.call_writing("delete_ruleset", org, repo, ruleset_id)
        held = self._held(org, repo)
        if held.pop(ruleset_id, None) is None:
            raise not_found()

    def _held(self, org: str, repo: str) -> dict[int, Ruleset]:
        """The rulesets of repo `repo`, by ID, or a 404 where the org or repo isn't there."""
        self.shared.known(org)
        for repo_id, each in self.shared.github.repos(org).items():
            if at(each.name) == at(repo):
                return self.shared.github.rulesets(org).setdefault(repo_id, {})
        raise not_found()

    def _kept_as_sent(self, org: str, repo: str, name: str, body: Mapping[str, JSON]) -> None:
        held = self._held(org, repo)
        for ruleset_id, ruleset in held.items():
            if ruleset.name == name:
                bypass = body.get("bypass_actors")
                held[ruleset_id] = replace(
                    ruleset,
                    exclude=_excluded(body),
                    bypass=tuple(bypass) if isinstance(bypass, list) else (),
                    enforcement=str(body.get("enforcement", "disabled")),
                )


def _read(body: Mapping[str, JSON]) -> tuple[str, tuple[str, ...], dict[str, Mapping[str, JSON]]]:
    """The name, refs and rules a body sets, as GitHub reads them; a 422 where it's no branch
    ruleset."""
    name, conditions, rules = body.get("name"), body.get("conditions"), body.get("rules")
    if not isinstance(name, str) or body.get("target") != "branch":
        raise unprocessable("Invalid ruleset")
    ref_name = conditions.get("ref_name") if isinstance(conditions, dict) else None
    include = ref_name.get("include") if isinstance(ref_name, dict) else None
    if not isinstance(include, list) or not isinstance(rules, list):
        raise unprocessable("Invalid ruleset")
    by_type: dict[str, Mapping[str, JSON]] = {}
    for rule in rules:
        if not isinstance(rule, dict) or not isinstance(kind := rule.get("type"), str):
            raise unprocessable("Invalid rule")
        parameters = rule.get("parameters", {})
        by_type[kind] = cast(dict[str, JSON], parameters) if isinstance(parameters, dict) else {}
    return name, tuple(str(i) for i in include), by_type


def _excluded(body: Mapping[str, JSON]) -> tuple[str, ...]:
    conditions = body.get("conditions")
    ref_name = conditions.get("ref_name") if isinstance(conditions, dict) else None
    exclude = ref_name.get("exclude") if isinstance(ref_name, dict) else None
    return tuple(str(e) for e in exclude) if isinstance(exclude, list) else ()

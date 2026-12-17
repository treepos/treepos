"""A repo's branch rulesets, listed, read and changed: the rulesets protocol over githubkit, as
GitHub's JSON gives them, so a parameter treepos never sends is kept as GitHub has it."""

from collections.abc import Mapping
from typing import Any, cast

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.rulesets import RulesetData
from treepos.adapters.github_api.githubkit_api.transport import PER_PAGE, Transport
from treepos.core.json import JSON

BRANCH = "branch"


class RulesetsClient:
    """Fills `RulesetsApi`."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def rulesets(self, org: str, repo: str) -> list[RulesetData]:
        repos = self._t.rest.repos
        listed: list[JSON] = []
        page = 1
        while True:
            answer = cast(
                object,
                self._t.call(
                    lambda page=page: repos.get_repo_rulesets(
                        org,
                        repo,
                        includes_parents=False,
                        targets=BRANCH,
                        per_page=PER_PAGE,
                        page=page,
                    ).json()
                ),
            )
            if not isinstance(answer, list):
                raise ApiError(f"GitHub's answer for {repo}'s rulesets isn't a list")
            each = cast(list[JSON], answer)
            listed += each
            if len(each) < PER_PAGE:
                break
            page += 1
        ids = [
            s["id"]
            for s in listed
            if isinstance(s, dict) and s.get("target") == BRANCH and isinstance(s.get("id"), int)
        ]
        return [self._ruleset(org, repo, cast(int, ruleset_id)) for ruleset_id in ids]

    def _ruleset(self, org: str, repo: str, ruleset_id: int) -> RulesetData:
        repos = self._t.rest.repos
        answer = cast(
            object,
            self._t.call(
                lambda: repos.get_repo_ruleset(org, repo, ruleset_id, includes_parents=False).json()
            ),
        )
        found: Mapping[str, JSON] = (
            cast(Mapping[str, JSON], answer) if isinstance(answer, dict) else {}
        )
        for needed in ("name", "target", "enforcement"):
            if not isinstance(found.get(needed), str):
                raise ApiError(
                    f"GitHub's answer for {repo}'s ruleset {ruleset_id} lacks its {needed}"
                )
        return RulesetData(
            ruleset_id,
            cast(str, found["name"]),
            cast(str, found["target"]),
            cast(str, found["enforcement"]),
            _refs(found.get("conditions"), "include"),
            _refs(found.get("conditions"), "exclude"),
            _rules(found.get("rules")),
            _bypass(found.get("bypass_actors")),
        )

    def create_ruleset(self, org: str, repo: str, body: Mapping[str, JSON]) -> None:
        repos = self._t.rest.repos
        self._t.send(lambda: repos.create_repo_ruleset(org, repo, data=cast(Any, dict(body))))

    def update_ruleset(
        self, org: str, repo: str, ruleset_id: int, body: Mapping[str, JSON]
    ) -> None:
        repos = self._t.rest.repos
        self._t.send(
            lambda: repos.update_repo_ruleset(org, repo, ruleset_id, data=cast(Any, dict(body)))
        )

    def delete_ruleset(self, org: str, repo: str, ruleset_id: int) -> None:
        repos = self._t.rest.repos
        self._t.call(lambda: repos.delete_repo_ruleset(org, repo, ruleset_id))


def _bypass(value: JSON | None) -> tuple[JSON, ...] | None:
    return tuple(cast(list[JSON], value)) if isinstance(value, list) else None


def _refs(conditions: JSON | None, which: str) -> tuple[str, ...]:
    ref_name = conditions.get("ref_name") if isinstance(conditions, dict) else None
    refs = ref_name.get(which) if isinstance(ref_name, dict) else None
    return tuple(r for r in refs if isinstance(r, str)) if isinstance(refs, list) else ()


def _rules(rules: JSON | None) -> dict[str, Mapping[str, JSON]]:
    found: dict[str, Mapping[str, JSON]] = {}
    for rule in rules if isinstance(rules, list) else []:
        if isinstance(rule, dict) and isinstance(kind := rule.get("type"), str):
            parameters = rule.get("parameters")
            found[kind] = cast(dict[str, JSON], parameters) if isinstance(parameters, dict) else {}
    return found

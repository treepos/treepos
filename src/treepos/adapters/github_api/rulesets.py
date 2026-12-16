"""A repo's branch rulesets over GitHub's API: each managed repo's read as GitHub gives them, and
each operation written.

Only the repos the tree manages are read, and of those only where the org's plan offers rulesets,
as `repository/offers.py` says: a repo that isn't public has none on GitHub Free, where GitHub
refuses to list them, nor where the plan can't be seen, so it's never asked. The org's repos are
listed once, kept until a repo is written, and each repo's rulesets read once, kept until a write
to them (`AloneReads`), as apply reads a type again before each of its operations. A
ruleset is written whole: the refs and rules the operation names, enforced, with no bypass
actors. Any call failing is a `ReadError`, never a repo with no rulesets, and so is a ruleset
whose bypass actors GitHub doesn't give, as to an account that isn't an admin (I6).
"""

from collections.abc import Callable, Mapping
from typing import assert_never

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.rulesets import RulesetData, RulesetsApi
from treepos.adapters.github_api.repos import AloneReads
from treepos.adapters.github_api.writing import gone, write
from treepos.core.json import JSON
from treepos.github.repository.model import Repo
from treepos.github.repository.offers import offered
from treepos.github.ruleset.address import address
from treepos.github.ruleset.model import Rules, Ruleset
from treepos.github.ruleset.operations import (
    CreateRuleset,
    DeleteRuleset,
    RulesetOperation,
    UpdateRuleset,
)
from treepos.ports.github import ReadError


class RulesetsReader:
    def __init__(
        self,
        api: RulesetsApi,
        repos: Callable[[str], Mapping[str, Repo]],
        managed: Callable[[Repo], bool],
        plan: Callable[[str], str | None],
        alone: AloneReads,
    ) -> None:
        self._api, self._repos, self._managed, self._plan = api, repos, managed, plan
        self._alone = alone

    def read(self, org: str) -> Mapping[str, Ruleset]:
        try:
            plan = self._alone.plan(self._plan, org)
            found = [
                _ruleset(repo.name, data)
                for repo in self._alone.listed(self._repos, org).values()
                if self._managed(repo) and offered(plan, repo.visibility)
                for data in self._alone.rulesets(
                    lambda name=repo.name: self._api.rulesets(org, name), org, repo.name
                )
            ]
        except ApiError as error:
            raise ReadError(f"{org}'s rulesets can't be read: {error}") from error
        return {address(ruleset): ruleset for ruleset in found}


class RulesetsWriter:
    def __init__(self, api: RulesetsApi, *, alone: AloneReads) -> None:
        self._api, self._alone = api, alone

    def run(self, org: str, operation: RulesetOperation) -> None:
        what = f"{operation.repo}'s ruleset {operation.name}"
        repo = operation.repo
        try:
            match operation:
                case CreateRuleset(name=name, include=include, rules=rules):
                    body = _body(name, include, rules)
                    write(what, lambda: self._api.create_ruleset(org, repo, body))
                case UpdateRuleset(id=ruleset_id, name=name, include=include, rules=rules):
                    body = _body(name, include, rules)
                    write(what, lambda: self._api.update_ruleset(org, repo, ruleset_id, body))
                case DeleteRuleset(id=ruleset_id):
                    delete = lambda: self._api.delete_ruleset(org, repo, ruleset_id)  # noqa: E731
                    write(what, delete, done=gone)
                case _:
                    assert_never(operation)
        finally:
            self._alone.forget_rulesets(org, repo)


def _ruleset(repo: str, data: RulesetData) -> Ruleset:
    if data.bypass is None:
        raise ReadError(f"{repo}'s ruleset {data.name}'s bypass actors can't be read")
    enforcement = data.enforcement or ""
    return Ruleset(
        repo,
        data.name,
        data.include,
        data.rules,
        data.bypass,
        enforcement,
        data.id,
        data.exclude,
    )


def _body(name: str, include: tuple[str, ...], rules: Rules) -> dict[str, JSON]:
    return {
        "name": name,
        "target": "branch",
        "enforcement": "active",
        "bypass_actors": [],
        "conditions": {"ref_name": {"include": list(include), "exclude": []}},
        "rules": [
            {"type": kind, "parameters": dict(parameters)} if parameters else {"type": kind}
            for kind, parameters in rules.items()
        ],
    }

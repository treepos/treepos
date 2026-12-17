"""Rulesets over GitHub's API: the reader and writer, run over a fake of the client protocol,
against the rulesets contract and for what's particular to GitHub's API."""

from collections.abc import Iterable
from dataclasses import replace

import pytest
from tests.contracts.repos import DEFINED, VALUES, tree_manages
from tests.contracts.rulesets import ADMIN, MAIN, ORG, REPO, TAMPERED, RulesetsContract, created
from tests.support.api_errors import bad_gateway, retried
from tests.support.fake_github_api.repos import FakeReposApi
from tests.support.fake_github_api.rulesets import FakeRulesetsApi
from tests.support.fake_github_api.shared import SharedFake
from tests.support.github_data import string_properties

from treepos.adapters.github_api.api.rulesets import RulesetData
from treepos.adapters.github_api.repos import AloneReads, ReposReader, ReposWriter
from treepos.adapters.github_api.rulesets import RulesetsReader, RulesetsWriter
from treepos.github.organization.model import FREE
from treepos.github.repository.model import Repo, Visibility
from treepos.github.repository.operations import RepoOperation, SetProperties, UpdateRepo
from treepos.github.ruleset.model import Ruleset
from treepos.github.ruleset.operations import DeleteRuleset, RulesetOperation
from treepos.ports.github import Reader, ReadError, Writer


def adapters(
    *rulesets: Ruleset,
    visibility: Visibility = "public",
    plan: str | None = FREE,
    alone: AloneReads | None = None,
) -> tuple[FakeRulesetsApi, RulesetsReader, RulesetsWriter]:
    """The fake, holding repo `api` with these rulesets, and a reader and writer over it sharing
    what they read alone, as a run's do."""
    shared = SharedFake(ORG)
    shared.github.seed_repos(ORG, [Repo(REPO, visibility, properties=VALUES)])
    shared.github.properties(ORG).update(string_properties(*DEFINED))
    shared.github.plans[ORG] = plan
    api, alone = FakeRulesetsApi(shared), AloneReads() if alone is None else alone
    writer = RulesetsWriter(api, alone=alone)
    for ruleset in rulesets:
        writer.run(ORG, created(ruleset))
    repos = ReposReader(FakeReposApi(shared), tree_manages, alone)
    reader = RulesetsReader(
        api, repos.read, tree_manages, lambda org: shared.github.plans.get(org), alone
    )
    shared.calls.clear()
    return api, reader, writer


class TestApiRulesets(RulesetsContract):
    def make(self, rulesets: Iterable[Ruleset]) -> tuple[Reader[Ruleset], Writer[RulesetOperation]]:
        _, reader, writer = adapters(*rulesets)
        return reader, writer


def _asked(api: FakeRulesetsApi) -> int:
    return sum(1 for call in api.shared.calls if call[0] == "rulesets")


@pytest.mark.parametrize("plan", [FREE, None])
def test_a_repo_that_isnt_public_isnt_asked_where_the_plan_may_not_offer_rulesets(
    plan: str | None,
) -> None:
    api, reader, _ = adapters(visibility="private", plan=plan)
    assert reader.read(ORG) == {}
    assert _asked(api) == 0


def test_a_repo_that_isnt_public_is_read_on_a_paid_plan() -> None:
    _, reader, _ = adapters(MAIN, visibility="private", plan="team")
    assert [r.name for r in reader.read(ORG).values()] == [MAIN.name]


def test_a_repo_is_asked_once_until_a_write_to_it() -> None:
    api, reader, writer = adapters(MAIN)
    reader.read(ORG)
    ruleset = next(iter(reader.read(ORG).values()))
    assert _asked(api) == 1
    assert ruleset.id is not None
    writer.run(ORG, DeleteRuleset(REPO, MAIN.name, ruleset.id))
    assert reader.read(ORG) == {}
    assert _asked(api) == 2


REPO_WRITES = {
    "a rename": UpdateRepo(REPO, {"name": "api2"}, {}),
    "a change of visibility": UpdateRepo(REPO, {"visibility": "private"}, {}),
    "marks written, as in a claim": SetProperties(REPO, VALUES, {}),
    "another setting": UpdateRepo(REPO, {"has_wiki": False}, {}),
}


@pytest.mark.parametrize("write", REPO_WRITES.values(), ids=REPO_WRITES)
def test_the_orgs_repos_are_listed_once_until_a_repo_is_written(write: RepoOperation) -> None:
    alone = AloneReads()
    api, reader, writer = adapters(MAIN, alone=alone)
    ruleset = next(iter(reader.read(ORG).values()))
    assert ruleset.id is not None
    writer.run(ORG, DeleteRuleset(REPO, MAIN.name, ruleset.id))
    reader.read(ORG)
    assert len(api.shared.calls_to("repos")) == 1
    ReposWriter(FakeReposApi(api.shared), alone=alone).run(ORG, write)
    reader.read(ORG)
    assert len(api.shared.calls_to("repos")) == 2


def test_the_orgs_plan_is_read_once_a_run() -> None:
    api, reader, _ = adapters(MAIN)
    plans: list[str] = []

    def plan(org: str) -> str | None:
        plans.append(org)
        return FREE

    alone = AloneReads()
    repos = ReposReader(FakeReposApi(api.shared), tree_manages, alone)
    reader = RulesetsReader(api, repos.read, tree_manages, plan, alone)
    reader.read(ORG)
    reader.read(ORG)
    assert plans == [ORG]


def test_a_call_failing_is_a_read_error_never_a_repo_with_none() -> None:
    api, reader, _ = adapters(MAIN)
    api.shared.fail(bad_gateway(), on=["rulesets"])
    with pytest.raises(ReadError):
        reader.read(ORG)


def test_a_delete_tried_again_and_answered_not_found_was_made() -> None:
    api, reader, writer = adapters(MAIN)
    ruleset = next(iter(reader.read(ORG).values()))
    assert ruleset.id is not None
    api.shared.fail(retried(404), on=["delete_ruleset"], times=1)
    writer.run(ORG, DeleteRuleset(REPO, MAIN.name, ruleset.id))


def test_a_ruleset_is_sent_enforced_for_branches_with_no_bypass_actors() -> None:
    api, _, writer = adapters()
    writer.run(ORG, created(MAIN))
    body = api.shared.writes[-1][-1]
    assert isinstance(body, dict)
    assert (body["target"], body["enforcement"], body["bypass_actors"]) == ("branch", "active", [])
    assert body["conditions"] == {"ref_name": {"include": ["refs/heads/main"], "exclude": []}}


class _GivingNoBypass(FakeRulesetsApi):
    """The fake, giving no ruleset's bypass actors, as GitHub doesn't to an account not an admin."""

    def rulesets(self, org: str, repo: str) -> list[RulesetData]:
        return [replace(data, bypass=None) for data in super().rulesets(org, repo)]


def test_a_ruleset_whose_bypass_actors_github_doesnt_give_is_a_read_error() -> None:
    api, _, _ = adapters(MAIN)
    alone = AloneReads()
    repos = ReposReader(FakeReposApi(api.shared), tree_manages, alone)
    reader = RulesetsReader(_GivingNoBypass(api.shared), repos.read, tree_manages, _free, alone)
    with pytest.raises(ReadError):
        reader.read(ORG)


def _free(org: str) -> str:
    return FREE


def test_a_ruleset_is_sent_with_all_it_declares() -> None:
    api, _, writer = adapters()
    writer.run(ORG, created(TAMPERED))
    body = api.shared.writes[-1][-1]
    assert isinstance(body, dict)
    assert (body["enforcement"], body["bypass_actors"]) == ("disabled", [ADMIN])
    refs = {"include": ["refs/heads/main"], "exclude": ["refs/heads/main"]}
    assert body["conditions"] == {"ref_name": refs}

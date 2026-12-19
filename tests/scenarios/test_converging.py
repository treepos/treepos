"""Any sequence of changes to a tree, and to GitHub by hand, converges: once a plan is applied,
GitHub has what the tree says, the next plan is empty, each repo setting changed by hand that the
tree leaves unwritten is as it was changed, and the plan can't be applied again.

The tree's teams are never nested, and none is renamed: `test_teams.py` has those cases.
"""

import json
from itertools import count
from pathlib import Path
from typing import Any, cast

import pytest
from hypothesis import settings
from hypothesis import strategies as st
from hypothesis.stateful import (
    RuleBasedStateMachine,
    initialize,
    invariant,
    precondition,
    rule,
    run_state_machine_as_test,
)
from tests.support.github_state import OWNER, live_state
from tests.support.org_files import OrgFiles, findings, operations
from tests.support.runner_repo import acme, runner_repo
from tests.support.trees import team
from tests.support.walk import written

from treepos.kinds.branch_rule.ruleset import PREFIX
from treepos.pipeline.errors import BootstrapError

TEAMS = st.sampled_from(["devs", "ops"])
PRIVACIES = st.sampled_from([None, "closed", "secret"])
REPOS = st.sampled_from(["web", "api"])
DESCRIPTIONS = st.sampled_from([None, "", "ours"])
TEXTS = st.sampled_from(["", "theirs"])
BRANCHES = st.sampled_from(["main", "release"])

type Setting = tuple[str, str]  # a repo's name, and the setting's GitHub name


class Converging(RuleBasedStateMachine):
    def __init__(self, folder: Path) -> None:
        super().__init__()
        live = live_state(acme={"members": [OWNER], "plan": "team"})
        self.org = OrgFiles(runner_repo(folder, live=live))
        self.teams: dict[str, str | None] = {}  # each team's privacy, if the tree writes one
        self.repos: dict[str, tuple[str | None, frozenset[str]]] = {}  # description, branch rules
        self.by_hand: dict[Setting, str] = {}  # each changed by hand where the tree doesn't write

    def tree(self) -> dict[str, str]:
        teams = [team(n) if p is None else team(n, privacy=p) for n, p in self.teams.items()]
        repos = [_repo(name, *self.repos[name]) for name in self.repos]
        return {"org": json.dumps(acme(teams=teams, repositories=repos))}

    def converge(self) -> None:
        first = self.org.plan(self.tree())
        planned = self.org.on_disk.plan.read_text(encoding="utf-8")
        self.org.apply()
        if any(op.startswith("restore ") for op in operations(first)):
            self.org.run(self.tree())  # its stale rulesets wait a run (backlog B074)
        then = self.org.plan(self.tree())
        assert operations(then) == [], (operations(first), findings(first))
        assert [f["code"] for f in then["findings"] if f["level"] == "error"] == []
        if operations(first):
            self.org.on_disk.plan.write_text(planned, encoding="utf-8")
            with pytest.raises(BootstrapError, match="planned against another live state"):
                self.org.apply()

    def forget(self, name: str, *only: str) -> None:
        """Forget what was changed by hand on repo `name`, or only those settings of it."""
        for each in [s for s in self.by_hand if s[0] == name]:
            if not only or each[1] in only:
                del self.by_hand[each]

    # --- the tree ---------------------------------------------------------------------------

    @initialize(
        teams=st.dictionaries(TEAMS, PRIVACIES),
        repos=st.dictionaries(REPOS, st.tuples(DESCRIPTIONS, st.frozensets(BRANCHES))),
    )
    def start(
        self, teams: dict[str, str | None], repos: dict[str, tuple[str | None, frozenset[str]]]
    ) -> None:
        self.teams, self.repos = teams, repos
        self.converge()

    @rule(name=TEAMS, privacy=PRIVACIES)
    def put_team(self, name: str, privacy: str | None) -> None:
        self.teams[name] = privacy
        self.converge()

    @rule(name=TEAMS)
    def drop_team(self, name: str) -> None:
        self.teams.pop(name, None)
        self.converge()

    @rule(name=REPOS, description=DESCRIPTIONS)
    def put_repo(self, name: str, description: str | None) -> None:
        self.repos[name] = (description, self.repos.get(name, (None, frozenset()))[1])
        if description is not None:
            self.forget(name, "description")
        self.converge()

    @rule(name=REPOS)
    def drop_repo(self, name: str) -> None:
        self.repos.pop(name, None)
        self.converge()

    @precondition(lambda self: self.repos)
    @rule(data=st.data(), branch=BRANCHES, kept=st.booleans())
    def put_branch_rule(self, data: st.DataObject, branch: str, kept: bool) -> None:
        name = data.draw(st.sampled_from(sorted(self.repos)))
        description, branches = self.repos[name]
        self.repos[name] = (description, branches | {branch} if kept else branches - {branch})
        self.converge()

    # --- GitHub, by hand: after each step, it has what the tree says ------------------------

    @precondition(lambda self: self.teams)
    @rule(data=st.data(), privacy=st.sampled_from(["closed", "secret"]))
    def set_a_teams_privacy_on_github(self, data: st.DataObject, privacy: str) -> None:
        name = data.draw(st.sampled_from(sorted(self.teams)))
        self.org.change_team(name, privacy=privacy)  # which the tree writes, or its default
        self.converge()

    @precondition(lambda self: self.teams)
    @rule(data=st.data())
    def delete_a_team_on_github(self, data: st.DataObject) -> None:
        self.org.delete_team(data.draw(st.sampled_from(sorted(self.teams))))
        self.converge()

    @precondition(lambda self: self.org.repos)  # archived ones too
    @rule(data=st.data())
    def delete_a_repo_on_github(self, data: st.DataObject) -> None:
        name = data.draw(st.sampled_from(sorted(self.org.repos)))
        self.org.delete(name)
        self.forget(name)
        self.converge()

    @precondition(lambda self: self.repos)
    @rule(data=st.data(), setting=st.sampled_from(["description", "homepage"]), value=TEXTS)
    def change_a_repo_on_github(self, data: st.DataObject, setting: str, value: str) -> None:
        name = data.draw(st.sampled_from(sorted(self.repos)))
        self.org.change(name, **{setting: value})
        if setting == "homepage" or self.repos[name][0] is None:
            self.by_hand[name, setting] = value
        self.converge()

    def declared_rulesets(self) -> list[tuple[str, str]]:
        """Each repo's name and each ruleset's name, as the tree says they are."""
        held = [(name, b) for name, (_, branches) in self.repos.items() for b in branches]
        return sorted((name, PREFIX + branch) for name, branch in held)

    @precondition(lambda self: self.declared_rulesets())
    @rule(data=st.data())
    def change_a_ruleset_on_github(self, data: st.DataObject) -> None:
        name, ruleset = data.draw(st.sampled_from(self.declared_rulesets()))
        self.org.change_ruleset(name, ruleset, include=("refs/heads/theirs",))
        self.converge()

    @precondition(lambda self: self.declared_rulesets())
    @rule(data=st.data())
    def delete_a_ruleset_on_github(self, data: st.DataObject) -> None:
        self.org.delete_ruleset(*data.draw(st.sampled_from(self.declared_rulesets())))
        self.converge()

    # --- what holds after each ---------------------------------------------------------------

    @invariant()
    def github_has_what_the_tree_says(self) -> None:
        teams, repos, rulesets = self.org.teams, self.org.repos, self.org.rulesets
        assert set(teams) == set(self.teams)
        assert {name for name, repo in repos.items() if not repo.archived} == set(self.repos)
        for name, privacy in self.teams.items():
            assert teams[name].privacy == (privacy or "secret")  # GitHub's default, unnested
        for name, (description, branches) in self.repos.items():
            assert description is None or _text(repos[name].provider.description) == description
            covered = {n: r.include for n, r in rulesets.get(name, {}).items()}
            assert covered == {PREFIX + b: (f"refs/heads/{b}",) for b in branches}

    @invariant()
    def leaves_what_the_tree_doesnt_write(self) -> None:
        repos = self.org.repos
        for (name, setting), value in self.by_hand.items():
            assert _text(getattr(repos[name].provider, setting)) == value, (name, setting)


def _text(value: str | None) -> str:
    """A text setting as GitHub means it: its null is the empty string."""
    return value or ""


def _repo(name: str, description: str | None, branches: frozenset[str]) -> dict[str, Any]:
    rules = [
        {"kind": "branch_rule", "spec": {"github": {"name": b, "patterns": [b]}}}
        for b in sorted(branches)
    ]
    github: dict[str, Any] = {"branches": rules}
    if description is not None:
        github["description"] = description
    config = written("repository_config", name, github=github)
    return written("repository", name, github={"name": name}, config=config)


def test_any_sequence_of_changes_converges(tmp_path: Path) -> None:
    folders = (tmp_path / str(n) for n in count())
    # Each step of an example plans and applies, so it runs fewer than other properties.
    fewer = settings(max_examples=max(settings().max_examples // 20, 1), stateful_step_count=10)
    machine = cast(type[Converging], lambda: Converging(next(folders)))  # any factory will do
    run_state_machine_as_test(machine, settings=fewer)

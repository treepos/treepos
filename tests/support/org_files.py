"""An org as its files, planned and applied for real, so a test of what a change does shows the
files before and after it, and everything planned.

A file is its name and the repos it declares, or its text. `org` is the org's own, and each other is
a team's file: the config of the repo with its name as its handle. An operation is written as what
it does to which repo, and for one that writes marks, what they name: its owner, the repo whose
file declares it or `org`, and its handle."""

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from tests.support.runner_repo import RunnerRepo, acme
from tests.support.walk import written
from treepos.adapters.memory_github.live_state import dump, load
from treepos.adapters.memory_github.repos import ReposWriter
from treepos.adapters.memory_github.rulesets import RulesetsWriter
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.teams import TeamsWriter
from treepos.adapters.renderer_none.emit import emit
from treepos.adapters.renderer_none.parse import parse
from treepos.github.repository.as_read import as_read
from treepos.github.repository.model import Repo
from treepos.github.repository.operations import CreateRepo, RepoOperation, UpdateRepo
from treepos.github.ruleset.model import Ruleset
from treepos.github.ruleset.operations import DeleteRuleset, RulesetOperation, UpdateRuleset
from treepos.github.team.model import Team
from treepos.github.team.operations import DeleteTeam, TeamOperation, UpdateTeam
from treepos.pipeline.apply.run import run_apply
from treepos.pipeline.plan.result import plan_result
from treepos.pipeline.plan.run import run_plan
from treepos.pipeline.sign_in.live import LiveStateFile

type Files = Mapping[str, Sequence[dict[str, Any]] | str]

# What every plan of these orgs may say, which no test here is about.
ASIDE = {"node_held", "runner_repo_unnamed"}


def repo(handle: str, name: str | None = None, *previously: str, **spec: Any) -> dict[str, Any]:
    """A repo's entry, named as its handle unless it's given a name, with the names it had."""
    github = {"name": name or handle}
    return written("repository", handle, github=github, previously=list(previously), **spec)


def team(handle: str, name: str | None = None, *previously: str) -> dict[str, Any]:
    """A repo's entry whose config is the file with its handle as its name: a team's file."""
    config = written("ref/file", handle, file=f"{handle}.yaml")
    return repo(handle, name, *previously, config=config)


def broken(name: str) -> str:
    """The text of the team's file `name` with a mistake in it, so what it declares isn't known."""
    return json.dumps(written("repository_config", name, no_such_field=1))


@dataclass(frozen=True)
class OrgFiles:
    """`acme`, its files on disk and its live state, which each `run` changes."""

    on_disk: RunnerRepo

    def plan(self, files: Files) -> Any:
        """The plan for the tree in `files`, written where it's applied from."""
        for old in self.on_disk.folder.glob("*.yaml"):
            old.unlink()
        for name, held in files.items():
            text = held if isinstance(held, str) else json.dumps(_document(name, held))
            (self.on_disk.folder / f"{name}.yaml").write_text(text, encoding="utf-8")
        result = plan_result(run_plan(self.on_disk.top, live=LiveStateFile(self.on_disk.live)))
        self.on_disk.plan.write_text(json.dumps(result), encoding="utf-8")
        return result

    def apply(self) -> None:
        live = LiveStateFile(self.on_disk.live)
        applied = run_apply(self.on_disk.plan, to=live)
        assert applied.applied.complete

    def run(self, files: Files) -> list[str]:
        """Plan the tree in `files` and apply it: the operations planned."""
        planned = operations(self.plan(files))
        self.apply()
        return planned

    @property
    def repos(self) -> dict[str, Repo]:
        """Each live repo, by its name, as a run reads it: its marks read from its values."""
        return {each.name: as_read(each) for each in self._github().repos("acme").values()}

    @property
    def teams(self) -> dict[str, Team]:
        """Each live team, by its slug."""
        return dict(self._github().teams("acme"))

    @property
    def rulesets(self) -> dict[str, dict[str, Ruleset]]:
        """Each live repo's rulesets, by their names, by the repo's name."""
        held: dict[str, dict[str, Ruleset]] = {}
        for rulesets in self._github().rulesets("acme").values():
            for each in rulesets.values():
                held.setdefault(each.repo, {})[each.name] = each
        return held

    @property
    def ids(self) -> dict[str, int | None]:
        """Each live repo's ID, by its name: which repo it is, whatever its marks say."""
        return {name: each.id for name, each in self.repos.items()}

    # --- what someone does on GitHub by hand ----------------------------------------------------

    def rename(self, old: str, new: str) -> None:
        self._by_hand(UpdateRepo(old, changes={"name": new}, expect={}))

    def change(self, name: str, **changes: Any) -> None:
        """Change repo `name`'s settings, under GitHub's names, such as its `homepage`."""
        self._by_hand(UpdateRepo(name, changes=changes, expect={}))

    def make(self, name: str) -> None:
        self._by_hand(CreateRepo(Repo(name)))

    def delete(self, name: str) -> None:
        github = self._github()
        del github.repos("acme")[self.ids[name] or 0]
        self._keep(github)

    def change_team(self, slug: str, **changes: Any) -> None:
        """Change team `slug`'s settings, under GitHub's names, such as its `privacy`."""
        self._by_hand_on_team(UpdateTeam(slug, changes=changes, expect={}))

    def delete_team(self, slug: str) -> None:
        """Delete team `slug`."""
        self._by_hand_on_team(DeleteTeam(slug, expect={}))

    def change_ruleset(self, repo: str, name: str, **changes: Any) -> None:
        """Change repo `repo`'s ruleset `name`, such as what it covers, its `include`."""
        ruleset = self.rulesets[repo][name]
        self._by_hand_on_ruleset(
            UpdateRuleset(replace(ruleset, **changes), ruleset.id or 0, replace(ruleset, id=None))
        )

    def delete_ruleset(self, repo: str, name: str) -> None:
        """Delete repo `repo`'s ruleset `name`."""
        ruleset = self.rulesets[repo][name]
        self._by_hand_on_ruleset(DeleteRuleset(replace(ruleset, id=None), ruleset.id or 0))

    def _by_hand(self, operation: RepoOperation) -> None:
        github = self._github()
        ReposWriter(github).run("acme", operation)
        self._keep(github)

    def _by_hand_on_team(self, operation: TeamOperation) -> None:
        github = self._github()
        TeamsWriter(github).run("acme", operation)
        self._keep(github)

    def _by_hand_on_ruleset(self, operation: RulesetOperation) -> None:
        github = self._github()
        RulesetsWriter(github).run("acme", operation)
        self._keep(github)

    def _github(self) -> MemoryGitHub:
        return load(self.on_disk.live.read_text(encoding="utf-8"), file="github.yaml", parse=parse)

    def _keep(self, github: MemoryGitHub) -> None:
        self.on_disk.live.write_text(dump(github, emit=emit), encoding="utf-8")


def _document(name: str, repos: Sequence[dict[str, Any]]) -> dict[str, Any]:
    if name == "org":
        return acme(repositories=repos)
    return written("repository_config", name, repositories=repos)


def operations(result: Any) -> list[str]:
    """Each operation of the plan `result`, as the file's docstring says."""
    said: list[str] = []
    for each in result["operations"]:
        op, name, changes = each["op"], each["target"].get("name"), each["changes"]
        match op:
            case "create" | "mark" if each["target"]["kind"] == "repository":
                owner, marks = changes.get("owner", "org"), changes["marks"]
                said.append(f"{op} {name} as {owner}/{marks['treepos_handle']}")
            case "update" if set(changes) == {"name"}:
                said.append(f"rename {name} to {changes['name']}")
            case "update":
                said.append(f"update {name} {changes}")
            case _:
                said.append(f"{op} {name}")
    return said


def findings(result: Any) -> list[tuple[str, str]]:
    """Each finding of the plan `result`, as its node and its code, but for those `ASIDE`."""
    return [(f["node"], f["code"]) for f in result["findings"] if f["code"] not in ASIDE]

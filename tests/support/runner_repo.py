"""A runner repo and a live state on disk, as a test of a whole run needs them: `acme-runner`'s
`.treepos` folder, with the top file, `org.yaml`, beside the live-state file, and where the plan
and its apply result go.

A test passes what it's about, such as `org=acme(teams=[...])`, and reads the paths and the
command-line arguments by name, the tree's ID among them. Each file is written as JSON, which the
renderer reads as YAML, as `live_state` writes its own.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tests.support.github_state import OWNER, live_state
from tests.support.org import organization
from tests.support.people import WILL, account, people
from tests.support.repo import TREE_ID


def acme(**spec: Any) -> dict[str, Any]:
    """An `organization` as `organization()` writes it, with `will`, account 1, declared in its
    people and one of its members, as the owner every test org has, and `spec` over the rest."""
    registry = people([account("will", WILL)], retired=[])
    return organization(github={"members": ["will"]}, people=registry, **spec)


@dataclass(frozen=True)
class RunnerRepo:
    top: Path  # the top file, in the repo's .treepos folder
    live: Path  # the live-state file
    plan: Path  # where a plan is written, and read from
    applied: Path  # where an apply's result is written

    @property
    def folder(self) -> Path:
        return self.top.parent

    @property
    def top_arguments(self) -> list[str]:
        """The top file, which `plan` reads, and the tree's ID."""
        return [str(self.top), *self.tree_option]

    @property
    def tree_option(self) -> list[str]:
        """The tree's ID, which every run is given."""
        return ["--tree-id", TREE_ID]

    @property
    def live_option(self) -> list[str]:
        return ["--live-state", str(self.live)]

    @property
    def plan_out_option(self) -> list[str]:
        """Where `plan` writes its result."""
        return ["--out", str(self.plan)]

    @property
    def plan_option(self) -> list[str]:
        """The plan `apply` reads."""
        return ["--plan", str(self.plan)]

    @property
    def applied_out_option(self) -> list[str]:
        """Where `apply` writes its result."""
        return ["--out", str(self.applied)]

    @property
    def plan_arguments(self) -> list[str]:
        return ["plan", *self.top_arguments, *self.live_option, *self.plan_out_option]

    @property
    def apply_arguments(self) -> list[str]:
        return [
            "apply",
            *self.tree_option,
            *self.plan_option,
            *self.live_option,
            *self.applied_out_option,
        ]


def runner_repo(
    tmp_path: Path,
    *,
    org: Mapping[str, Any] | str | None = None,
    live: str | None = None,
) -> RunnerRepo:
    """The repo under `tmp_path`: `org` is written to the top file, `org.yaml`, as text if it's a
    string. `live` is the live-state file's text. The defaults are `acme()`, and GitHub with `will`
    its owner."""
    folder = tmp_path / "acme-runner" / ".treepos"
    folder.mkdir(parents=True)
    (folder / "org.yaml").write_text(_text(acme() if org is None else org), encoding="utf-8")
    (tmp_path / "github.yaml").write_text(
        live_state(acme={"members": [OWNER]}) if live is None else live, encoding="utf-8"
    )
    return RunnerRepo(
        folder / "org.yaml",
        tmp_path / "github.yaml",
        tmp_path / "plan.json",
        tmp_path / "applied.json",
    )


def _text(document: Mapping[str, Any] | str) -> str:
    return document if isinstance(document, str) else json.dumps(document) + "\n"

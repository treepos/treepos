"""A runner repo and a live state on disk, as a test of a whole run needs them: `acme-runner`'s
`.treepos` folder, with the runner file and the org file it reads, beside the live-state file, and
where the plan and its apply result go.

A test passes what it's about, such as `org=acme(teams=[...])`, and reads the paths and the
command-line options by name. Each file is written as JSON, which the renderer reads as YAML, as
`live_state` writes its own.
"""

import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tests.support.github_state import OWNER, live_state
from tests.support.org import organization
from tests.support.runner import runner as runner_object
from tests.support.walk import written

ORG_REF = written("ref/file", "acme", file="org.yaml")  # a runner's top: the org file beside it


def acme(**spec: Any) -> dict[str, Any]:
    """An `organization` as `organization()` writes it, with `will`, account 1, declared in its
    people and one of its members, as the owner every test org has, and `spec` over the rest."""
    people = written(
        "people",
        "acme-people",
        accounts=[written("account", "will", host="github.com", id=1)],
    )
    return organization(github={"members": ["will"]}, people=people, **spec)


@dataclass(frozen=True)
class RunnerRepo:
    runner: Path  # the runner file, in the repo's .treepos folder
    live: Path  # the live-state file
    plan: Path  # where a plan is written, and read from
    applied: Path  # where an apply's result is written

    @property
    def folder(self) -> Path:
        return self.runner.parent

    @property
    def runner_option(self) -> list[str]:
        return ["--runner", str(self.runner)]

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
        return ["plan", *self.runner_option, *self.live_option, *self.plan_out_option]

    @property
    def apply_arguments(self) -> list[str]:
        return [
            "apply",
            *self.plan_option,
            *self.runner_option,
            *self.live_option,
            *self.applied_out_option,
        ]


def runner_repo(
    tmp_path: Path,
    *,
    org: Mapping[str, Any] | str | None = None,
    runner: Mapping[str, Any] | str | None = None,
    live: str | None = None,
) -> RunnerRepo:
    """The repo under `tmp_path`: `org` is written to `org.yaml`, as text if it's a string, and
    `runner` to `runner.yaml`, which by default reads the org through a ref. `live` is the
    live-state file's text. The defaults are `acme()`, as a runner of tree 812044 reads it, and
    GitHub with `will` its owner."""
    folder = tmp_path / "acme-runner" / ".treepos"
    folder.mkdir(parents=True)
    (folder / "org.yaml").write_text(_text(acme() if org is None else org), encoding="utf-8")
    (folder / "runner.yaml").write_text(
        _text(runner_object(ORG_REF) if runner is None else runner), encoding="utf-8"
    )
    (tmp_path / "github.yaml").write_text(
        live_state(acme={"members": [OWNER]}) if live is None else live, encoding="utf-8"
    )
    return RunnerRepo(
        folder / "runner.yaml",
        tmp_path / "github.yaml",
        tmp_path / "plan.json",
        tmp_path / "applied.json",
    )


def _text(document: Mapping[str, Any] | str) -> str:
    return document if isinstance(document, str) else json.dumps(document) + "\n"

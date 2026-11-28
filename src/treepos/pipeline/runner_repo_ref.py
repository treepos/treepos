"""How a run names its runner repo outside a live-state file: by ID, as the action passes it
from the workflow's context, or by owner and name, which it looks up once. Never guessed."""

from dataclasses import dataclass


@dataclass(frozen=True)
class RunnerRepoId:
    id: int


@dataclass(frozen=True)
class RunnerRepoName:
    owner: str
    name: str

    def __str__(self) -> str:
        return f"{self.owner}/{self.name}"


type RunnerRepoRef = RunnerRepoId | RunnerRepoName


def parse_name(text: str) -> RunnerRepoName:
    """`owner/name` as a runner repo's name; a `ValueError` for anything else."""
    owner, slash, name = text.partition("/")
    if not (owner and slash and name) or "/" in name:
        raise ValueError(f"{text!r} isn't a repo's owner/name")
    return RunnerRepoName(owner, name)

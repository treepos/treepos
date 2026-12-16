"""A repo's ID in a custom property's value, such as the owner a repo's marks name, by the ID GitHub
gave the repo: one the writer made in this run has none when the plan is made, so the value names
the repo and the writer fills the ID in, never one looked up by name, so it's always the repo this
run made.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from treepos.github.repository.address import at


@dataclass(frozen=True)
class RepoId:
    """The ID of the repo `name`, as a value holds it, or none while the plan has yet to make the
    repo."""

    name: str
    id: int | None = None


type Values = Mapping[str, str | RepoId]  # custom property values, to be written


class UnmadeRepo(Exception):
    """Why values can't be written: they name a repo by an ID the writer never made."""


def resolved(values: Values, made_here: Mapping[str, int]) -> dict[str, str]:
    """`values`, to be written, each repo named by its ID: `made_here` is the ID of each repo the
    writer made in their org, by its address (`address.at`). An `UnmadeRepo` for a repo it didn't
    make."""
    return {name: _written(value, made_here) for name, value in values.items()}


def _written(value: str | RepoId, made_here: Mapping[str, int]) -> str:
    if isinstance(value, str):
        return value
    repo_id = value.id if value.id is not None else made_here.get(at(value.name))
    if repo_id is None:
        raise UnmadeRepo(f"repo {value.name} wasn't made by this run")
    return str(repo_id)

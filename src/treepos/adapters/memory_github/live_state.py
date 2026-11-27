"""A live-state file: the in-memory GitHub's starting state, for tests and previews.

Interim, and GitHub-shaped: each org by login, with its teams as GitHub keeps them, a parent
written before its children. Each team is made through the in-memory GitHub's own writer, so a
state GitHub couldn't hold is refused, and given GitHub's next ID, as GitHub would. The form
`import` writes, objects of the kinds, replaces it.
"""

from collections.abc import Mapping

from pydantic import BaseModel, ValidationError
from pydantic_core import ErrorDetails

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.teams import TeamsWriter
from treepos.adapters.renderer_none.parse import parse
from treepos.core.paths import FieldPath
from treepos.framework.many import Many
from treepos.framework.spec import STRICT
from treepos.github.team.model import Privacy, Team
from treepos.github.team.operations import CreateTeam
from treepos.ports.github import WriteRefused
from treepos.ports.renderer import RenderFailure


class LiveStateError(Exception):
    """A live-state file that can't be read, or holds a state GitHub couldn't."""


class _Team(BaseModel):
    model_config = STRICT
    name: str
    privacy: Privacy
    parent: str | None = None  # the parent's slug


class _Org(BaseModel):
    model_config = STRICT
    teams: Many[_Team] = ()


class _State(BaseModel):
    model_config = STRICT
    orgs: Mapping[str, _Org]


def load(text: str, *, file: str) -> MemoryGitHub:
    """The in-memory GitHub `text` describes; `file` is its name, for errors."""
    try:
        rendered = parse(text, file=file)
    except RenderFailure as failure:
        raise LiveStateError(f"{_at(file, failure.line)}: {failure.message}") from failure
    try:
        state = _State.model_validate(rendered.value)
    except ValidationError as error:
        problems = "; ".join(_problem(file, each, rendered.lines) for each in error.errors())
        raise LiveStateError(problems) from error
    github = MemoryGitHub(orgs=state.orgs)
    writer = TeamsWriter(github)
    for org, settings in state.orgs.items():
        for team in settings.teams:
            try:
                writer.run(org, CreateTeam(Team(team.name, team.privacy, team.parent)))
            except WriteRefused as error:
                raise LiveStateError(f"{file}: {org}: team {team.name}: {error}") from error
    return github


def _problem(file: str, error: ErrorDetails, lines: Mapping[str, int]) -> str:
    """One validation error, at the line of the value it's about, or its nearest holder's."""
    at = FieldPath(tuple(part for part in error["loc"]))
    line: int | None = None
    here: FieldPath | None = at
    while line is None and here is not None:
        line, here = lines.get(here.pointer), here.parent
    return f"{_at(file, line)}: {at}: {error['msg']}"


def _at(file: str, line: int | None) -> str:
    return file if line is None else f"{file}:{line}"

"""A live-state file: the in-memory GitHub's starting state, for tests and previews.

Interim, and GitHub-shaped: each org by login, with its teams as GitHub keeps them, a parent
written before its children and each with its members, and the org's members and invitees, each
by account ID. Each team is made through the in-memory GitHub's own writer, so a state GitHub
couldn't hold is refused, and given GitHub's next ID, as GitHub would; an account listed twice in
the org or in a team, or in a team and not the org, is refused too. A state is written back in
the same form, from the same models, each value as JSON that YAML reads as written, so applying a
plan to the file it was made from leaves the file as GitHub would be. The form `import` writes,
objects of the kinds, replaces it.
"""

import json
from collections.abc import Iterable, Iterator, Mapping
from typing import Annotated, cast

from pydantic import BaseModel, Field, ValidationError
from pydantic_core import ErrorDetails

from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.team_members import TeamMembersReader
from treepos.adapters.memory_github.teams import TeamsWriter
from treepos.adapters.renderer_none.parse import parse
from treepos.core.paths import FieldPath
from treepos.framework.many import Many
from treepos.framework.spec import STRICT
from treepos.github.org_member.model import OrgMember, Role
from treepos.github.team.model import Privacy, Team
from treepos.github.team.operations import CreateTeam
from treepos.github.team.slug import slug
from treepos.github.team_member.model import Role as TeamRole
from treepos.github.team_member.model import TeamMember
from treepos.ports.github import WriteRefused
from treepos.ports.renderer import RenderFailure


class LiveStateError(Exception):
    """A live-state file that can't be read, or holds a state GitHub couldn't."""


type _AccountId = Annotated[int, Field(ge=1)]  # as GitHub numbers accounts


class _TeamMember(BaseModel):
    model_config = STRICT
    id: _AccountId
    role: TeamRole = "member"


class _Team(BaseModel):
    model_config = STRICT
    name: str
    privacy: Privacy
    parent: str | None = None  # the parent's slug
    members: Many[_TeamMember] = ()


class _Member(BaseModel):
    model_config = STRICT
    id: _AccountId
    role: Role = "member"
    pending: bool = False  # invited, not yet accepted


class _Org(BaseModel):
    model_config = STRICT
    teams: Many[_Team] = ()
    members: Many[_Member] = ()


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
        members = [OrgMember(m.id, m.role, m.pending) for m in settings.members]
        in_teams = [
            TeamMember(slug(team.name), m.id, m.role)
            for team in settings.teams
            for m in team.members
        ]
        try:
            github.seed_members(org, members)
            github.seed_team_members(org, in_teams)
        except ValueError as error:
            raise LiveStateError(f"{file}: {org}: {error}") from error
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


def dump(github: MemoryGitHub) -> str:
    """`github`'s state as a live-state file: each org's teams, a parent before its children,
    each with its members, and the org's members and invitees.

    IDs aren't written: loading gives each team GitHub's next, in the order written.
    """
    state = _State(orgs={org: _org(github, org) for org in github.orgs})
    return "\n".join(_block(state.model_dump(exclude_defaults=True), "")) + "\n"


def _org(github: MemoryGitHub, org: str) -> _Org:
    in_teams = TeamMembersReader(github).read(org).values()
    return _Org(
        teams=tuple(
            _Team(
                name=team.name,
                privacy=team.privacy,
                parent=team.parent,
                members=_members_of(team, in_teams),
            )
            for team in _parents_first(org, github.teams(org).values())
        ),
        members=tuple(
            _Member(id=m.account, role=m.role, pending=m.pending)
            for m in github.members(org).values()
        ),
    )


def _members_of(team: Team, in_teams: Iterable[TeamMember]) -> tuple[_TeamMember, ...]:
    return tuple(_TeamMember(id=m.account, role=m.role) for m in in_teams if m.team == team.slug)


def _block(mapping: Mapping[str, object], indent: str) -> Iterator[str]:
    """A mapping in YAML's block style, each sequence's items and each leaf as JSON."""
    for key, value in mapping.items():
        nested: object = value
        if isinstance(nested, Mapping) and nested:
            yield f"{indent}{_flow(key)}:"
            yield from _block(cast(Mapping[str, object], nested), indent + "  ")
        elif isinstance(nested, tuple | list) and nested:
            yield f"{indent}{_flow(key)}:"
            items = cast(Iterable[object], nested)
            yield from (f"{indent}  - {_flow(item)}" for item in items)
        else:
            yield f"{indent}{_flow(key)}: {_flow(cast(object, nested))}"


def _flow(value: object) -> str:
    """`value` as JSON, which YAML reads as written once what YAML can't hold raw is escaped."""
    text = json.dumps(value, ensure_ascii=False)
    return "".join(c if _printable(c) else f"\\u{ord(c):04x}" for c in text)


def _printable(c: str) -> bool:
    """Whether YAML reads `c` back as written: its printable set, less the characters a YAML 1.1
    reader takes as line breaks (NEL, LS and PS), which it would fold to a space."""
    code = ord(c)
    return (
        0x20 <= code <= 0x7E
        or 0xA0 <= code <= 0xD7FF
        or 0xE000 <= code <= 0xFFFD
        or code >= 0x10000
    ) and code not in (0x2028, 0x2029)


def _parents_first(org: str, teams: Iterable[Team]) -> list[Team]:
    """`teams` in their order, each moved after its parent. The writer keeps parents from
    looping; a state seeded around it that loops can't be written, and says so."""
    pending, done, order = list(teams), set[str](), list[Team]()
    while pending:
        ready = next((t for t in pending if t.parent is None or t.parent in done), None)
        if ready is None:
            looping = ", ".join(team.slug for team in pending)
            raise ValueError(f"{org}'s teams' parents loop, so they can't be written: {looping}")
        pending.remove(ready)
        done.add(ready.slug)
        order.append(ready)
    return order

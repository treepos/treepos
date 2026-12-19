"""A live-state file: the in-memory GitHub's starting state.

Interim, and GitHub-shaped: each org by login, with its plan, GitHub Free unless written, or null
where the account can't see it, its settings, GitHub's for a new org unless written, its teams as
GitHub keeps them, a parent written before its children and each with its members as GitHub holds
them, the org's members and invitees, each by account ID, its repos, each with its ID, settings,
provider settings, custom property values and teams' access, each team by slug, as GitHub shows
them, and the custom properties it defines. A repo's ID is written, since its marks name an owner by
its ID; a team's isn't. Each team is made, and the custom properties defined, through the in-memory
GitHub's own writers, so a state GitHub couldn't hold is refused, and each team given GitHub's next
ID, as GitHub would; an account listed twice in the org or in a team, or in a team and not the org,
is refused too, and so are two repos with one name or ID. A state is written back in the same form,
from the same models, so what's written is what GitHub would hold. The text is parsed and written by
the functions a caller gives, as no adapter imports another."""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import asdict
from typing import Annotated, Any, Protocol

from pydantic import BaseModel, Field, ValidationError
from pydantic_core import ErrorDetails

from treepos.adapters.memory_github.mark_properties import MarkPropertiesWriter
from treepos.adapters.memory_github.store import NEW_ORG, MemoryGitHub
from treepos.adapters.memory_github.teams import NOTIFIED, TeamsWriter
from treepos.core.json import JSON
from treepos.core.paths import FieldPath
from treepos.framework.many import Many
from treepos.framework.spec import STRICT
from treepos.github.mark_properties.model import Definition, ValueType
from treepos.github.mark_properties.operations import DefineMarkProperties
from treepos.github.org_member.model import OrgMember, Role
from treepos.github.organization.model import FREE, Permission
from treepos.github.organization.provider import OrgProviderSettings
from treepos.github.organization.settings import SETTINGS
from treepos.github.repository.model import Repo, Visibility
from treepos.github.repository.provider import PROVIDER, ProviderSettings
from treepos.github.ruleset.model import Ruleset
from treepos.github.team.model import Privacy, Team
from treepos.github.team.operations import CreateTeam
from treepos.github.team.provider import Notification
from treepos.github.team.slug import slug
from treepos.github.team_access.model import Role as AccessRole
from treepos.github.team_access.model import TeamAccess
from treepos.github.team_member.model import Role as TeamRole
from treepos.github.team_member.model import TeamMember
from treepos.github.values.account_id import AccountId
from treepos.ports.github import WriteRefused
from treepos.ports.renderer import Rendered, RenderFailure


class LiveStateError(Exception):
    """A live-state file that can't be read, or holds a state GitHub couldn't."""


class Parse(Protocol):
    def __call__(self, text: str, *, file: str) -> Rendered:
        """`text` as one JSON value; a `RenderFailure` says why there's none."""
        ...


type Emit = Callable[[Mapping[str, JSON]], str]
"""A JSON object as text that a `Parse` reads back as it was."""


class _TeamMember(BaseModel):
    model_config = STRICT
    id: AccountId
    role: TeamRole = "member"


class _Team(BaseModel):
    model_config = STRICT
    name: str
    privacy: Privacy
    parent: str | None = None  # the parent's slug
    description: str = ""
    notification_setting: Notification = NOTIFIED
    members: Many[_TeamMember] = ()


class _Member(BaseModel):
    model_config = STRICT
    id: AccountId
    role: Role = "member"
    pending: bool = False  # invited, not yet accepted


class _Ruleset(BaseModel):
    """A repo's ruleset as GitHub shows it, given its ID when it's read."""

    model_config = STRICT
    name: str
    target: str = "branch"
    include: Many[str] = ()  # the refs it covers
    exclude: Many[str] = ()  # and those it leaves out
    rules: Mapping[str, Mapping[str, JSON]] = {}  # by type, its parameters
    bypass_actors: Many[JSON] = ()
    enforcement: str = "active"


class _RepoTeam(BaseModel):
    """A team's access to a repo: the team by slug, and its role."""

    model_config = STRICT
    team: str
    role: AccessRole


class _RepoOwn(BaseModel):
    model_config = STRICT
    id: Annotated[int, Field(ge=1)]  # GitHub's, which marks name an owner by, so it's kept
    name: str
    visibility: Visibility = "private"
    topics: Many[str] = ()
    archived: bool = False
    properties: Mapping[str, str | Many[str]] = {}  # its custom property values
    rulesets: Many[_Ruleset] = ()  # its branch rulesets
    teams: Many[_RepoTeam] = ()  # the teams with access to it


class _Repo(ProviderSettings, _RepoOwn):
    """A repo: its own settings, then its provider settings under GitHub's names, each left out
    where it's unset."""


class _OrgOwn(BaseModel):
    model_config = STRICT
    plan: str | None = FREE  # as GitHub names it, such as free or team
    default_repository_permission: Permission | None = None
    members_can_create_repositories: bool | None = None
    members_can_create_public_repositories: bool | None = None
    members_can_create_private_repositories: bool | None = None


class _Property(BaseModel):
    """A custom property's definition as GitHub lists it, each setting left out where it's GitHub's
    default."""

    model_config = STRICT
    value_type: ValueType
    allowed_values: Many[str] | None = None
    values_editable_by: str | None = "org_actors"
    required: bool | None = False
    default_value: str | None = None


class _Org(OrgProviderSettings, _OrgOwn):
    """An org: its plan, its settings under GitHub's names, each left out where it's as GitHub
    gives a new org, then its teams, members, repos and custom properties."""

    teams: Many[_Team] = ()
    members: Many[_Member] = ()
    repos: Many[_Repo] = ()
    custom_properties: Mapping[str, _Property] = {}  # by name, as the org defines them


class _State(BaseModel):
    model_config = STRICT
    orgs: Mapping[str, _Org]


def load(text: str, *, file: str, parse: Parse) -> MemoryGitHub:
    """The in-memory GitHub `text` describes, as `parse` reads it; `file` is its name, for
    errors."""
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
                made = Team(
                    team.name,
                    team.privacy,
                    team.parent,
                    description=team.description,
                    notification_setting=team.notification_setting,
                )
                writer.run(org, CreateTeam(made))
            except WriteRefused as error:
                raise LiveStateError(f"{file}: {org}: team {team.name}: {error}") from error
        members = [OrgMember(m.id, m.role, m.pending) for m in settings.members]
        in_teams = [
            TeamMember(slug(team.name), m.id, m.role)
            for team in settings.teams
            for m in team.members
        ]
        repos = [
            Repo(
                r.name,
                r.visibility,
                tuple(r.topics),
                r.archived,
                r.id,
                properties=r.properties,
                provider=ProviderSettings(**{name: getattr(r, name) for name in PROVIDER}),
            )
            for r in settings.repos
        ]
        try:
            github.seed_members(org, members)
            github.seed_team_members(org, in_teams)
            github.seed_repos(org, repos)
            _seed_rulesets(github, org, settings.repos)
            granted = (TeamAccess(r.name, t.team, t.role) for r in settings.repos for t in r.teams)
            github.seed_team_access(org, granted)
            defined = (
                Definition(n, **p.model_dump()) for n, p in settings.custom_properties.items()
            )
            MarkPropertiesWriter(github).run(org, DefineMarkProperties(tuple(defined)))
            github.plans[org] = settings.plan
            written = {name: getattr(settings, name) for name in SETTINGS}
            github.settings(org).update({k: v for k, v in written.items() if v is not None})
        except (ValueError, WriteRefused) as error:
            raise LiveStateError(f"{file}: {org}: {error}") from error
    return github


def _seed_rulesets(github: MemoryGitHub, org: str, repos: Iterable[_Repo]) -> None:
    """Each repo's rulesets, each given the next ID; two in a repo with one name GitHub never
    holds, so they're refused."""
    held = github.rulesets(org)
    for repo in repos:
        rulesets = held.setdefault(repo.id, {})
        for each in repo.rulesets:
            if any(r.name == each.name for r in rulesets.values()):
                raise ValueError(f"repo {repo.name} has two rulesets named {each.name}")
            made = github.new_ruleset_id()
            rulesets[made] = Ruleset(
                repo.name,
                each.name,
                tuple(each.include),
                each.rules,
                tuple(each.bypass_actors),
                each.enforcement,
                made,
                tuple(each.exclude),
                each.target,
            )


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


def dump(github: MemoryGitHub, *, emit: Emit) -> str:
    """`github`'s state as a live-state file, as `emit` writes it: each org's plan where it isn't
    GitHub Free, its teams, a parent before its children, each with its members, the org's members
    and invitees, its repos, each with its teams' access, and the custom properties it defines.

    A team's ID isn't written: loading gives each GitHub's next, in the order written. A repo's
    is, since a repo's marks name an owner by its ID.
    """
    state = _State(orgs={org: _org(github, org) for org in github.orgs})
    return emit(state.model_dump(mode="json", exclude_defaults=True))


def _org(github: MemoryGitHub, org: str) -> _Org:
    in_teams = github.held_team_members(org)  # as GitHub holds them, so a load gives them back
    granted = github.held_team_access(org)
    return _Org(
        plan=github.plan(org),
        **_settings_of(github, org),
        teams=tuple(
            _Team(
                name=team.name,
                privacy=team.privacy,
                parent=team.parent,
                description=team.description or "",
                notification_setting=team.notification_setting or NOTIFIED,
                members=_members_of(team, in_teams),
            )
            for team in _parents_first(org, github.teams(org).values())
        ),
        members=tuple(
            _Member(id=m.account, role=m.role, pending=m.pending)
            for m in github.members(org).values()
        ),
        repos=tuple(
            _Repo(
                id=repo.id or 0,
                name=repo.name,
                visibility=repo.visibility,
                topics=repo.topics,
                archived=repo.archived,
                properties=repo.properties,
                rulesets=tuple(
                    _Ruleset(
                        name=r.name,
                        target=r.target,
                        include=r.include,
                        exclude=r.exclude,
                        rules=r.rules,
                        bypass_actors=r.bypass,
                        enforcement=r.enforcement,
                    )
                    for r in github.rulesets(org).get(repo.id or 0, {}).values()
                ),
                teams=tuple(
                    _RepoTeam(team=a.team, role=a.role) for a in granted if a.repo == repo.name
                ),
                **repo.provider.model_dump(),
            )
            for repo in github.repos(org).values()
        ),
        custom_properties={
            name: _Property(**{k: v for k, v in asdict(d).items() if k != "name"})
            for name, d in sorted(github.properties(org).items())
        },
    )


def _settings_of(github: MemoryGitHub, org: str) -> dict[str, Any]:
    """The org's settings that aren't as GitHub gives a new org, the only ones written."""
    return {k: v for k, v in github.settings(org).items() if v != NEW_ORG[k]}


def _members_of(team: Team, in_teams: Iterable[TeamMember]) -> tuple[_TeamMember, ...]:
    return tuple(_TeamMember(id=m.account, role=m.role) for m in in_teams if m.team == team.slug)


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

"""A live-state file: the in-memory GitHub's starting state, made through GitHub's own rules."""

import json
from contextlib import suppress
from dataclasses import asdict, replace
from types import NoneType, UnionType
from typing import Any, Union, get_args, get_origin, get_type_hints

import pytest
from hypothesis import example, given
from hypothesis import strategies as st
from tests.support.repo import VALUES

from treepos.adapters.memory_github.live_state import LiveStateError, dump, load
from treepos.adapters.memory_github.mark_properties import MarkPropertiesWriter
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.teams import TeamsWriter
from treepos.adapters.renderer_none.emit import emit
from treepos.adapters.renderer_none.parse import parse
from treepos.github.mark_properties.model import Definition, ValueType
from treepos.github.mark_properties.operations import DefineMarkProperties
from treepos.github.org_member.model import ROLES, OrgMember
from treepos.github.organization.model import FREE, Org
from treepos.github.organization.provider import OrgProviderSettings
from treepos.github.organization.settings import OWN
from treepos.github.repository.model import Repo, Visibility
from treepos.github.repository.provider import PAIRED, ProviderSettings
from treepos.github.ruleset.model import Ruleset
from treepos.github.team.model import PRIVACIES, Team
from treepos.github.team.operations import CreateTeam, UpdateTeam
from treepos.github.team.provider import Notification
from treepos.github.team_access.model import ROLES as ACCESS_ROLES
from treepos.github.team_access.model import TeamAccess
from treepos.github.team_member.model import ROLES as TEAM_ROLES
from treepos.github.team_member.model import TeamMember
from treepos.ports.github import WriteRefused

STATE = """orgs:
  acme:
    teams:
      - {name: Engineering, privacy: closed}
      - {name: devs, privacy: closed, parent: engineering}
  empty: {}
"""


def test_each_orgs_teams_are_made_in_order_each_given_githubs_id() -> None:
    github = load(STATE, file="github.yaml", parse=parse)
    assert [(slug, team.id) for slug, team in github.teams("acme").items()] == [
        ("engineering", 1),
        ("devs", 2),
    ]


def test_an_org_written_with_no_teams_has_none() -> None:
    assert load(STATE, file="github.yaml", parse=parse).teams("empty") == {}


@pytest.mark.parametrize(
    ("text", "says"),
    [
        ("orgs: [", "^github.yaml:1: "),
        (
            "orgs: {acme: {teams: [{name: a, privacy: open}]}}",
            r"^github.yaml:1: orgs.acme.teams\[0\].privacy: ",
        ),
        ("orgs: {acme: {webhooks: []}}", "orgs.acme.webhooks: Extra inputs"),
        (
            "orgs: {acme: {teams: [{name: a, privacy: closed, id: 7}]}}",
            r"teams\[0\]\.id: Extra inputs",
        ),
        (
            "orgs: {acme: {teams: [{name: a, privacy: closed, parent: b}]}}",
            "acme: team a: there's no parent team b",
        ),
        (
            "orgs: {acme: {teams: [{name: a, privacy: closed}, {name: A, privacy: closed}]}}",
            "team A: a team named a already has the slug a",
        ),
        ("orgs: {acme: {members: [{id: 7, role: admin}]}}", "role"),
        ("orgs: {acme: {members: [{id: 0}]}}", "id"),
        (
            "orgs: {acme: {teams: [{name: a, privacy: secret, members: [{id: 7}]}]}}",
            "acme: account 7 is in team a, not the org",
        ),
        (
            "orgs: {acme: {members: [{id: 7}], teams: [{name: a, privacy: secret,"
            " members: [{id: 7, role: maintainer}, {id: 7}]}]}}",
            "acme: account 7 is in team a twice",
        ),
        (
            "orgs: {acme: {teams: [{name: a, privacy: secret, members: [{id: 7, role: owner}]}]}}",
            "role",
        ),
        ("orgs: {acme: {members: [{id: 7}, {id: 7, role: owner}]}}", "acme: account 7 is seeded"),
        (
            "orgs: {acme: {custom_properties: {team: {value_type: string, required: true}}}}",
            "acme: required with no default value: team",
        ),
    ],
    ids=[
        "not yaml",
        "a value GitHub has no",
        "an object not modelled",
        "an id",
        "no parent",
        "a slug twice",
        "a role GitHub has no",
        "an account ID GitHub never gives",
        "a team member not in the org",
        "a team member twice",
        "a team role GitHub has no",
        "an account twice",
        "a required property with no default",
    ],
)
def test_a_state_github_couldnt_hold_is_refused_saying_why(text: str, says: str) -> None:
    with pytest.raises(LiveStateError, match=says):
        load(text, file="github.yaml", parse=parse)


def test_a_team_written_before_its_parent_is_refused() -> None:
    text = (
        "orgs: {acme: {teams: [{name: b, privacy: closed, parent: a}, {name: a, privacy: closed}]}}"
    )
    with pytest.raises(LiveStateError, match="acme: team b"):
        load(text, file="github.yaml", parse=parse)


def test_a_value_wrong_on_a_later_line_is_reported_at_its_line() -> None:
    text = "orgs:\n  acme:\n    teams:\n      - {name: a, privacy: open}\n"
    with pytest.raises(LiveStateError, match=r"^github.yaml:4: orgs.acme.teams\[0\].privacy: "):
        load(text, file="github.yaml", parse=parse)


def held(github: MemoryGitHub) -> tuple[object, ...]:
    """Each org's plan and settings, teams with their settings, members, team members as GitHub
    holds them, repos and custom properties, repos' rulesets as JSON less the IDs they're given
    when read, and teams' access to repos, whatever order they're kept in."""
    orgs = {org: (github.plan(org), github.settings(org)) for org in github.orgs}
    teams = {
        org: sorted(
            (t.name, t.privacy, t.parent, t.description, t.notification_setting)
            for t in github.teams(org).values()
        )
        for org in github.orgs
    }
    members = {org: github.members(org) for org in github.orgs}
    in_teams = {org: set(github.held_team_members(org)) for org in github.orgs}
    repos = {org: (github.repos(org), github.properties(org)) for org in github.orgs}
    rulesets = {
        org: {
            repo: json.dumps(
                [asdict(replace(r, id=None)) for r in sorted(kept.values(), key=lambda r: r.name)],
                sort_keys=True,
            )
            for repo, kept in github.rulesets(org).items()
            if kept
        }
        for org in github.orgs
    }
    access = {org: set(github.held_team_access(org)) for org in github.orgs}
    return orgs, teams, members, in_teams, repos, rulesets, access


def test_each_orgs_members_and_invitees_are_read_by_account_a_member_unless_said() -> None:
    github = load(
        "orgs: {acme: {members: [{id: 7}, {id: 8, role: owner, pending: true}]}}",
        file="github.yaml",
        parse=parse,
    )
    assert github.members("acme") == {
        7: OrgMember(account=7, role="member"),
        8: OrgMember(account=8, role="owner", pending=True),
    }


def test_a_parent_is_written_before_its_children_whatever_order_they_were_made_in() -> None:
    github = load(STATE, file="github.yaml", parse=parse)
    writer = TeamsWriter(github)
    writer.run("acme", CreateTeam(Team(name="platform", privacy="closed")))
    writer.run("acme", UpdateTeam("engineering", changes={"parent": "platform"}, expect={}))
    written = load(dump(github, emit=emit), file="github.yaml", parse=parse)
    assert [t.name for t in written.teams("acme").values()] == ["platform", "Engineering", "devs"]


def test_parents_seeded_in_a_loop_cant_be_written_and_say_so() -> None:
    github = MemoryGitHub(orgs=["acme"])
    github.teams("acme").update(
        a=Team(name="a", privacy="closed", parent="b"),
        b=Team(name="b", privacy="closed", parent="a"),
    )
    with pytest.raises(ValueError, match="parents loop"):
        dump(github, emit=emit)


NAMES = st.text(st.characters(codec="utf-8"), min_size=1, max_size=12)
IDS = st.integers(1, 2**40)
VALUES_OF_A_PROPERTY = NAMES | st.lists(NAMES, max_size=3).map(tuple)
TEXT = st.text(st.characters(codec="utf-8"), max_size=12)
NOTIFICATIONS: list[Notification] = list(get_args(Notification.__value__))
JSON_VALUES = st.recursive(
    st.none()
    | st.booleans()
    | st.integers()
    | st.floats(allow_nan=False, allow_infinity=False)
    | TEXT,
    lambda inner: st.lists(inner, max_size=3) | st.dictionaries(TEXT, inner, max_size=3),
    max_leaves=8,
)


@st.composite
def states(draw: st.DrawFn) -> MemoryGitHub:
    """Orgs, each with a plan and settings, teams made, renamed and moved through the writer,
    which refuses what GitHub would, members, team members, repos with their settings, property
    values, rulesets and teams' access, and custom properties defined."""
    orgs = draw(st.lists(NAMES, max_size=3, unique=True))
    github = MemoryGitHub(orgs=orgs)
    writer = TeamsWriter(github)
    for org in orgs:
        for _ in range(draw(st.integers(0, 10))):
            slugs = list(github.teams(org))
            parent = draw(st.none() | st.sampled_from(slugs)) if slugs else None
            if slugs and draw(st.booleans()):
                changes = draw(st.sampled_from([{"name": draw(NAMES)}, {"parent": parent}]))
                operation = UpdateTeam(draw(st.sampled_from(slugs)), changes=changes, expect={})
            else:
                team = Team(
                    name=draw(NAMES),
                    privacy=draw(st.sampled_from(PRIVACIES)),
                    parent=parent,
                    description=draw(st.none() | TEXT),
                    notification_setting=draw(st.none() | st.sampled_from(NOTIFICATIONS)),
                )
                operation = CreateTeam(team)
            with suppress(WriteRefused):  # GitHub wouldn't hold it, so nor does the state
                writer.run(org, operation)
        accounts = draw(st.lists(IDS, max_size=5, unique=True))
        roles = st.sampled_from(ROLES)
        github.seed_members(org, [OrgMember(a, draw(roles), draw(st.booleans())) for a in accounts])
        if accounts and (slugs := list(github.teams(org))):
            pairs = st.tuples(st.sampled_from(slugs), st.sampled_from(accounts))
            chosen = draw(st.lists(pairs, max_size=6, unique=True))
            in_teams = [TeamMember(t, a, draw(st.sampled_from(TEAM_ROLES))) for t, a in chosen]
            github.seed_team_members(org, in_teams)
        names = draw(st.lists(REPO_NAMES, max_size=4, unique_by=str.lower))
        ids = draw(st.lists(IDS, min_size=len(names), max_size=len(names), unique=True))
        properties = st.dictionaries(NAMES, VALUES_OF_A_PROPERTY, max_size=3)
        repos = [
            Repo(
                n,
                draw(st.sampled_from(VISIBILITIES)),
                topics=tuple(draw(st.lists(NAMES, max_size=3, unique=True))),
                archived=draw(st.booleans()),
                id=i,
                properties=draw(properties),
                provider=draw(REPO_PROVIDER),
            )
            for n, i in zip(names, ids, strict=True)
        ]
        github.seed_repos(org, repos)
        for repo in github.repos(org).values():
            each = draw(st.lists(rulesets(repo.name), max_size=2, unique_by=lambda r: r.name))
            made = (replace(r, id=github.new_ruleset_id()) for r in each)
            github.rulesets(org)[repo.id or 0] = {r.id or 0: r for r in made}
        if names and (slugs := list(github.teams(org))):
            pairs = st.tuples(st.sampled_from(names), st.sampled_from(slugs))
            chosen = draw(st.lists(pairs, max_size=6, unique=True))
            granted = [TeamAccess(r, t, draw(st.sampled_from(ACCESS_ROLES))) for r, t in chosen]
            github.seed_team_access(org, granted)
        used = sorted({k for repo in repos for k in repo.properties})
        named = st.sampled_from(used) | NAMES if used else NAMES
        defined = draw(st.lists(definitions(named), max_size=4, unique_by=lambda d: d.name))
        MarkPropertiesWriter(github).run(org, DefineMarkProperties(tuple(defined)))
        github.plans[org] = draw(st.sampled_from([FREE, None]) | NAMES)
        github.settings(org).update(draw(ORG_VALUES))
    return github


def definitions(names: st.SearchStrategy[str]) -> st.SearchStrategy[Definition]:
    """A custom property's definition, each field any value it holds, less a required one with no
    default, which the writer refuses."""
    return st.builds(
        Definition,
        name=names,
        value_type=st.sampled_from(get_args(ValueType.__value__)),
        allowed_values=st.none() | st.lists(NAMES, max_size=3, unique=True).map(tuple),
        values_editable_by=st.none() | TEXT,
        required=st.none() | st.booleans(),
        default_value=st.none() | TEXT,
    ).filter(lambda d: not d.required or d.default_value is not None)


def rulesets(repo: str) -> st.SearchStrategy[Ruleset]:
    """A ruleset on this repo, each field any value it holds."""
    return st.builds(
        Ruleset,
        repo=st.just(repo),
        name=NAMES,
        include=st.lists(TEXT, max_size=3).map(tuple),
        rules=st.dictionaries(NAMES, st.dictionaries(TEXT, JSON_VALUES, max_size=3), max_size=3),
        bypass=st.lists(JSON_VALUES, max_size=3).map(tuple),
        enforcement=NAMES,
        exclude=st.lists(TEXT, max_size=3).map(tuple),
        target=NAMES,
    )


def settings_of(fields: dict[str, Any]) -> st.SearchStrategy[dict[str, Any]]:
    """Some of these settings, by name, each a value its type allows."""
    optional = {
        name: TEXT if str in get_args(kind) else present(kind) for name, kind in fields.items()
    }
    return st.fixed_dictionaries({}, optional=optional)


def present(kind: Any) -> st.SearchStrategy[Any]:
    """Any value of this type but none, drawn from its other members: a filter that passes over
    none gives up the whole example each time none is drawn."""
    if get_origin(kind) in (Union, UnionType):
        return st.one_of(*(st.from_type(k) for k in get_args(kind) if k is not NoneType))
    return st.from_type(kind)


def paired(values: dict[str, Any]) -> dict[str, Any]:
    """`values` less each commit message drawn without its title, which GitHub takes only
    together."""
    alone = {message for message, title in PAIRED if title not in values}
    return {name: value for name, value in values.items() if name not in alone}


ORG_HINTS = get_type_hints(Org)
ORG_VALUES = settings_of(
    {name: ORG_HINTS[name] for name in OWN}
    | {name: f.annotation for name, f in OrgProviderSettings.model_fields.items()}
)
REPO_PROVIDER = settings_of(
    {name: f.annotation for name, f in ProviderSettings.model_fields.items()}
).map(lambda values: ProviderSettings(**paired(values)))
REPO_NAMES = st.text(alphabet="abc.-_", min_size=1, max_size=8).filter(
    lambda n: n not in (".", "..") and not n.lower().endswith(".git")
)
VISIBILITIES: list[Visibility] = list(get_args(Visibility.__value__))


def a_team_named(name: str) -> MemoryGitHub:
    """An org holding one team, by this name."""
    github = MemoryGitHub(orgs=["acme"])
    TeamsWriter(github).run("acme", CreateTeam(Team(name=name, privacy="secret")))
    return github


@given(states())
@example(a_team_named('a: "b" # c'))  # a name YAML would read otherwise, unless it's quoted
def test_any_state_reads_back_as_it_was_written(github: MemoryGitHub) -> None:
    assert held(load(dump(github, emit=emit), file="github.yaml", parse=parse)) == held(github)


REPOS = """orgs:
  acme:
    custom_properties:
      treepos_handle: {value_type: string}
      treepos_marks: {value_type: single_select, allowed_values: ["1"]}
      treepos_owner: {value_type: string, values_editable_by: org_and_repo_actors}
      treepos_status:
        {value_type: single_select, allowed_values: [managed, removed],
         required: true, default_value: managed}
    repos:
      - {id: 812044, name: acme-runner}
      - id: 9
        name: api
        visibility: public
        topics: [config]
        properties:
          treepos_owner: org
          treepos_handle: api
          treepos_status: managed
          treepos_marks: "1"
"""


def test_each_orgs_repos_keep_their_ids_settings_and_property_values() -> None:
    repo = load(REPOS, file="github.yaml", parse=parse).repos("acme")[9]
    assert (repo.name, repo.visibility, repo.topics, repo.properties) == (
        "api",
        "public",
        ("config",),
        VALUES,
    )


def test_an_org_defines_the_custom_properties_it_lists_each_as_listed() -> None:
    assert load(REPOS, file="github.yaml", parse=parse).properties("acme") == {
        "treepos_handle": Definition("treepos_handle", "string"),
        "treepos_marks": Definition("treepos_marks", "single_select", ("1",)),
        "treepos_owner": Definition("treepos_owner", "string", None, "org_and_repo_actors"),
        "treepos_status": Definition(
            "treepos_status", "single_select", ("managed", "removed"), "org_actors", True, "managed"
        ),
    }


def test_a_custom_property_of_a_type_github_has_none_of_is_refused() -> None:
    state = "orgs: {acme: {custom_properties: {team: {value_type: number}}}}"
    with pytest.raises(LiveStateError, match="value_type"):
        load(state, file="github.yaml", parse=parse)


def test_a_new_repo_is_never_given_a_seeded_ones_id() -> None:
    github = load(REPOS, file="github.yaml", parse=parse)
    assert github.new_repo_id() > 812044


@pytest.mark.parametrize(
    ("repos", "says"),
    [
        ("[{id: 1, name: api}, {id: 2, name: API}]", "named API"),
        ("[{id: 1, name: api}, {id: 1, name: web}]", "the ID 1"),
    ],
    ids=["one name", "one id"],
)
def test_two_repos_with_one_name_or_one_id_are_refused(repos: str, says: str) -> None:
    with pytest.raises(LiveStateError, match=says):
        load(f"orgs: {{acme: {{repos: {repos}}}}}", file="github.yaml", parse=parse)


REPO_SETTINGS = (
    "orgs:\n  acme:\n    repos:\n"
    "      - {id: 9, name: api, has_wiki: false, merge_commit_title: PR_TITLE}\n"
)


def test_a_repos_provider_settings_are_read_and_those_left_out_stay_unset() -> None:
    (repo,) = load(REPO_SETTINGS, file="github.yaml", parse=parse).repos("acme").values()
    assert repo.provider == ProviderSettings(has_wiki=False, merge_commit_title="PR_TITLE")


def test_a_repos_provider_settings_left_out_are_left_out_of_a_state_written_back() -> None:
    assert "has_issues" not in dump(load(REPO_SETTINGS, file="github.yaml", parse=parse), emit=emit)


@pytest.mark.parametrize(
    ("org", "plan"),
    [("{}", "free"), ("{plan: team}", "team"), ("{plan: null}", None)],
)
def test_an_orgs_plan_is_github_free_unless_written(org: str, plan: str | None) -> None:
    assert load(f"orgs: {{acme: {org}}}", file="github.yaml", parse=parse).plan("acme") == plan


def test_github_free_is_left_out_of_a_state_written_back() -> None:
    assert "plan" not in dump(MemoryGitHub(orgs=["acme"]), emit=emit)


TEAM_SETTINGS = (
    "orgs:\n  acme:\n    teams:\n"
    "      - {name: devs, privacy: secret, description: The devs,"
    " notification_setting: notifications_disabled}\n"
    "      - {name: ops, privacy: secret}\n"
)


def test_a_teams_provider_settings_are_read() -> None:
    devs = load(TEAM_SETTINGS, file="github.yaml", parse=parse).teams("acme")["devs"]
    assert (devs.description, devs.notification_setting) == ("The devs", "notifications_disabled")


def test_a_team_written_with_no_provider_settings_has_githubs_own() -> None:
    ops = load(TEAM_SETTINGS, file="github.yaml", parse=parse).teams("acme")["ops"]
    assert (ops.description, ops.notification_setting) == ("", "notifications_enabled")


def test_a_teams_provider_settings_are_written_back_githubs_own_left_out() -> None:
    written = dump(load(TEAM_SETTINGS, file="github.yaml", parse=parse), emit=emit)
    assert "The devs" in written
    assert "notifications_enabled" not in written


ORG_SETTINGS = (
    "orgs:\n  acme:\n    default_repository_permission: none\n    blog: https://acme.test\n"
)


def test_an_orgs_settings_are_read() -> None:
    settings = load(ORG_SETTINGS, file="github.yaml", parse=parse).settings("acme")
    assert (settings["default_repository_permission"], settings["blog"]) == (
        "none",
        "https://acme.test",
    )


def test_an_orgs_settings_are_written_back_githubs_for_a_new_org_left_out() -> None:
    written = dump(load(ORG_SETTINGS, file="github.yaml", parse=parse), emit=emit)
    assert "blog" in written
    assert "has_repository_projects" not in written


ACCESS = """orgs:
  acme:
    teams:
      - {name: devs, privacy: closed}
    repos:
      - id: 9
        name: api
        teams: [{team: devs, role: maintain}]
"""


def test_each_repos_teams_access_is_read_by_the_teams_slug() -> None:
    github = load(ACCESS, file="github.yaml", parse=parse)
    assert github.held_team_access("acme") == [TeamAccess("api", "devs", "maintain")]


@pytest.mark.parametrize(
    ("teams", "says"),
    [
        ("[{team: ops, role: read}]", "team ops or repo api isn't there"),
        ("[{team: devs, role: read}, {team: devs, role: write}]", "devs has access to api twice"),
        ("[{team: devs, role: pull}]", "role"),
    ],
    ids=["a team not there", "a team twice", "a role GitHub reads as none"],
)
def test_access_github_couldnt_hold_is_refused(teams: str, says: str) -> None:
    state = ACCESS.replace("[{team: devs, role: maintain}]", teams)
    with pytest.raises(LiveStateError, match=says):
        load(state, file="github.yaml", parse=parse)

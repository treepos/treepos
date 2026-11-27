"""A live-state file: the in-memory GitHub's starting state, made through GitHub's own rules."""

from contextlib import suppress

import pytest
from hypothesis import given
from hypothesis import strategies as st

from treepos.adapters.memory_github.live_state import LiveStateError, dump, load
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_github.teams import TeamsWriter
from treepos.github.team.model import Privacy, Team
from treepos.github.team.operations import CreateTeam, UpdateTeam
from treepos.ports.github import WriteRefused

STATE = """orgs:
  acme:
    teams:
      - {name: Engineering, privacy: closed}
      - {name: devs, privacy: closed, parent: engineering}
  empty: {}
"""


def test_each_orgs_teams_are_made_in_order_each_given_githubs_id() -> None:
    github = load(STATE, file="github.yaml")
    assert github.teams("acme") == {
        "engineering": Team(name="Engineering", privacy="closed", id=1),
        "devs": Team(name="devs", privacy="closed", parent="engineering", id=2),
    }
    assert github.teams("empty") == {}


@pytest.mark.parametrize(
    ("text", "says"),
    [
        ("orgs: [", "^github.yaml:1: "),
        (
            "orgs: {acme: {teams: [{name: a, privacy: open}]}}",
            r"^github.yaml:1: orgs.acme.teams\[0\].privacy: ",
        ),
        ("orgs: {acme: {repos: []}}", "orgs.acme.repos: Extra inputs"),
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
    ],
    ids=[
        "not yaml",
        "a value GitHub has no",
        "an object not modelled",
        "an id",
        "no parent",
        "a slug twice",
    ],
)
def test_a_state_github_couldnt_hold_is_refused_saying_why(text: str, says: str) -> None:
    with pytest.raises(LiveStateError, match=says):
        load(text, file="github.yaml")


def test_a_parent_is_written_before_its_children() -> None:
    text = (
        "orgs: {acme: {teams: [{name: b, privacy: closed, parent: a}, {name: a, privacy: closed}]}}"
    )
    with pytest.raises(LiveStateError, match="acme: team b"):
        load(text, file="github.yaml")


def test_a_value_wrong_on_a_later_line_is_reported_at_its_line() -> None:
    text = "orgs:\n  acme:\n    teams:\n      - {name: a, privacy: open}\n"
    with pytest.raises(LiveStateError, match=r"^github.yaml:4: orgs.acme.teams\[0\].privacy: "):
        load(text, file="github.yaml")


def team_names(github: MemoryGitHub) -> dict[str, list[tuple[str, str, str | None]]]:
    """Each org's teams, whatever order they're kept in."""
    return {
        org: sorted((t.name, t.privacy, t.parent) for t in github.teams(org).values())
        for org in github.orgs
    }


def test_a_state_written_back_reads_as_it_was() -> None:
    github = load(STATE, file="github.yaml")
    assert team_names(load(dump(github), file="github.yaml")) == team_names(github)


def test_a_parent_is_written_before_its_children_whatever_order_they_were_made_in() -> None:
    github = load(STATE, file="github.yaml")
    writer = TeamsWriter(github)
    writer.run("acme", CreateTeam(Team(name="platform", privacy="closed")))
    writer.run("acme", UpdateTeam("engineering", changes={"parent": "platform"}, expect={}))
    written = load(dump(github), file="github.yaml")
    assert [t.name for t in written.teams("acme").values()] == ["platform", "Engineering", "devs"]


def test_a_name_yaml_would_read_otherwise_is_written_so_it_reads_back() -> None:
    github = MemoryGitHub(orgs=["acme"])
    TeamsWriter(github).run("acme", CreateTeam(Team(name='a: "b" # c', privacy="secret")))
    assert team_names(load(dump(github), file="github.yaml")) == {
        "acme": [('a: "b" # c', "secret", None)]
    }


def test_no_orgs_is_written_as_none() -> None:
    assert dump(MemoryGitHub(orgs=[])) == '"orgs": {}\n'


def test_parents_seeded_in_a_loop_cant_be_written_and_say_so() -> None:
    github = MemoryGitHub(orgs=["acme"])
    github.teams("acme").update(
        a=Team(name="a", privacy="closed", parent="b"),
        b=Team(name="b", privacy="closed", parent="a"),
    )
    with pytest.raises(ValueError, match="parents loop"):
        dump(github)


NAMES = st.text(st.characters(codec="utf-8"), min_size=1, max_size=12)
PRIVACIES: list[Privacy] = ["secret", "closed"]


@st.composite
def states(draw: st.DrawFn) -> MemoryGitHub:
    """Orgs of teams made, renamed and moved through the writer, which refuses what GitHub would."""
    orgs = draw(st.lists(NAMES, min_size=1, max_size=3, unique=True))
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
                    name=draw(NAMES), privacy=draw(st.sampled_from(PRIVACIES)), parent=parent
                )
                operation = CreateTeam(team)
            with suppress(WriteRefused):  # GitHub wouldn't hold it, so nor does the state
                writer.run(org, operation)
    return github


@given(states())
def test_any_state_github_could_hold_reads_back_as_it_was_written(github: MemoryGitHub) -> None:
    assert team_names(load(dump(github), file="github.yaml")) == team_names(github)

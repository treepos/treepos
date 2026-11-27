"""A live-state file: the in-memory GitHub's starting state, made through GitHub's own rules."""

import pytest

from treepos.adapters.memory_github.live_state import LiveStateError, load
from treepos.github.team.model import Team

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

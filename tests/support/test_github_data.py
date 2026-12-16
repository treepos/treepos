"""The data a test builds for GitHub's client protocol: what it gives, and what `over` changes."""

import re

from tests.support.github_data import SHA, repo_data, string_properties, team_data
from treepos.adapters.github_api.api.repos import RepoData
from treepos.adapters.github_api.api.teams import TeamData
from treepos.github.mark_properties.model import Definition


def test_a_team_is_closed_with_no_parent_and_named_and_slugged_as_given() -> None:
    assert team_data("eng") == TeamData(1, "eng", "eng", "closed", None)


def test_what_a_team_is_given_replaces_what_it_has() -> None:
    team = team_data("eng", id=7, name="Eng", parent="Org", privacy="secret", description="x")
    assert (team.id, team.name, team.slug, team.parent, team.privacy, team.description) == (
        7,
        "Eng",
        "eng",
        "Org",
        "secret",
        "x",
    )


def test_a_repo_is_private_and_unarchived_with_no_topics_or_settings() -> None:
    assert repo_data("api") == RepoData(1, "api", "private", (), False, {})


def test_what_a_repo_is_given_replaces_what_it_has() -> None:
    repo = repo_data("api", id=9, visibility="public", topics=("a",), archived=True)
    assert (repo.id, repo.visibility, repo.topics, repo.archived) == (9, "public", ("a",), True)


def test_a_sha_is_forty_hex_digits() -> None:
    assert re.fullmatch(r"[0-9a-f]{40}", SHA)


def test_each_property_named_is_a_plain_string_property() -> None:
    assert string_properties("a", "b") == {
        "a": Definition("a", "string"),
        "b": Definition("b", "string"),
    }

"""Teams over GitHub's API: what the reader and writer ask the client protocol, and make of it."""

from collections.abc import Mapping

import pytest

from treepos.adapters.github_api.api import ApiError, TeamData
from treepos.adapters.github_api.teams import TeamsReader, TeamsWriter
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, DeleteTeam, UpdateTeam
from treepos.ports.github import ReadError, WriteRefused


class Recorded:
    """A client protocol that answers from a list of teams, and records each call it's made."""

    def __init__(self, *teams: TeamData, fails: bool = False) -> None:
        self.listed, self.fails, self.calls = list(teams), fails, list[tuple[object, ...]]()

    def _answer(self) -> None:
        if self.fails:
            raise ApiError("GitHub answered 502: Bad Gateway", status=502)

    def teams(self, org: str) -> list[TeamData]:
        self._answer()
        return self.listed

    def team_id(self, org: str, slug: str) -> int:
        self._answer()
        found = [team.id for team in self.listed if team.slug == slug]
        if not found:
            raise ApiError("GitHub answered 404: Not Found", status=404)
        return found[0]

    def create_team(self, org: str, *, name: str, privacy: str, parent_id: int | None) -> None:
        self._answer()
        self.calls.append(("create", org, name, privacy, parent_id))

    def update_team(self, org: str, slug: str, changes: Mapping[str, object]) -> None:
        self._answer()
        self.calls.append(("update", org, slug, dict(changes)))

    def delete_team(self, org: str, slug: str) -> None:
        self._answer()
        self.calls.append(("delete", org, slug))


ENG = TeamData(1, "Eng", "eng", "closed", None)


def test_teams_are_read_by_slug_as_the_model_holds_them() -> None:
    reader = TeamsReader(Recorded(ENG, TeamData(2, "devs", "devs", "secret", "eng")))
    assert reader.read("acme") == {
        "eng": Team("Eng", "closed", None, 1),
        "devs": Team("devs", "secret", "eng", 2),
    }


def test_a_read_that_fails_is_a_read_error_never_an_org_with_no_teams() -> None:
    with pytest.raises(ReadError, match="502"):
        TeamsReader(Recorded(fails=True)).read("acme")


def test_a_privacy_the_model_doesnt_know_is_a_read_error_never_a_guess() -> None:
    with pytest.raises(ReadError, match="privacy"):
        TeamsReader(Recorded(TeamData(1, "eng", "eng", "visible", None))).read("acme")


def test_a_team_is_created_under_its_parent_by_the_parents_id() -> None:
    api = Recorded(ENG)
    TeamsWriter(api).run("acme", CreateTeam(Team("devs", "closed", "eng")))
    assert api.calls == [("create", "acme", "devs", "closed", 1)]


def test_a_move_names_the_new_parent_by_id_and_a_move_to_the_top_clears_it() -> None:
    api = Recorded(ENG)
    writer = TeamsWriter(api)
    writer.run("acme", UpdateTeam("devs", changes={"parent": "eng", "name": "Devs"}, expect={}))
    writer.run("acme", UpdateTeam("devs", changes={"parent": None}, expect={}))
    assert api.calls == [
        ("update", "acme", "devs", {"name": "Devs", "parent_team_id": 1}),
        ("update", "acme", "devs", {"parent_team_id": None}),
    ]


def test_a_team_is_deleted_by_slug() -> None:
    api = Recorded(ENG)
    TeamsWriter(api).run("acme", DeleteTeam("eng", expect={}))
    assert api.calls == [("delete", "acme", "eng")]


def test_a_write_github_refuses_is_refused_naming_the_team() -> None:
    with pytest.raises(WriteRefused, match="team eng in acme: GitHub answered 502"):
        TeamsWriter(Recorded(fails=True)).run("acme", DeleteTeam("eng", expect={}))


def test_a_team_under_a_parent_github_doesnt_have_is_refused_naming_the_parent() -> None:
    api = Recorded()
    with pytest.raises(WriteRefused, match="there's no parent team eng in acme"):
        TeamsWriter(api).run("acme", CreateTeam(Team("devs", "closed", "eng")))
    assert api.calls == []


def test_a_change_to_anything_but_a_setting_is_refused_before_github_is_asked() -> None:
    api = Recorded(ENG)
    with pytest.raises(WriteRefused, match="team eng's id can't be changed"):
        TeamsWriter(api).run("acme", UpdateTeam("eng", changes={"id": 9}, expect={}))
    assert api.calls == []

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

    def create_team(
        self,
        org: str,
        *,
        name: str,
        privacy: str,
        parent_id: int | None,
        provider: Mapping[str, object] | None = None,
    ) -> None:
        self._answer()
        call = ("create", org, name, privacy, parent_id)
        self.calls.append(call if not provider else (*call, dict(provider)))

    def update_team(self, org: str, slug: str, changes: Mapping[str, object]) -> None:
        self._answer()
        self.calls.append(("update", org, slug, dict(changes)))

    def delete_team(self, org: str, slug: str) -> None:
        self._answer()
        self.calls.append(("delete", org, slug))


ENG = TeamData(1, "Eng", "eng", "closed", None)


def test_teams_are_read_by_slug_as_the_model_holds_them() -> None:
    reader = TeamsReader(Recorded(ENG, TeamData(2, "devs", "devs", "secret", "Eng")))
    assert reader.read("acme") == {
        "eng": Team("Eng", "closed", None, 1, ""),  # a description GitHub has as null is empty
        "devs": Team("devs", "secret", "eng", 2, ""),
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
    api = Recorded(ENG, TeamData(2, "devs", "devs", "closed", None))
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


ENGINEERING = TeamData(1, "Engineering", "engineering-1", "closed", None)


def test_a_team_is_known_by_its_names_slug_whatever_slug_github_gave_it() -> None:
    reader = TeamsReader(
        Recorded(ENGINEERING, TeamData(2, "devs", "devs", "closed", "Engineering"))
    )
    live = reader.read("acme")
    assert set(live) == {"engineering", "devs"}
    assert live["devs"].parent == "engineering"


def test_a_write_names_the_team_and_its_parent_as_github_does() -> None:
    api = Recorded(ENGINEERING)
    writer = TeamsWriter(api)
    writer.run("acme", CreateTeam(Team("devs", "closed", "engineering")))
    writer.run("acme", UpdateTeam("engineering", changes={"privacy": "secret"}, expect={}))
    writer.run("acme", DeleteTeam("engineering", expect={}))
    assert api.calls == [
        ("create", "acme", "devs", "closed", 1),
        ("update", "acme", "engineering-1", {"privacy": "secret"}),
        ("delete", "acme", "engineering-1"),
    ]


def test_a_write_to_a_team_github_doesnt_have_is_refused_before_it_is_asked() -> None:
    api = Recorded(ENG)
    with pytest.raises(WriteRefused, match="there's no such team"):
        TeamsWriter(api).run("acme", DeleteTeam("devs", expect={}))
    assert api.calls == []


def test_two_teams_whose_names_give_one_slug_are_a_read_error_never_one_of_them() -> None:
    clash = Recorded(ENGINEERING, TeamData(2, "engineering!", "engineering", "closed", None))
    with pytest.raises(ReadError, match="both engineering"):
        TeamsReader(clash).read("acme")


def test_a_write_where_two_teams_give_one_slug_is_refused_before_it_is_made() -> None:
    clash = Recorded(ENGINEERING, TeamData(2, "engineering!", "engineering", "closed", None))
    with pytest.raises(WriteRefused, match="both engineering"):
        TeamsWriter(clash).run("acme", DeleteTeam("engineering", expect={}))
    assert clash.calls == []


def test_a_team_is_created_with_the_provider_settings_it_declares() -> None:
    api = Recorded()
    made = Team(
        "ops", "secret", description="On call", notification_setting="notifications_disabled"
    )
    TeamsWriter(api).run("acme", CreateTeam(made))
    settings = {"description": "On call", "notification_setting": "notifications_disabled"}
    assert api.calls == [("create", "acme", "ops", "secret", None, settings)]

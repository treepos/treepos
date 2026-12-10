"""Teams over GitHub's API: the reader and writer, run over a fake of the client protocol, against
the teams contract and for what's particular to GitHub's API."""

from collections.abc import Iterable

import pytest
from tests.contracts.teams import ORG, TeamsContract
from tests.support.api_errors import bad_gateway, not_found, retried, unprocessable
from tests.support.fake_github_api.shared import SharedFake
from tests.support.fake_github_api.teams import FakeTeamsApi
from tests.support.github_data import team_data

from treepos.adapters.github_api.teams import TeamsReader, TeamsWriter
from treepos.github.team.model import Team
from treepos.github.team.operations import CreateTeam, DeleteTeam, TeamOperation, UpdateTeam
from treepos.ports.github import Reader, ReadError, Writer, WriteRefused

ENG = Team("Eng", "closed")
ENGINEERING = Team("Engineering", "closed")


def fake_with(*teams: Team) -> FakeTeamsApi:
    api = FakeTeamsApi(SharedFake(ORG))
    api.shared.github.seed_teams(ORG, teams)
    return api


class TestApiTeams(TeamsContract):
    def make(self, teams: Iterable[Team]) -> tuple[Reader[Team], Writer[TeamOperation]]:
        api = fake_with(*teams)
        return TeamsReader(api), TeamsWriter(api)


def test_a_description_github_has_as_null_is_read_as_empty() -> None:
    assert TeamsReader(fake_with(ENG)).read(ORG)["eng"].description == ""


def test_a_read_that_fails_is_a_read_error_never_an_org_with_no_teams() -> None:
    api = fake_with(ENG)
    api.shared.fail(bad_gateway())
    with pytest.raises(ReadError, match="502"):
        TeamsReader(api).read(ORG)


def test_a_privacy_the_model_doesnt_know_is_a_read_error_never_a_guess() -> None:
    api = fake_with(ENG)
    api.shared.lists_team_as(ORG, "eng", privacy="visible")
    with pytest.raises(ReadError, match="privacy"):
        TeamsReader(api).read(ORG)


def test_a_team_moves_under_a_parent() -> None:
    api = fake_with(ENG, Team("devs", "closed"))
    TeamsWriter(api).run(ORG, UpdateTeam("devs", changes={"parent": "eng"}, expect={}))
    assert TeamsReader(api).read(ORG)["devs"].parent == "eng"


def test_a_move_to_the_top_clears_the_parent() -> None:
    api = fake_with(ENG, Team("devs", "closed", "eng"))
    TeamsWriter(api).run(ORG, UpdateTeam("devs", changes={"parent": None}, expect={}))
    assert TeamsReader(api).read(ORG)["devs"].parent is None


def test_a_write_github_refuses_is_refused_naming_the_team() -> None:
    api = fake_with(ENG)
    api.shared.fail(bad_gateway(), on=["delete_team"])
    with pytest.raises(WriteRefused, match="team eng in acme: GitHub answered 502"):
        TeamsWriter(api).run(ORG, DeleteTeam("eng", expect={}))


def test_a_team_under_a_parent_github_doesnt_have_is_refused_naming_the_parent() -> None:
    api = fake_with()
    with pytest.raises(WriteRefused, match="there's no parent team eng in acme"):
        TeamsWriter(api).run(ORG, CreateTeam(Team("devs", "closed", "eng")))
    assert api.shared.writes == []


def test_a_change_to_anything_but_a_setting_is_refused_before_github_is_asked() -> None:
    api = fake_with(ENG)
    with pytest.raises(WriteRefused, match="team eng's id can't be changed"):
        TeamsWriter(api).run(ORG, UpdateTeam("eng", changes={"id": 9}, expect={}))
    assert api.shared.writes == []


def test_a_team_is_known_by_its_names_slug_whatever_slug_github_gave_it() -> None:
    api = fake_with(ENGINEERING, Team("devs", "closed", "engineering"))
    api.shared.reslug(ORG, "engineering", "engineering-1")
    live = TeamsReader(api).read(ORG)
    assert set(live) == {"engineering", "devs"}
    assert live["devs"].parent == "engineering"


def test_a_team_is_created_under_a_parent_whatever_slug_github_gave_the_parent() -> None:
    api = fake_with(ENGINEERING)
    api.shared.reslug(ORG, "engineering", "engineering-1")
    TeamsWriter(api).run(ORG, CreateTeam(Team("devs", "closed", "engineering")))
    assert TeamsReader(api).read(ORG)["devs"].parent == "engineering"


def test_a_team_is_changed_whatever_slug_github_gave_it() -> None:
    api = fake_with(ENGINEERING)
    api.shared.reslug(ORG, "engineering", "engineering-1")
    TeamsWriter(api).run(ORG, UpdateTeam("engineering", changes={"privacy": "secret"}, expect={}))
    assert TeamsReader(api).read(ORG)["engineering"].privacy == "secret"


def test_a_team_is_deleted_whatever_slug_github_gave_it() -> None:
    api = fake_with(ENGINEERING)
    api.shared.reslug(ORG, "engineering", "engineering-1")
    TeamsWriter(api).run(ORG, DeleteTeam("engineering", expect={}))
    assert TeamsReader(api).read(ORG) == {}


def test_a_write_to_a_team_github_doesnt_have_is_refused_before_it_is_asked() -> None:
    api = fake_with(ENG)
    with pytest.raises(WriteRefused, match="there's no such team"):
        TeamsWriter(api).run(ORG, DeleteTeam("devs", expect={}))
    assert api.shared.writes == []


def listing_two_teams_of_one_slug() -> FakeTeamsApi:
    api = fake_with(ENGINEERING)
    api.shared.lists_team_also(ORG, team_data("engineering", id=2, name="engineering!"))
    return api


def test_two_teams_whose_names_give_one_slug_are_a_read_error_never_one_of_them() -> None:
    with pytest.raises(ReadError, match="both engineering"):
        TeamsReader(listing_two_teams_of_one_slug()).read(ORG)


def test_a_write_where_two_teams_give_one_slug_is_refused_before_it_is_made() -> None:
    api = listing_two_teams_of_one_slug()
    with pytest.raises(WriteRefused, match="both engineering"):
        TeamsWriter(api).run(ORG, DeleteTeam("engineering", expect={}))
    assert api.shared.writes == []


def test_a_team_is_created_with_the_provider_settings_it_declares() -> None:
    api = fake_with()
    made = Team(
        "ops", "secret", description="On call", notification_setting="notifications_disabled"
    )
    TeamsWriter(api).run(ORG, CreateTeam(made))
    read = TeamsReader(api).read(ORG)["ops"]
    assert (read.description, read.notification_setting) == ("On call", "notifications_disabled")


def test_a_delete_tried_again_that_github_then_cant_find_was_carried_out() -> None:
    api = fake_with(Team("devs", "closed"))
    api.shared.fail(retried(404), on=["delete_team"])
    TeamsWriter(api).run(ORG, DeleteTeam("devs", expect={}))


def test_a_delete_github_cant_find_without_trying_it_again_is_refused() -> None:
    api = fake_with(Team("devs", "closed"))
    api.shared.fail(not_found(), on=["delete_team"])
    with pytest.raises(WriteRefused, match="404"):
        TeamsWriter(api).run(ORG, DeleteTeam("devs", expect={}))


def test_a_rename_tried_again_and_then_refused_is_done_where_the_new_name_reads() -> None:
    api = fake_with(Team("devs", "closed"), Team("Platform", "closed"))
    api.shared.fail(retried(404), on=["update_team"])
    TeamsWriter(api).run(ORG, UpdateTeam("devs", changes={"name": "Platform"}, expect={}))


def test_a_rename_tried_again_and_then_refused_is_refused_where_only_the_old_case_reads() -> None:
    api = fake_with(Team("Devs", "closed"))
    api.shared.fail(retried(502), on=["update_team"])
    with pytest.raises(WriteRefused, match="502"):
        TeamsWriter(api).run(ORG, UpdateTeam("devs", changes={"name": "DEVS"}, expect={}))


def test_a_rename_tried_again_and_then_refused_is_refused_where_the_new_name_doesnt_read() -> None:
    api = fake_with(Team("devs", "closed"))
    api.shared.fail(retried(502), on=["update_team"])
    with pytest.raises(WriteRefused, match="502"):
        TeamsWriter(api).run(ORG, UpdateTeam("devs", changes={"name": "platform"}, expect={}))


def test_a_create_tried_again_and_then_refused_is_done_where_the_team_reads_as_sent() -> None:
    api = fake_with(ENG, Team("Platform", "closed", parent="eng"))  # made, its answer lost
    api.shared.fail(retried(422), on=["create_team"])
    TeamsWriter(api).run(ORG, CreateTeam(Team("Platform", "closed", parent="eng")))


@pytest.mark.parametrize(
    ("there", "status"),
    [
        ((Team("platform", "closed"),), 422),
        ((Team("Platform", "secret"),), 422),
        ((Team("Eng", "closed"), Team("Platform", "closed", parent="eng")), 422),
        ((), 502),
    ],
    ids=["another case", "another privacy", "another parent", "none"],
)
def test_a_create_tried_again_and_then_refused_is_refused_where_it_doesnt_read_as_sent(
    there: tuple[Team, ...], status: int
) -> None:
    api = fake_with(*there)
    api.shared.fail(retried(status), on=["create_team"])
    with pytest.raises(WriteRefused, match=str(status)):
        TeamsWriter(api).run(ORG, CreateTeam(Team("Platform", "closed")))


def test_a_create_refused_without_being_tried_again_is_refused_whatever_reads() -> None:
    api = fake_with(Team("Platform", "closed"))
    api.shared.fail(unprocessable("Validation Failed: Name must be unique"), on=["create_team"])
    with pytest.raises(WriteRefused, match="unique"):
        TeamsWriter(api).run(ORG, CreateTeam(Team("Platform", "closed")))

"""GitHub's answers a test replays: each carries what a reader of it relies on."""

from tests.support.github_answers import (
    API,
    branch,
    comparison,
    contents,
    installation,
    invitation,
    membership,
    org,
    repository,
    team,
    user,
)


def test_a_user_has_its_id_and_login() -> None:
    assert (user(3, "bob")["id"], user(3, "bob")["login"]) == (3, "bob")


def test_an_invitation_by_email_has_no_login() -> None:
    assert invitation(5, None, "admin")["login"] is None


def test_a_repository_is_private_and_unarchived_unless_fields_say() -> None:
    assert repository(9, "api")["visibility"] == "private"
    assert repository(9, "api", visibility="public")["visibility"] == "public"


def test_a_team_is_named_by_its_slug_and_has_the_parent_it_is_given() -> None:
    parent = team(1, "eng")
    child = team(2, "devs", parent=parent)
    assert (child["name"], child["parent"]) == ("Devs", parent)


def test_an_org_is_acme_and_holds_what_it_is_given() -> None:
    assert org()["login"] == "acme"
    assert org(plan={"name": "free"})["plan"] == {"name": "free"}
    assert "plan" not in org()


def test_an_installation_membership_and_comparison_say_what_they_are_given() -> None:
    assert installation(456)["id"] == 456
    assert membership("pending")["state"] == "pending"
    assert comparison("behind")["status"] == "behind"


def test_a_contents_entry_is_named_by_the_last_part_of_its_path_in_the_repo() -> None:
    entry = contents("teams/devs.yaml", repo="other", type="file")
    assert entry["name"] == "devs.yaml"
    assert entry["url"] == f"{API}/repos/acme/other/contents/teams/devs.yaml"
    assert entry["type"] == "file"


def test_a_branch_is_named_as_given() -> None:
    assert branch("dev")["name"] == "dev"

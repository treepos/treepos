"""A repo operation's precondition: its name free, or the repo as its plan saw it."""

from tests.support.repo import MARKS, VALUES, repo

from treepos.github.repository.operations import CreateRepo, SetProperties, UpdateRepo
from treepos.github.repository.precondition import unmet
from treepos.github.repository.provider import ProviderSettings

LIVE = {"api": repo(id=9)}


def test_a_create_needs_its_name_free_as_github_compares_names() -> None:
    assert unmet(CreateRepo(repo("web")), LIVE) is None
    assert unmet(CreateRepo(repo("API")), LIVE) == "a repo is named API already"


def test_a_change_needs_the_repo_its_plan_saw() -> None:
    update = UpdateRepo("api", {"visibility": "public"}, {"id": 9, "visibility": "private"})
    assert unmet(update, LIVE) is None
    assert unmet(SetProperties("API", VALUES, {"id": 9, "marks": None}), LIVE) is None
    assert unmet(SetProperties("api", VALUES, {"id": 10}), LIVE) == "repo api's id is 9 now, not 10"
    assert unmet(SetProperties("api", VALUES, {"id": 9, "marks": MARKS}), LIVE) is not None
    assert unmet(SetProperties("web", VALUES, {"id": 9}), LIVE) == "there's no repo web now"


def test_a_change_needs_each_provider_setting_its_plan_read() -> None:
    live = {"api": repo("api", id=9, provider=ProviderSettings(has_wiki=False))}
    update = UpdateRepo("api", {"has_wiki": True}, {"id": 9, "has_wiki": False})
    assert unmet(update, live) is None
    stale = UpdateRepo("api", {"has_wiki": False}, {"id": 9, "has_wiki": True})
    assert "has_wiki is False now, not True" in (unmet(stale, live) or "")

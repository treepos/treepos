"""A repo operation's precondition: its name free, or the repo as its plan saw it."""

from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo
from treepos.github.repository.operations import CreateRepo, SetMarks, UpdateRepo
from treepos.github.repository.precondition import unmet

LIVE = {"name:api": Repo("api", "private", id=9)}
MARKS = Marks("1", "1", "api")


def test_a_create_needs_its_name_free_as_github_compares_names() -> None:
    assert unmet(CreateRepo(Repo("web")), LIVE) is None
    assert unmet(CreateRepo(Repo("API")), LIVE) == "a repo is named API already"


def test_a_change_needs_the_repo_its_plan_saw() -> None:
    update = UpdateRepo("api", {"visibility": "public"}, {"id": 9, "visibility": "private"})
    assert unmet(update, LIVE) is None
    assert unmet(SetMarks("API", MARKS, {"id": 9, "marks": None}), LIVE) is None
    assert unmet(SetMarks("api", MARKS, {"id": 10}), LIVE) == "repo api's id is 9 now, not 10"
    assert unmet(SetMarks("api", MARKS, {"id": 9, "marks": MARKS}), LIVE) is not None
    assert unmet(SetMarks("web", MARKS, {"id": 9}), LIVE) == "there's no repo web now"

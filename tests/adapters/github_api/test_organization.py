"""The org over GitHub's API: read with its plan and settings, a failed read a `ReadError`, and
changed by GitHub's org update, a refused write a `WriteRefused`."""

from collections.abc import Mapping

import pytest

from treepos.adapters.github_api.api import ApiError, OrgData
from treepos.adapters.github_api.organization import OrgReader, OrgWriter
from treepos.github.organization.model import ADDRESS
from treepos.github.organization.operations import UpdateOrg
from treepos.ports.github import ReadError, WriteRefused


class Answers:
    def __init__(
        self,
        plan: str | None = None,
        settings: Mapping[str, object] | None = None,
        *,
        fails: bool = False,
    ) -> None:
        self._plan, self._settings, self._fails = plan, dict(settings or {}), fails
        self.updates: list[tuple[str, dict[str, object]]] = []

    def org(self, org: str) -> OrgData:
        if self._fails:
            raise ApiError("GitHub answered 502", status=502)
        return OrgData(self._plan, self._settings)

    def update_org(self, org: str, changes: Mapping[str, object]) -> None:
        if self._fails:
            raise ApiError("GitHub answered 422", status=422)
        self.updates.append((org, dict(changes)))


def test_the_org_is_read_with_its_plan_or_none_where_it_cant_be_seen() -> None:
    assert OrgReader(Answers("free")).read("acme")[ADDRESS].plan == "free"
    assert OrgReader(Answers()).read("acme")[ADDRESS].plan is None


def test_the_org_is_read_with_its_settings_an_empty_text_as_empty() -> None:
    answer = {
        "default_repository_permission": "read",
        "blog": None,
        "has_repository_projects": True,
    }
    org = OrgReader(Answers("free", answer)).read("acme")[ADDRESS]
    assert (org.default_repository_permission, org.provider.blog) == ("read", "")
    assert org.provider.has_repository_projects is True


@pytest.mark.parametrize(
    ("answers", "says"),
    [
        (Answers(fails=True), "acme can't be read: GitHub answered 502"),
        (
            Answers("free", {"default_repository_permission": "maintain"}),
            "acme's default_repository_permission can't be read",
        ),
    ],
)
def test_an_org_that_cant_be_read_is_a_read_error_saying_why(answers: Answers, says: str) -> None:
    with pytest.raises(ReadError, match=says):
        OrgReader(answers).read("acme")


def test_a_change_is_sent_as_github_takes_it_and_a_refusal_is_a_write_refused() -> None:
    answers = Answers()
    OrgWriter(answers).run("acme", UpdateOrg({"blog": "https://acme.test"}, {}))
    assert answers.updates == [("acme", {"blog": "https://acme.test"})]
    with pytest.raises(WriteRefused, match="422"):
        OrgWriter(Answers(fails=True)).run("acme", UpdateOrg({"blog": ""}, {}))

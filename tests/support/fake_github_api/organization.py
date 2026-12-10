"""The fake of GitHub's org endpoints, over the in-memory GitHub's org writer. It owns:

- The org's own settings as GitHub answers them: a profile setting, which anyone may see, left out
  when it's empty, but its description, which is null, as a sandbox run found.
- The org's update changing who may create private repos before public, and refusing to let
  members create only private ones, which it does below GitHub Enterprise Cloud, the only plans the
  fake's orgs are on.
"""

from collections.abc import Mapping

from tests.support.api_errors import unprocessable
from tests.support.fake_github_api.shared import SharedFake
from treepos.adapters.github_api.api.organization import OrgData
from treepos.adapters.memory_github.organization import OrgWriter
from treepos.github.organization.operations import UpdateOrg
from treepos.github.organization.settings import CREATES, CREATES_PRIVATE, CREATES_PUBLIC

PRIVATE_ONLY = "Private-only repository creation policy is not allowed for this organization."


class FakeOrgApi:
    def __init__(self, shared: SharedFake) -> None:
        self.shared = shared

    def org(self, org: str) -> OrgData:
        self.shared.call("org", org)
        self.shared.known(org)
        return OrgData(self.shared.github.plan(org), _answered(self.shared.github.settings(org)))

    def update_org(self, org: str, changes: Mapping[str, object]) -> None:
        self.shared.call_writing("update_org", org, dict(changes))
        self.shared.known(org)
        creating = self._creating(org, changes)
        self.shared.write(
            lambda: OrgWriter(self.shared.github).run(org, UpdateOrg({**creating, **changes}, {}))
        )

    def _creating(self, org: str, changes: Mapping[str, object]) -> dict[str, object]:
        """Whether members may create repos at all, where `changes` say which they may: private
        first, then public, refusing to leave private alone in between."""
        may = dict(self.shared.github.settings(org))
        for each in (CREATES_PRIVATE, CREATES_PUBLIC):
            if each not in changes:
                continue
            may[each] = changes[each]
            if may[CREATES_PRIVATE] and not may[CREATES_PUBLIC]:
                raise unprocessable(PRIVATE_ONLY)
        if not {CREATES_PRIVATE, CREATES_PUBLIC} & set(changes):
            return {}
        return {CREATES: bool(may[CREATES_PRIVATE] or may[CREATES_PUBLIC])}


# The org's settings GitHub leaves out of its answer when they're empty, as the sandbox's showed.
LEFT_OUT_EMPTY = ("name", "company", "email", "blog", "location", "twitter_username")


def _answered(settings: Mapping[str, object]) -> dict[str, object]:
    """An org's settings as GitHub answers them: an empty profile setting left out, but the
    description, which is null."""
    empty = {name for name in (*LEFT_OUT_EMPTY, "description") if not settings.get(name)}
    shown = {name: v for name, v in settings.items() if name not in empty}
    return shown | ({"description": None} if "description" in empty else {})

"""The org's own settings and plan, read and changed: the org protocol over githubkit."""

from collections.abc import Mapping
from typing import Any, cast

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.organization import OrgData
from treepos.adapters.github_api.githubkit_api.answers import field
from treepos.adapters.github_api.githubkit_api.transport import Transport
from treepos.github.organization.settings import SETTINGS


class OrgClient:
    """Fills `OrgApi`."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def org(self, org: str) -> OrgData:
        answer = cast(object, self._t.call(lambda: self._t.rest.orgs.get(org).json()))
        if not isinstance(answer, dict):
            raise ApiError(f"GitHub's answer for {org} isn't an org")
        found = cast(dict[str, object], answer)
        settings = {k: v for k, v in found.items() if k in SETTINGS}
        plan = found.get("plan")
        if plan is None:  # GitHub shows an org's plan only to an account that may see it
            return OrgData(None, settings)
        name = field(plan, "name")
        if not isinstance(name, str):
            raise ApiError(f"GitHub's answer for {org} names a plan without its name")
        return OrgData(name, settings)

    def update_org(self, org: str, changes: Mapping[str, object]) -> None:
        body = dict(changes)
        self._t.send(lambda: self._t.rest.orgs.update(org, data=cast(Any, body)))

"""The org's plan over GitHub's API, from the org's own read: none where the account can't see
it, and a `ReadError` where it can't be read. An App's installation sees it only with the
Organization plan permission, read, as GitHub's docs for the read say; they don't say what a
fine-grained token needs."""

from treepos.adapters.github_api.api import ApiError, PlanApi
from treepos.ports.github import ReadError


class PlanReader:
    def __init__(self, api: PlanApi) -> None:
        self._api = api

    def plan(self, org: str) -> str | None:
        try:
            return self._api.plan(org)
        except ApiError as error:
            raise ReadError(f"{org}'s plan can't be read: {error}") from error

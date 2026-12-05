"""The org over GitHub's API, from the org's own read: its plan, none where the account can't see
it, and a `ReadError` where it can't be read. An App's installation sees the plan only with the
Organization plan permission, read, as GitHub's docs for the read say; they don't say what a
fine-grained token needs. No org setting is written yet, so its writer runs nothing."""

from collections.abc import Mapping
from typing import assert_never

from treepos.adapters.github_api.api import ApiError, PlanApi
from treepos.github.organization.model import ADDRESS, Org
from treepos.github.organization.operations import OrgOperation
from treepos.ports.github import ReadError


class OrgReader:
    def __init__(self, api: PlanApi) -> None:
        self._api = api

    def read(self, org: str) -> Mapping[str, Org]:
        try:
            return {ADDRESS: Org(plan=self._api.plan(org))}
        except ApiError as error:
            raise ReadError(f"{org} can't be read: {error}") from error


class OrgWriter:
    def run(self, org: str, operation: OrgOperation) -> None:
        assert_never(operation)

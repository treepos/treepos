"""The org over GitHub's API: read from the org's own read, its plan none where the account can't
see it, and changed by GitHub's org update, or by two where one can't make the change (`_updates`).
An App's installation sees the plan only with the Organization plan permission, read, as GitHub's
docs for the read say; they don't say what a fine-grained token needs. A read that fails, or answers
a value the org can't hold, is a `ReadError`; an update GitHub refuses, a `WriteRefused`."""

from collections.abc import Mapping

from pydantic import ValidationError

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.organization import OrgApi
from treepos.github.organization.model import ADDRESS, Org
from treepos.github.organization.operations import OrgOperation
from treepos.github.organization.settings import (
    CREATES,
    CREATES_PRIVATE,
    CREATES_PUBLIC,
    org_as_read,
)
from treepos.ports.github import ReadError, WriteRefused


class OrgReader:
    def __init__(self, api: OrgApi) -> None:
        self._api = api

    def read(self, org: str) -> Mapping[str, Org]:
        try:
            answer = self._api.org(org)
            return {ADDRESS: org_as_read(answer.plan, answer.settings)}
        except ApiError as error:
            raise ReadError(f"{org} can't be read: {error}") from error
        except ValidationError as error:
            first = error.errors()[0]
            setting = ".".join(str(part) for part in first["loc"])
            raise ReadError(f"{org}'s {setting} can't be read: {first['msg']}") from error


class OrgWriter:
    def __init__(self, api: OrgApi) -> None:
        self._api = api

    def run(self, org: str, operation: OrgOperation) -> None:
        try:
            for changes in _updates(operation.changes):
                self._api.update_org(org, changes)
        except ApiError as error:
            raise WriteRefused(str(error)) from error


def _updates(changes: Mapping[str, object]) -> tuple[Mapping[str, object], ...]:
    """`changes` as the updates GitHub takes. An update letting members create both private and
    public repos is refused where they could create neither, as a sandbox run found: GitHub turns
    private on first, and refuses private alone below Enterprise Cloud
    (https://github.com/integrations/terraform-provider-github/issues/3723). So public is turned on
    first, then private; whether members may create repos at all follows from the two."""
    if not (changes.get(CREATES_PUBLIC) is True and changes.get(CREATES_PRIVATE) is True):
        return (changes,)
    first = {k: v for k, v in changes.items() if k not in (CREATES, CREATES_PRIVATE)}
    return first, {CREATES_PRIVATE: True}

"""What every sandbox test shares: the org and token it runs with, the marks that skip it where
they're unset, a client that refuses an org not named as a sandbox, waiting for GitHub to finish
what a write set off, with a contract's `settled` for the sandbox (`SettlesInSandbox`), telling a
write GitHub refused from one it took, and giving the org no repos or teams, only the custom
properties a test wants, or a new org's settings.

A sandbox test deletes what it finds in the org, so it refuses an org without `sandbox` in its
name, which a mistyped name of a real org won't have.
"""

import os
import time
from collections.abc import Callable, Iterable, Mapping
from functools import partial
from typing import Any

import pytest
from githubkit import GitHub
from githubkit.exception import RequestFailed

from tests.support.rate_limits import STOP, StoppingAtLimits
from treepos.adapters.github_api.api.errors import NOT_FOUND, ApiError
from treepos.adapters.github_api.api.organization import OrgData
from treepos.adapters.github_api.api.teams import TeamData
from treepos.adapters.github_api.githubkit_api.clients import client
from treepos.adapters.github_api.githubkit_api.mark_properties import MarkPropertiesClient
from treepos.adapters.github_api.githubkit_api.organization import OrgClient
from treepos.adapters.github_api.githubkit_api.repos import ReposClient
from treepos.adapters.github_api.githubkit_api.teams import TeamsClient
from treepos.adapters.github_api.githubkit_api.transport import Transport
from treepos.adapters.github_api.organization import OrgReader, OrgWriter
from treepos.adapters.memory_github.store import NEW_ORG
from treepos.github.mark_properties.model import Definition
from treepos.github.organization.diff import diff
from treepos.github.organization.model import ADDRESS
from treepos.github.organization.operations import OrgOperation
from treepos.github.organization.provider import PRIVATE
from treepos.github.organization.settings import org_as_read
from treepos.ports.github import ReadError, WriteRefused

ORG = os.environ.get("TREEPOS_SANDBOX_ORG")
TOKEN = os.environ.get("TREEPOS_SANDBOX_TOKEN")
# Seconds GitHub is given to finish what a write set off, which can take minutes: a team's creator
# shows as a member before it shows as the maintainer.
SETTLES_WITHIN = 180

MARKS = [
    pytest.mark.sandbox,
    pytest.mark.skipif(not (ORG and TOKEN), reason="no sandbox org: set TREEPOS_SANDBOX_*"),
]


def sandbox() -> tuple[Transport, GitHub[Any]]:
    """The adapter's transport over the sandbox, with a retry policy of its own as a run has, and a
    client for what only a test does, which tries nothing again but a rate limit, as a test does its
    own waiting; each stopping the run at a rate limit (`rate_limits.py`)."""
    refuse_unless_sandbox(ORG or "unset")
    token = TOKEN or ""
    test_client = client(token, retrying=StoppingAtLimits(schedule=()))
    return Transport(client(token, retrying=StoppingAtLimits())), test_client


def refuse_unless_sandbox(org: str) -> None:
    """Stop before deleting anything in an org not named as a sandbox: each helper that deletes
    asks, whatever org it's given."""
    assert "sandbox" in org.lower(), f"{org} isn't named as a sandbox: refusing"


BUSY = (409, 422)  # what GitHub answers a write to a repo another operation is still changing
FAILING = tuple(range(500, 600))  # what it answers when the fault is its own, which passes


def once_settled(write: Callable[[], None], *, busy: tuple[int, ...] = BUSY) -> None:
    """`write`, tried again while GitHub answers that what it changes is busy, as it does moments
    after a repo is made ("A previous repository operation is still in progress"), or renamed or
    archived before it's deleted, or while an org update is still being made, or any other status
    in `busy`, until `SETTLES_WITHIN` has passed."""
    deadline, pause = time.monotonic() + SETTLES_WITHIN, 1.0
    while True:
        try:
            write()
            return
        except ApiError as error:
            if error.status not in busy or time.monotonic() > deadline:
                raise
        pause = _waited(pause)


INVALID = (400, 422)  # what GitHub answers a value it won't take


def refused(write: Callable[[], None]) -> bool:
    """Whether GitHub refused `write`, a writer's, as it refuses a value it won't take (`INVALID`);
    false where it took it. Any other failure is raised: another status, such as a token that may
    not write, an answer that never came, or a refusal of a write tried again, which GitHub may
    have made the first time, shows nothing of what GitHub takes."""
    try:
        write()
    except WriteRefused as error:
        cause = error.__cause__
        if not (isinstance(cause, ApiError) and cause.status in INVALID and not cause.retried):
            raise
        return True
    return False


def eventually[T](read: Callable[[], T], holds: Callable[[T], bool]) -> T:
    """`read` again until what it gives holds, or `SETTLES_WITHIN` has passed."""
    deadline, pause = time.monotonic() + SETTLES_WITHIN, 1.0
    while not holds(found := read()) and time.monotonic() < deadline:
        pause = _waited(pause)
    return found


def _waited(pause: float) -> float:
    """Wait `pause` seconds, and the next pause, half as long again, up to 10 seconds: quick while
    GitHub is, sparing while it isn't. Never once the run has stopped at a rate limit."""
    STOP.refuse_if_stopped()
    time.sleep(pause)
    return min(pause * 1.5, 10.0)


def clear_repos(transport: Transport, github: GitHub[Any], org: str) -> None:
    """Every repo in `org` deleted, and waited for until none is listed; none once the run has
    stopped at a rate limit (`rate_limits.py`)."""
    refuse_unless_sandbox(org)
    if STOP.stopped:
        return
    api = ReposClient(transport)
    for repo in api.repos(org):
        try:
            once_settled(partial(_delete, github, org, repo.name), busy=(*BUSY, *FAILING))
        except ApiError as error:
            raise AssertionError(f"repo {repo.name} in {org} can't be deleted: {error}") from error
    if eventually(lambda: api.repos(org), lambda left: not left):
        raise AssertionError(f"{org}'s repos are still listed {SETTLES_WITHIN}s after deletion")


def _delete(github: GitHub[Any], org: str, name: str) -> None:
    """A repo deleted, or gone already, as after a 5xx to a delete GitHub made; githubkit's other
    failures as the adapter's, the status kept."""
    try:
        github.rest.repos.delete(org, name)
    except RequestFailed as failed:
        status = failed.response.status_code
        if status == NOT_FOUND:
            return
        raise ApiError(
            f"GitHub answered {status}: {failed.response.text}", status=status
        ) from failed


def clear_teams(api: TeamsClient, org: str) -> None:
    """Every team in `org` deleted, as GitHub lists them, so an org the reader refuses, such as two
    teams treepos would know as one, is cleared too: children first, since GitHub may still be
    deleting a parent's children after it answers, and then waited for until none is listed; none
    once the run has stopped at a rate limit (`rate_limits.py`)."""
    refuse_unless_sandbox(org)
    if STOP.stopped:
        return
    teams = api.teams(org)
    names = {team.name: team for team in teams}
    depth = {team.slug: _depth(team, names) for team in teams}
    for team in sorted(teams, key=lambda team: depth[team.slug], reverse=True):
        try:
            api.delete_team(org, team.slug)
        except ApiError as error:
            if error.status != 404:  # anything but one already gone with its parent
                raise
    if eventually(lambda: api.teams(org), lambda left: not left):
        raise AssertionError(f"{org}'s teams are still listed {SETTLES_WITHIN}s after deletion")


def _depth(team: TeamData, names: dict[str, TeamData]) -> int:
    seen: set[str] = set()
    while team.parent is not None and team.parent in names and team.name not in seen:
        seen.add(team.name)
        team = names[team.parent]
    return len(seen)


class SettlesInSandbox:
    """A contract's `settled` (`tests/contracts/settling.py`) for the sandbox: the check again,
    while it fails, until it holds or `SETTLES_WITHIN` has passed, when its failure is raised. A
    read error is tried again too, as a write half shown can read as one (some mark properties
    defined, the rest not yet)."""

    def settled(self, check: Callable[[], None]) -> None:
        deadline, pause = time.monotonic() + SETTLES_WITHIN, 1.0
        while True:
            try:
                check()
                return
            except AssertionError, LookupError, ReadError, pytest.fail.Exception:
                if time.monotonic() > deadline:
                    raise
            pause = _waited(pause)


def define_only(
    transport: Transport, github: GitHub[Any], org: str, definitions: Iterable[Definition]
) -> None:
    """The org defining exactly these custom properties. Its repos go first, as a repo can hold a
    property up (`_undefine`)."""
    refuse_unless_sandbox(org)
    clear_repos(transport, github, org)
    api = MarkPropertiesClient(transport)
    wanted = tuple(sorted(definitions, key=lambda d: d.name))
    for each in api.property_definitions(org):
        if each.name not in {d.name for d in wanted}:
            _undefine(api, github, org, each.name)
    if wanted:
        api.define_properties(org, wanted)


def _undefine(api: MarkPropertiesClient, github: GitHub[Any], org: str, name: str) -> None:
    """A custom property no longer defined. GitHub can answer 500 while a repo holds the property
    up, and take it away once the repo is gone, with no second delete, and go on answering 500 for
    minutes meanwhile, as sandbox runs found; so the org's list is read after each delete, and
    until it's gone from there, the delete is made again, taking a 5xx or 404 in stride."""

    def gone() -> bool:
        try:
            github.rest.orgs.custom_properties_for_repos_delete_organization_definition(org, name)
        except RequestFailed as failed:
            if failed.response.status_code != 404 and failed.response.status_code < 500:
                raise
        try:
            return name not in {d.name for d in api.property_definitions(org)}
        except ApiError as error:
            if error.status is None or error.status < 500:
                raise
            return False

    if not eventually(gone, bool):
        raise AssertionError(f"{org}'s property {name} is still defined {SETTLES_WITHIN}s on")


def settings_as_new(api: OrgClient, org: str) -> None:
    """The org with GitHub's settings for a new one, but for its billing email, which is a
    person's, whatever a test or a run cut short left there."""
    refuse_unless_sandbox(org)
    new = org_as_read(None, {k: v for k, v in NEW_ORG.items() if k not in PRIVATE})
    reader, writer = OrgReader(api), OrgWriter(OrgUpdatesSettling(api))

    def differences() -> tuple[OrgOperation, ...]:
        return diff(new, reader.read(org)[ADDRESS])

    for operation in differences():
        writer.run(org, operation)
    if left := eventually(differences, lambda left: not left):
        raise AssertionError(f"{org}'s settings never showed as a new org's: {left}")


class OrgUpdatesSettling:
    """The adapter's client, an org update tried again while GitHub answers that another is still
    being made (409), as the tests make several in a row; a refusal (422) is never tried again."""

    def __init__(self, api: OrgClient) -> None:
        self._api = api

    def org(self, org: str) -> OrgData:
        return self._api.org(org)

    def update_org(self, org: str, changes: Mapping[str, object]) -> None:
        once_settled(partial(self._api.update_org, org, changes), busy=(409,))

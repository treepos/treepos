"""What every sandbox test shares: the org and token it runs with, the marks that skip it where
they're unset, a client that refuses an org not named as a sandbox, waiting for GitHub to finish
what a write set off, with a contract's `settled` for the sandbox (`SettlesInSandbox`), and
clearing the org's repos.

A sandbox test deletes what it finds in the org, so it refuses an org without `sandbox` in its
name, which a mistyped name of a real org won't have.
"""

import os
import time
from collections.abc import Callable
from functools import partial
from typing import Any

import pytest
from githubkit import GitHub
from githubkit.exception import RequestFailed

from treepos.adapters.github_api.api.errors import NOT_FOUND, ApiError
from treepos.adapters.github_api.githubkit_api.clients import client
from treepos.adapters.github_api.githubkit_api.repos import ReposClient
from treepos.adapters.github_api.githubkit_api.transport import Transport
from treepos.adapters.github_api.retrying import Retrying
from treepos.ports.github import ReadError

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
    client for what only a test does, which tries nothing again, as a test does its own waiting."""
    refuse_unless_sandbox(ORG or "unset")
    token = TOKEN or ""
    return Transport(client(token)), client(token, retrying=Retrying(schedule=()))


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


def eventually[T](read: Callable[[], T], holds: Callable[[T], bool]) -> T:
    """`read` again until what it gives holds, or `SETTLES_WITHIN` has passed."""
    deadline, pause = time.monotonic() + SETTLES_WITHIN, 1.0
    while not holds(found := read()) and time.monotonic() < deadline:
        pause = _waited(pause)
    return found


def _waited(pause: float) -> float:
    """Wait `pause` seconds, and the next pause, half as long again, up to 10 seconds: quick while
    GitHub is, sparing while it isn't."""
    time.sleep(pause)
    return min(pause * 1.5, 10.0)


def clear_repos(transport: Transport, github: GitHub[Any], org: str) -> None:
    """Every repo in `org` deleted, and waited for until none is listed."""
    refuse_unless_sandbox(org)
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

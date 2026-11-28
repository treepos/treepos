"""What every sandbox test shares: the org and token it runs with, the marks that skip it where
they're unset, a client that refuses an org not named as a sandbox, and waiting for GitHub to
finish what a write set off.

A sandbox test deletes what it finds in the org, so it refuses an org without `sandbox` in its
name, which a mistyped name of a real org won't have.
"""

import os
import time
from collections.abc import Callable
from typing import Any

import pytest
from githubkit import GitHub

from treepos.adapters.github_api.githubkit_api import GithubkitApi, client

ORG = os.environ.get("TREEPOS_SANDBOX_ORG")
TOKEN = os.environ.get("TREEPOS_SANDBOX_TOKEN")
SETTLES_WITHIN = 30  # seconds GitHub is given to finish what a write set off

MARKS = [
    pytest.mark.sandbox,
    pytest.mark.skipif(not (ORG and TOKEN), reason="no sandbox org: set TREEPOS_SANDBOX_*"),
]


def sandbox() -> tuple[GithubkitApi, GitHub[Any]]:
    """The adapter's client over the sandbox, and githubkit's own, for what only a test does."""
    refuse_unless_sandbox(ORG or "unset")
    github = client(TOKEN or "")
    return GithubkitApi(github), github


def refuse_unless_sandbox(org: str) -> None:
    """Stop before deleting anything in an org not named as a sandbox: each helper that deletes
    asks, whatever org it's given."""
    assert "sandbox" in org.lower(), f"{org} isn't named as a sandbox: refusing"


def eventually[T](read: Callable[[], T], holds: Callable[[T], bool]) -> T:
    """`read` again until what it gives holds, or `SETTLES_WITHIN` has passed."""
    deadline = time.monotonic() + SETTLES_WITHIN
    while not holds(found := read()) and time.monotonic() < deadline:
        time.sleep(1)
    return found

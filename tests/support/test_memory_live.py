"""Live state that's the in-memory GitHub, signed in as an account."""

from pathlib import Path

import pytest

from tests.support.memory_live import signed_in_as
from tests.support.repo import RUN
from treepos.adapters.github_api.api.account import Account
from treepos.adapters.host.secrets import HostSecrets
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.adapters.memory_source import MemorySource
from treepos.core.files import Branch, Checkout, FileAt
from treepos.pipeline.live import LiveGitHub, LiveStateFile
from treepos.pipeline.runner_folder import RunnerFolder

FOLDER = RunnerFolder(Path("repo"), FileAt("repo", Checkout(), ".treepos/runner.yaml"))
BOT = Account(99, "treepos-bot")


def test_signing_in_makes_the_account_the_creator_of_what_the_github_makes() -> None:
    github = MemoryGitHub(orgs=["acme"])
    signed_in_as(github, BOT)
    assert github.creator == BOT.id
    signed_in_as(github, Account(98, "someone-else"))
    assert github.creator == 98


def test_live_github_opens_as_the_account_with_no_snapshot_or_preview() -> None:
    services = signed_in_as(MemoryGitHub(orgs=["acme"]), BOT)
    live = services.open_live(LiveGitHub("runner"), folder=FOLDER, secrets=HostSecrets())
    assert (live.account, live.snapshot, live.preview) == (BOT, None, ())
    assert {"team", "organization"} <= set(live.read(RUN))


def test_only_live_github_is_opened() -> None:
    services = signed_in_as(MemoryGitHub(orgs=["acme"]), BOT)
    with pytest.raises(AssertionError, match="only live GitHub is opened as treepos-bot"):
        services.open_live(LiveStateFile(Path("github.yaml")), folder=FOLDER, secrets=HostSecrets())


def test_other_repos_are_read_from_the_source_given() -> None:
    elsewhere = MemorySource({"acme/platform": {Branch("main"): {"a.yaml": "kind: team\n"}}})
    services = signed_in_as(MemoryGitHub(orgs=["acme"]), BOT, elsewhere=elsewhere)
    live = services.open_live(LiveGitHub("runner"), folder=FOLDER, secrets=HostSecrets())
    assert live.source is not None
    assert live.source.read(FileAt("acme/platform", Branch("main"), "a.yaml")) == "kind: team\n"
    assert (
        signed_in_as(MemoryGitHub(orgs=[]), BOT)
        .open_live(LiveGitHub("runner"), folder=FOLDER, secrets=HostSecrets())
        .source
        is None
    )

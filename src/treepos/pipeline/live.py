"""Where a run reads live state: a live-state file, or live GitHub through a credential.

A live-state file is the in-memory GitHub's, and its snapshot is the file's digest. Live GitHub is
read through the GitHub adapter, signed in with the runner object's credential, or with the token
a raw token's form names, which makes the result a preview. The adapter reads each type the
catalogue holds: a type it had no reader for would be no part of the snapshot, so nothing would be
planned for it. Live GitHub is read as the account signed in as, which comes with it, and written,
by apply only, through the same adapter, signed in with the runner object's credential, never a
raw token. A snapshot of live GitHub comes with its digest.

The runner repo's ID is the tree's identity, which every read of repos needs: a live-state file
names its runner repo itself, and live GitHub is told it by ID, or by owner and name, looked up
once. A name GitHub doesn't find, or one given with a live-state file, stops the run.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from treepos.adapters.github_api.api import Account, ApiError
from treepos.adapters.github_api.githubkit_api import GithubkitApi, client
from treepos.adapters.github_api.mark_properties import MarkPropertiesReader, MarkPropertiesWriter
from treepos.adapters.github_api.org_members import OrgMembersReader, OrgMembersWriter
from treepos.adapters.github_api.repos import ReposReader, ReposWriter
from treepos.adapters.github_api.team_members import TeamMembersReader, TeamMembersWriter
from treepos.adapters.github_api.teams import TeamsReader, TeamsWriter
from treepos.framework.built import Built
from treepos.github.mark_properties.type_name import TYPE_NAME as MARK_PROPERTIES
from treepos.github.org_member.type_name import TYPE_NAME as ORG_MEMBER
from treepos.github.repository.model import Placing
from treepos.github.repository.type_name import TYPE_NAME as REPOSITORY
from treepos.github.team.type_name import TYPE_NAME as TEAM
from treepos.github.team_member.type_name import TYPE_NAME as TEAM_MEMBER
from treepos.pipeline import credential, memory_github
from treepos.pipeline.credential import read_token
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.preview import RAW_TOKEN
from treepos.pipeline.runner_repo import RunnerRepo
from treepos.pipeline.runner_repo_ref import RunnerRepoId, RunnerRepoName, RunnerRepoRef
from treepos.pipeline.sign_in.runner_credential import signed_in
from treepos.ports.github import Reader, Writer


@dataclass(frozen=True)
class LiveStateFile:
    path: Path


@dataclass(frozen=True)
class LiveGitHub:
    credential: str  # its form, such as env:GITHUB_TOKEN, or runner; never the token


type LiveSource = LiveStateFile | LiveGitHub


NAMED_IN_FILE = "a live-state file names its runner repo, so it isn't given apart"


def _always(org: str) -> bool:
    return True


def _none_to_write() -> Mapping[str, Writer[Any]]:
    raise BootstrapError("live state read with a raw token is never written to")


@dataclass(frozen=True)
class Live:
    read: Callable[[Placing | None], Mapping[str, Reader[Any]]]  # its readers, for a tree
    snapshot: str | None  # the live state's digest, where one is taken
    preview: tuple[str, ...]  # the reasons reading it makes a result a preview
    account: Account | None = None  # the account it's read as, where it's read as one
    runner_repo: int | None = None  # the runner repo's ID, where it's named
    # Whether an org's repos are there to read, which needs the runner repo: live GitHub's always
    # are, as its runner repo is one.
    has_repos: Callable[[str], bool] = _always
    # Its writers, which only apply asks for, and only with the runner object's credential.
    write: Callable[[], Mapping[str, Writer[Any]]] = _none_to_write


def open_live(
    source: LiveSource,
    *,
    repo: RunnerRepo,
    runner: Built | None = None,
    runner_repo: RunnerRepoRef | None = None,
) -> Live:
    """Readers of `source`'s live state; a `BootstrapError` if it can't be read at all. `runner`
    is the runner object, whose credential the form `runner` signs in with, and `runner_repo`
    names the runner repo to live GitHub."""
    match source:
        case LiveStateFile(path=path):
            if runner_repo is not None:
                raise BootstrapError(NAMED_IN_FILE)
            state = memory_github.from_live_state(path)
            github = state.github
            return Live(
                lambda placing: memory_github.readers(github, placing),
                state.snapshot,
                (),
                runner_repo=memory_github.runner_repo_id(github),
                has_repos=lambda org: memory_github.has_repos(github, org),
            )
        case LiveGitHub(credential=credential.RUNNER):
            signed = signed_in(runner)
            api = signed.api
            found = _runner_repo_id(api, runner_repo)
            return Live(
                lambda placing: _readers(api, placing),
                None,
                (),
                signed.identity,
                found,
                write=lambda: _writers(api),
            )
        case LiveGitHub(credential=form):
            api = GithubkitApi(client(read_token(form, repo=repo.folder)))
            try:
                account = api.identity()
            except ApiError as error:
                raise BootstrapError(f"the token's account can't be read: {error}") from error
            found = _runner_repo_id(api, runner_repo)
            return Live(lambda placing: _readers(api, placing), None, (RAW_TOKEN,), account, found)


def _runner_repo_id(api: GithubkitApi, ref: RunnerRepoRef | None) -> int | None:
    match ref:
        case None:
            return None
        case RunnerRepoId(id=id):
            return id
        case RunnerRepoName(owner=owner, name=name):
            try:
                found = api.repo_id(owner, name)
            except ApiError as error:
                raise BootstrapError(f"the runner repo {ref} can't be read: {error}") from error
            if found is None:
                raise BootstrapError(f"there's no repo {ref}, which names the runner repo")
            return found


def _writers(api: GithubkitApi) -> Mapping[str, Writer[Any]]:
    return {
        MARK_PROPERTIES: MarkPropertiesWriter(api),
        REPOSITORY: ReposWriter(api),
        TEAM: TeamsWriter(api),
        ORG_MEMBER: OrgMembersWriter(api),
        TEAM_MEMBER: TeamMembersWriter(api),
    }


def _readers(api: GithubkitApi, placing: Placing | None) -> Mapping[str, Reader[Any]]:
    return {
        MARK_PROPERTIES: MarkPropertiesReader(api),
        REPOSITORY: ReposReader(api, placing),
        TEAM: TeamsReader(api),
        ORG_MEMBER: OrgMembersReader(api),
        TEAM_MEMBER: TeamMembersReader(api),
    }

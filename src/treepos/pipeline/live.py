"""Where a run reads live state: a live-state file, or live GitHub through a credential.

A live-state file is the in-memory GitHub's, and its snapshot is the file's digest. Live GitHub is
read through the GitHub adapter, signed in with the runner object's credential, or with the token
a raw token's form names, which makes the result a preview. The adapter reads each type the
catalogue holds: a type it had no reader for would be no part of the snapshot, so nothing would be
planned for it. Live GitHub is read as the account signed in as, whose ID comes with it. A
snapshot of live GitHub comes with its digest.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from treepos.adapters.github_api.api import ApiError
from treepos.adapters.github_api.githubkit_api import GithubkitApi, client
from treepos.adapters.github_api.org_members import OrgMembersReader
from treepos.adapters.github_api.team_members import TeamMembersReader
from treepos.adapters.github_api.teams import TeamsReader
from treepos.framework.built import Built
from treepos.github.org_member.type_name import TYPE_NAME as ORG_MEMBER
from treepos.github.team.type_name import TYPE_NAME as TEAM
from treepos.github.team_member.type_name import TYPE_NAME as TEAM_MEMBER
from treepos.pipeline import credential, memory_github
from treepos.pipeline.credential import read_token
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.preview import RAW_TOKEN
from treepos.pipeline.runner_repo import RunnerRepo
from treepos.pipeline.sign_in.runner_credential import signed_in
from treepos.ports.github import Reader


@dataclass(frozen=True)
class LiveStateFile:
    path: Path


@dataclass(frozen=True)
class LiveGitHub:
    credential: str  # its form, such as env:GITHUB_TOKEN, or runner; never the token


type LiveSource = LiveStateFile | LiveGitHub


@dataclass(frozen=True)
class Live:
    readers: Mapping[str, Reader[Any]]
    snapshot: str | None  # the live state's digest, where one is taken
    preview: tuple[str, ...]  # the reasons reading it makes a result a preview
    identity: int | None = None  # the account it's read as, where it's read as one


def open_live(source: LiveSource, *, repo: RunnerRepo, runner: Built | None = None) -> Live:
    """Readers of `source`'s live state; a `BootstrapError` if it can't be read at all. `runner`
    is the runner object, whose credential the form `runner` signs in with."""
    match source:
        case LiveStateFile(path=path):
            state = memory_github.from_live_state(path)
            return Live(memory_github.readers(state.github), state.snapshot, ())
        case LiveGitHub(credential=credential.RUNNER):
            signed = signed_in(runner)
            return Live(_readers(signed.api), None, (), signed.identity)
        case LiveGitHub(credential=form):
            api = GithubkitApi(client(read_token(form, repo=repo.folder)))
            try:
                identity = api.identity().id
            except ApiError as error:
                raise BootstrapError(f"the token's account can't be read: {error}") from error
            return Live(_readers(api), None, (RAW_TOKEN,), identity)


def _readers(api: GithubkitApi) -> Mapping[str, Reader[Any]]:
    return {
        TEAM: TeamsReader(api),
        ORG_MEMBER: OrgMembersReader(api),
        TEAM_MEMBER: TeamMembersReader(api),
    }

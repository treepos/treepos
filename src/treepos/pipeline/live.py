"""Where a run reads live state: a live-state file, or live GitHub through a credential.

A live-state file is the in-memory GitHub's, and its snapshot is the file's digest. Live GitHub is
read through the GitHub adapter, with the token the credential's form names; a raw token makes
the result a preview. The adapter reads each type the catalogue holds: a type it had no reader
for would be no part of the snapshot, so nothing would be planned for it. Live GitHub is read as
the token's account, whose ID comes with it. A snapshot of live GitHub comes with its digest.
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
from treepos.github.org_member.type_name import TYPE_NAME as ORG_MEMBER
from treepos.github.team.type_name import TYPE_NAME as TEAM
from treepos.github.team_member.type_name import TYPE_NAME as TEAM_MEMBER
from treepos.pipeline import memory_github
from treepos.pipeline.credential import read_token
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.preview import RAW_TOKEN
from treepos.pipeline.runner_repo import RunnerRepo
from treepos.ports.github import Reader


@dataclass(frozen=True)
class LiveStateFile:
    path: Path


@dataclass(frozen=True)
class LiveGitHub:
    credential: str  # its form, such as env:GITHUB_TOKEN, never the token


type LiveSource = LiveStateFile | LiveGitHub


@dataclass(frozen=True)
class Live:
    readers: Mapping[str, Reader[Any]]
    snapshot: str | None  # the live state's digest, where one is taken
    preview: tuple[str, ...]  # the reasons reading it makes a result a preview
    identity: int | None = None  # the account it's read as, where it's read as one


def open_live(source: LiveSource, *, repo: RunnerRepo) -> Live:
    """Readers of `source`'s live state; a `BootstrapError` if it can't be read at all."""
    match source:
        case LiveStateFile(path=path):
            state = memory_github.from_live_state(path)
            return Live(memory_github.readers(state.github), state.snapshot, ())
        case LiveGitHub(credential=form):
            api = GithubkitApi(client(read_token(form, repo=repo.folder)))
            try:
                identity = api.identity()
            except ApiError as error:
                raise BootstrapError(f"the token's account can't be read: {error}") from error
            readers = {
                TEAM: TeamsReader(api),
                ORG_MEMBER: OrgMembersReader(api),
                TEAM_MEMBER: TeamMembersReader(api),
            }
            return Live(readers, None, (RAW_TOKEN,), identity)

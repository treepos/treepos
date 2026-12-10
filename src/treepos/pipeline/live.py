"""Where a run reads live state: a live-state file, or live GitHub through a credential.

A live-state file is the in-memory GitHub's, and its snapshot is the file's digest. Live GitHub is
read through the GitHub adapter, signed in with the runner object's credential, or with the token a
raw token's form names, which makes the result a preview. The adapter reads each type the catalogue
holds: a type it had no reader for would be no part of the snapshot, so nothing
would be planned for it. Live GitHub is read as the account signed in as, which comes with it, and
written, by apply only, through the same adapter, signed in with the runner object's credential,
never a raw token. A snapshot of live GitHub comes with its digest, and other repos' files are read
through the same credential.

Repos are read for the tree the runner object names, its declared ID.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from treepos.adapters.github_api.api.account import Account
from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.githubkit_api.clients import client
from treepos.adapters.github_api.githubkit_api.mark_properties import MarkPropertiesClient
from treepos.adapters.github_api.githubkit_api.org_members import OrgMembersClient
from treepos.adapters.github_api.githubkit_api.organization import OrgClient
from treepos.adapters.github_api.githubkit_api.repos import ReposClient
from treepos.adapters.github_api.githubkit_api.session import SessionClient
from treepos.adapters.github_api.githubkit_api.source import SourceClient
from treepos.adapters.github_api.githubkit_api.team_members import TeamMembersClient
from treepos.adapters.github_api.githubkit_api.teams import TeamsClient
from treepos.adapters.github_api.githubkit_api.transport import Transport
from treepos.adapters.github_api.mark_properties import MarkPropertiesReader, MarkPropertiesWriter
from treepos.adapters.github_api.org_members import OrgMembersReader, OrgMembersWriter
from treepos.adapters.github_api.organization import OrgReader, OrgWriter
from treepos.adapters.github_api.repos import AloneReads, ReposReader, ReposWriter
from treepos.adapters.github_api.retrying import Retrying
from treepos.adapters.github_api.source import GitHubSource
from treepos.adapters.github_api.team_members import TeamMembersReader, TeamMembersWriter
from treepos.adapters.github_api.teams import TeamsReader, TeamsWriter
from treepos.framework.built import Built
from treepos.framework.run import Run
from treepos.github.mark_properties.type_name import TYPE_NAME as MARK_PROPERTIES
from treepos.github.org_member.type_name import TYPE_NAME as ORG_MEMBER
from treepos.github.organization.type_name import TYPE_NAME as ORGANIZATION
from treepos.github.repository.type_name import TYPE_NAME as REPOSITORY
from treepos.github.team.type_name import TYPE_NAME as TEAM
from treepos.github.team_member.type_name import TYPE_NAME as TEAM_MEMBER
from treepos.pipeline import credential, memory_github
from treepos.pipeline.credential import read_token
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.preview import RAW_TOKEN
from treepos.pipeline.runner_folder import RunnerFolder
from treepos.pipeline.sign_in.runner_credential import signed_in
from treepos.pipeline.tree_repos import tree_repos
from treepos.ports.github import Reader, Writer
from treepos.ports.source import Source


@dataclass(frozen=True)
class LiveStateFile:
    path: Path


@dataclass(frozen=True)
class LiveGitHub:
    credential: str  # its form, such as env:GITHUB_TOKEN, or runner; never the token


type LiveSource = LiveStateFile | LiveGitHub


def _none_to_write() -> Mapping[str, Writer[Any]]:
    raise BootstrapError("live state read with a raw token is never written to")


@dataclass(frozen=True)
class Live:
    read: Callable[[Run], Mapping[str, Reader[Any]]]  # its readers, for the tree a run plans
    snapshot: str | None  # the live state's digest, where one is taken
    preview: tuple[str, ...]  # the reasons reading it makes a result a preview
    account: Account | None = None  # the account it's read as, where it's read as one
    # Its writers, which only apply asks for, and only with the runner object's credential.
    write: Callable[[], Mapping[str, Writer[Any]]] = _none_to_write
    # Where other repos' files are read, for the tree's org, where it's signed in to GitHub.
    source: Callable[[str], Source] | None = None


class Opener(Protocol):
    """How a run opens live state: `open_live`, or a test's stand-in."""

    def __call__(
        self, source: LiveSource, *, folder: RunnerFolder, runner: Built | None = None
    ) -> Live: ...


def open_live(source: LiveSource, *, folder: RunnerFolder, runner: Built | None = None) -> Live:
    """Readers of `source`'s live state; a `BootstrapError` if it can't be read at all. `runner`
    is the runner object, whose credential the form `runner` signs in with. Live GitHub is read
    and written through clients that share the run's one retry policy."""
    match source:
        case LiveStateFile(path=path):
            state = memory_github.from_live_state(path)
            github = state.github
            return Live(
                lambda run: memory_github.readers(github, run),
                state.snapshot,
                (),
            )
        case LiveGitHub(credential=credential.RUNNER):
            signed = signed_in(runner, retrying=Retrying())
            transport, alone = signed.transport, AloneReads()  # one read of each repo alone per run
            return Live(
                lambda run: _readers(transport, run, alone),
                None,
                (),
                signed.identity,
                write=lambda: _writers(transport, alone),
                source=lambda owner: GitHubSource(SourceClient(transport), owner),
            )
        case LiveGitHub(credential=form):
            transport = Transport(client(read_token(form, repo=folder.path), retrying=Retrying()))
            try:
                account = SessionClient(transport).identity()
            except ApiError as error:
                raise BootstrapError(f"the token's account can't be read: {error}") from error
            return Live(
                lambda run: _readers(transport, run, AloneReads()),
                None,
                (RAW_TOKEN,),
                account,
                source=lambda owner: GitHubSource(SourceClient(transport), owner),
            )


def _writers(transport: Transport, alone: AloneReads) -> Mapping[str, Writer[Any]]:
    return {
        MARK_PROPERTIES: MarkPropertiesWriter(MarkPropertiesClient(transport)),
        ORGANIZATION: OrgWriter(OrgClient(transport)),
        REPOSITORY: ReposWriter(ReposClient(transport), alone=alone),
        TEAM: TeamsWriter(TeamsClient(transport)),
        ORG_MEMBER: OrgMembersWriter(OrgMembersClient(transport)),
        TEAM_MEMBER: TeamMembersWriter(TeamMembersClient(transport)),
    }


def _readers(transport: Transport, run: Run, alone: AloneReads) -> Mapping[str, Reader[Any]]:
    repos = ReposClient(transport)
    return {
        MARK_PROPERTIES: MarkPropertiesReader(MarkPropertiesClient(transport)),
        ORGANIZATION: OrgReader(OrgClient(transport)),
        REPOSITORY: tree_repos(lambda full: ReposReader(repos, full, alone), run),
        TEAM: TeamsReader(TeamsClient(transport)),
        ORG_MEMBER: OrgMembersReader(OrgMembersClient(transport)),
        TEAM_MEMBER: TeamMembersReader(TeamMembersClient(transport)),
    }

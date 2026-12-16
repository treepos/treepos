"""Live GitHub, signed in: the GitHub adapter's one entry, through which the pipeline opens it.

How GitHub is signed in to is the adapter's: the client, its retries, and checking a raw token is
one before any HTTP library can quote it. What's opened is the account it's signed in as, a reader
and a writer for each object type, and the files of GitHub's repos. Every client it builds retries
as one `Retrying` says, so one budget covers what's opened, and its readers and writers share one
read of each repo alone.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.githubkit_api.clients import client
from treepos.adapters.github_api.githubkit_api.session import SessionClient
from treepos.adapters.github_api.githubkit_api.source import SourceClient
from treepos.adapters.github_api.githubkit_api.transport import Transport
from treepos.adapters.github_api.repos import AloneReads
from treepos.adapters.github_api.retrying import Retrying
from treepos.adapters.github_api.sign_in.credential import sign_in
from treepos.adapters.github_api.sign_in.token import token
from treepos.adapters.github_api.source import GitHubSource
from treepos.adapters.github_api.tables import readers, writers
from treepos.ports.github import Managed, Reader, Writer
from treepos.ports.sign_in import Account, Credential, Key, SignInError
from treepos.ports.source import Source


@dataclass(frozen=True)
class GitHub:
    """Live GitHub, signed in."""

    identity: Account | None  # the account it's signed in as, where it signs in as one
    # A reader for each object type, reading in full each repo `managed` says the tree manages.
    readers: Callable[[Managed], Mapping[str, Reader[Any]]]
    writers: Callable[[], Mapping[str, Writer[Any]]]  # a writer for each object type
    source: Source  # the files of GitHub's repos, each named `owner/name`


def signing_in(
    credential: Credential, *, retrying: Retrying | None = None
) -> Callable[[Key], GitHub]:
    """What signs in to GitHub with one of `credential`'s keys: GitHub signed in to, an
    `Unauthenticated` if GitHub refuses the key as such, and a `SignInError` for any other
    failure. Every key it's given retries within one budget, the run's; a test passes a quicker
    `retrying`."""
    shared = retrying or Retrying()

    def signed_in(key: Key) -> GitHub:
        signed = sign_in(credential, key, shared)
        return _opened(signed.transport, signed.identity)

    return signed_in


def with_token(text: str, where: str, *, retrying: Retrying | None = None) -> GitHub:
    """GitHub signed in to with the raw token `text` holds, read from `where`, which never names
    it; a `SignInError` if `text` holds no token, or the account it signs in as can't be read."""
    transport = Transport(client(token(text, where), retrying=retrying or Retrying()))
    try:
        account = SessionClient(transport).identity()
    except ApiError as error:
        raise SignInError(f"the token's account can't be read: {error}") from error
    return _opened(transport, account)


def _opened(transport: Transport, identity: Account | None) -> GitHub:
    alone = AloneReads()  # one read of each repo alone, for all that's opened
    return GitHub(
        identity,
        lambda managed: readers(transport, managed=managed, alone=alone),
        lambda: writers(transport, alone=alone),
        GitHubSource(SourceClient(transport)),
    )

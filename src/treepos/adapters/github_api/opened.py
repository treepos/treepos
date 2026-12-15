"""Live GitHub, signed in: the GitHub adapter's one entry, through which the pipeline opens it.

How GitHub is signed in to is the adapter's: the client, its retries, and checking a raw token is
one before any HTTP library can quote it. What's opened is the account it's signed in as, a reader
and a writer for each object type, and the files of GitHub's repos. Every client it builds retries
as one `Retrying` says, so one budget covers what's opened, and its readers and writers share one
read of each repo alone.
"""

from collections.abc import Callable, Iterable, Mapping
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
    key: Key | None = None  # the key that signed in, where a credential's keys did


def signed_in(
    credential: Credential, keys: Iterable[Key], *, retrying: Retrying | None = None
) -> GitHub:
    """GitHub signed in to with `credential`, with the first of `keys` that works; a
    `SignInError` if none can. A test passes a quicker `retrying`."""
    signed = sign_in(credential, keys, retrying or Retrying())
    return _opened(signed.transport, signed.identity, signed.key)


def with_token(text: str, where: str, *, retrying: Retrying | None = None) -> GitHub:
    """GitHub signed in to with the raw token `text` holds, read from `where`, which never names
    it; a `SignInError` if `text` holds no token, or the account it signs in as can't be read."""
    transport = Transport(client(token(text, where), retrying=retrying or Retrying()))
    try:
        account = SessionClient(transport).identity()
    except ApiError as error:
        raise SignInError(f"the token's account can't be read: {error}") from error
    return _opened(transport, account)


def _opened(transport: Transport, identity: Account | None, key: Key | None = None) -> GitHub:
    alone = AloneReads()  # one read of each repo alone, for all that's opened
    return GitHub(
        identity,
        lambda managed: readers(transport, managed=managed, alone=alone),
        lambda: writers(transport, alone=alone),
        GitHubSource(SourceClient(transport)),
        key,
    )

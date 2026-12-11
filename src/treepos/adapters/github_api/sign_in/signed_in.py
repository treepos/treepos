"""What signing in gives: the transport every call to GitHub's API goes through, and the account
it's signed in as."""

from dataclasses import dataclass

from treepos.adapters.github_api.api.account import Account
from treepos.adapters.github_api.githubkit_api.transport import Transport


@dataclass(frozen=True)
class SignedIn:
    transport: Transport
    identity: Account | None  # the account it signs in as, where it signs in as one

"""What signing in gives: the transport every call to GitHub's API goes through, the account it's
signed in as, and the key that signed in."""

from dataclasses import dataclass

from treepos.adapters.github_api.githubkit_api.transport import Transport
from treepos.ports.sign_in import Account, Key


@dataclass(frozen=True)
class SignedIn:
    transport: Transport
    identity: Account | None  # the account it signs in as, where it signs in as one
    key: Key  # the first of the credential's keys that authenticated

"""What signing in gives: a client for GitHub's API, and the account it's signed in as."""

from dataclasses import dataclass

from treepos.adapters.github_api.githubkit_api import GithubkitApi


@dataclass(frozen=True)
class SignedIn:
    api: GithubkitApi
    identity: int | None  # the account's ID, where it signs in as an account

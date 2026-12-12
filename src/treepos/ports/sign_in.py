"""Signing in to GitHub, which a run does before it reads or writes: the credential it signs in
as, each of its keys, the account it's then signed in as, and why it can't.

A credential's keys are tried in order; no message ever quotes one.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class FineGrainedPat:
    """A machine account's fine-grained PAT: each key is one of its tokens."""

    account: str


@dataclass(frozen=True)
class AppInstallation:
    """A GitHub App's installation on the org: each key is one of the App's private keys. The
    installation is looked up when it's left out."""

    app_id: int
    installation_id: int | None = None


type Credential = FineGrainedPat | AppInstallation


@dataclass(frozen=True)
class Account:
    """The account a run signs in as, which it reads and applies as, as GitHub's REST API names
    it."""

    id: int
    login: str


@dataclass(frozen=True)
class Key:
    """One of a credential's keys, as read from its secret."""

    number: int  # its place among the credential's keys, from 1
    text: str  # the secret's value, the key itself, which no message quotes
    where: str  # where it was read, such as its secret's name, which never holds its text


class SignInError(Exception):
    """Why a run can't sign in, so can't start."""

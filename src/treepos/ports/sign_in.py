"""Signing in to GitHub, which a run does before it reads or writes: the credential it signs in
as, each of its keys, the account it's then signed in as, and why it can't.

A credential's keys are tried in order, the next only after GitHub refuses one as
`Unauthenticated`; no message ever quotes one.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class FineGrainedPat:
    """A machine account's fine-grained PAT: each key is one of its tokens, and the account is
    the one the first that authenticates belongs to."""


@dataclass(frozen=True)
class AppInstallation:
    """A GitHub App's installation, by its ID: each key is one of the App's private keys."""

    app_id: int
    installation_id: int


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


class Unauthenticated(SignInError):
    """GitHub refused a key as unauthenticated: the one failure another of the credential's keys
    may mend."""

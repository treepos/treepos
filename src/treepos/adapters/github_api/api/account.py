"""The signed-in account, which a run reads and applies as."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Account:
    """An account as GitHub's REST API names it."""

    id: int
    login: str

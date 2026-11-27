"""What a read of live GitHub can't say: unknown is never absent."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Unknown:
    """Live state a read couldn't get, and why. Nothing is planned from it, removals least."""

    reason: str

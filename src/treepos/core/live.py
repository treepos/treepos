"""What a read of live GitHub can't say: unknown is never absent."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Unknown:
    """Live state a read couldn't get, and why: never the same as none."""

    reason: str

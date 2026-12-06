"""A retry policy for tests: the run's, with each wait a millisecond and no jitter, so a test of
what's tried again takes no time."""

from treepos.adapters.github_api.retrying import SCHEDULE, Retrying


def quick() -> Retrying:
    return Retrying(schedule=tuple(0.001 for _ in SCHEDULE), jitter=0.0)

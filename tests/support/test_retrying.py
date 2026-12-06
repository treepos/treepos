"""The quick retry policy waits a millisecond each try, as many tries as the run's."""

from tests.support.retrying import quick
from treepos.adapters.github_api.retrying import SCHEDULE


def test_each_wait_is_a_millisecond_as_many_as_the_runs_schedule() -> None:
    policy = quick()
    assert (policy.schedule, policy.jitter) == (tuple(0.001 for _ in SCHEDULE), 0.0)

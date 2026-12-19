"""Settings the whole suite shares, and a sandbox run's stop at a rate limit
(`support/rate_limits.py`)."""

import os
from collections.abc import Generator

import pytest
from hypothesis import settings

from tests.support.rate_limits import STOP

# A contract's asserts show what they compared, as a test's do: the sandbox runs them, where a bare
# failure would show nothing of what GitHub gave.
pytest.register_assert_rewrite("tests.contracts")

# Property tests run the same examples every time, with no deadline, so a slow runner never fails
# one that passes elsewhere. HYPOTHESIS_PROFILE=explore searches afresh, with more examples.
settings.register_profile("default", derandomize=True, deadline=None, max_examples=200)
settings.register_profile("explore", deadline=None, max_examples=5000)
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", "default"))


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--update-golden",
        action="store_true",
        help="rewrite each test case's expected files from what it gives, for review in the diff",
    )


@pytest.fixture
def update_golden(request: pytest.FixtureRequest) -> bool:
    return bool(request.config.getoption("--update-golden"))


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item: pytest.Item) -> None:
    STOP.before(_sandbox(item), _invites(item))


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[None]
) -> Generator[None, pytest.TestReport, pytest.TestReport]:
    report = yield
    STOP.after(report, _sandbox(item), _invites(item))
    return report


def _sandbox(item: pytest.Item) -> bool:
    return item.get_closest_marker("sandbox") is not None


def _invites(item: pytest.Item) -> bool:
    return item.get_closest_marker("invites") is not None

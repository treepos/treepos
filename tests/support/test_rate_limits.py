"""A sandbox run's stop at a rate limit: which answers are one, what's waited out, what stops the
run, and what a stopped run does to the tests after; and the org's invitations a day running out,
which stops only the tests that invite."""

from datetime import UTC, datetime, timedelta
from typing import Literal

import httpx
import pytest
from githubkit.exception import (
    GitHubException,
    PrimaryRateLimitExceeded,
    RequestFailed,
    SecondaryRateLimitExceeded,
)
from githubkit.response import Response

from tests.support.rate_limits import MARGIN, SHORT, Limit, Stop, StoppingAtLimits, limit_of

URL = "https://api.github.com/orgs/acme/repos"
NOON = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
LIMIT = Limit("primary", NOON, NOON + timedelta(minutes=30))
SECOND = timedelta(seconds=1)
INVITATIONS = Limit("invitation", NOON, None)


def _response(status: int, text: str = "", **headers: str) -> Response[object]:
    request = httpx.Request("POST", URL)
    return Response(httpx.Response(status, text=text, headers=headers, request=request), object)


def _said(wait: timedelta) -> dict[str, str]:
    """The header GitHub says when a limit resets with."""
    return {"retry-after": str(int(wait.total_seconds()))}


def primary(wait: timedelta) -> PrimaryRateLimitExceeded:
    return PrimaryRateLimitExceeded(_response(403, **_said(wait)), wait)


def secondary(wait: timedelta) -> SecondaryRateLimitExceeded:
    return SecondaryRateLimitExceeded(_response(403, **_said(wait)), wait)


def answered(status: int, text: str = "") -> RequestFailed:
    return RequestFailed(_response(status, text))


def policy(stop: Stop) -> StoppingAtLimits:
    return StoppingAtLimits(stop=stop, now=NOON, jitter=0.0)


def report(
    outcome: Literal["passed", "failed"],
    said: str | None = None,
    when: Literal["setup", "call", "teardown"] = "call",
) -> pytest.TestReport:
    return pytest.TestReport("t", ("t.py", 0, "t"), {}, outcome, said, when)


def test_a_limit_githubkit_tells_is_one_with_when_it_resets() -> None:
    assert limit_of(primary(SHORT), NOON) == Limit("primary", NOON, NOON + SHORT)
    assert limit_of(secondary(SHORT), NOON) == Limit("secondary", NOON, NOON + SHORT)


def test_a_limit_with_no_reset_github_said_has_none_not_githubkits_guess() -> None:
    guessed = PrimaryRateLimitExceeded(_response(403), timedelta(seconds=60))
    assert limit_of(guessed, NOON) == Limit("primary", NOON, None)


def test_a_403_or_429_naming_a_rate_limit_with_no_headers_is_one_with_no_reset() -> None:
    assert limit_of(answered(403, "API rate limit exceeded"), NOON) == Limit("primary", NOON, None)
    said = "You have exceeded a secondary rate limit"
    assert limit_of(answered(429, said), NOON) == Limit("secondary", NOON, None)


@pytest.mark.parametrize(
    "failure",
    [
        answered(
            403, "You have exceeded the organization invitation rate limit of 50 per 24 hours."
        ),
        answered(422, '{"message": "Validation Failed", "errors": ["Over invitation rate limit"]}'),
    ],
    ids=["403", "422"],
)
def test_a_403_or_422_naming_githubs_invitation_rate_limit_is_the_orgs_invitations_run_out(
    failure: GitHubException,
) -> None:
    assert limit_of(failure, NOON) == INVITATIONS


@pytest.mark.parametrize(
    "failure",
    [answered(403, "Resource not accessible"), answered(422, "rate limit")],
    ids=["a refusal", "another status"],
)
def test_any_other_failure_isnt_one(failure: GitHubException) -> None:
    assert limit_of(failure, NOON) is None


def test_the_runs_first_limit_resetting_soon_is_waited_out_past_its_reset_once() -> None:
    stop = Stop()
    first = policy(stop)(primary(SHORT), 0)
    assert (first.do_retry, first.retry_after) == (True, SHORT + MARGIN)
    assert stop.limit is None
    assert not policy(stop)(primary(SECOND), 0).do_retry  # another request's: the run stops
    assert stop.limit == Limit("primary", NOON, NOON + SECOND)


@pytest.mark.parametrize(
    "failure",
    [primary(SHORT + SECOND), answered(429, "rate limit")],
    ids=["a longer one", "one whose reset github didn't say"],
)
def test_any_other_limit_stops_the_run_untried(failure: GitHubException) -> None:
    stop = Stop()
    assert not policy(stop)(failure, 0).do_retry
    assert stop.limit is not None


def test_once_stopped_the_first_limit_is_the_one_kept() -> None:
    stop = Stop(limit=LIMIT)
    assert not policy(stop)(primary(SECOND), 0).do_retry
    assert stop.limit == LIMIT


def test_anything_else_is_the_runs_own_policys() -> None:
    stop = Stop()
    assert policy(stop)(answered(502), 0).do_retry  # a create GitHub makes once, tried again
    assert stop.limit is None


def test_a_request_waiting_out_a_limit_isnt_taken_as_tried_again_on_a_5xx() -> None:
    waiting = policy(Stop())
    waiting(answered(502), 0)
    assert waiting.retried
    waiting(primary(SECOND), 0)
    assert not waiting.retried


def test_a_stopped_run_says_which_limit_and_when_it_resets() -> None:
    assert str(LIMIT).startswith(
        "GitHub's primary rate limit was hit at 12:00:00 UTC and resets at 12:30:00 UTC"
    )


def test_asking_github_again_once_stopped_fails_the_test_saying_why() -> None:
    Stop().refuse_if_stopped()  # not stopped: nothing happens
    with pytest.raises(pytest.fail.Exception, match="rate limit was hit"):
        Stop(limit=LIMIT).refuse_if_stopped()


def test_once_stopped_a_sandbox_test_is_skipped_saying_why_and_any_other_runs() -> None:
    Stop().before(sandbox=True)
    Stop(limit=LIMIT).before(sandbox=False)
    with pytest.raises(pytest.skip.Exception, match="rate limit was hit"):
        Stop(limit=LIMIT).before(sandbox=True)


@pytest.mark.parametrize(("outcome", "said"), [("passed", None), ("failed", "GitHub answered 403")])
def test_the_sandbox_test_that_stopped_the_run_fails_saying_so_first(
    outcome: Literal["passed", "failed"], said: str | None
) -> None:
    stopped = report(outcome, said)
    Stop(limit=LIMIT).after(stopped, sandbox=True)
    assert stopped.outcome == "failed"
    assert str(stopped.longrepr) == "\n\n".join(filter(None, (str(LIMIT), said)))


def test_a_fixture_stopping_the_run_fails_saying_so_and_one_passing_is_left_as_it_is() -> None:
    for when in ("setup", "teardown"):
        errored = report("failed", "GitHub answered 403", when)
        Stop(limit=LIMIT).after(errored, sandbox=True)
        assert str(errored.longrepr).startswith(str(LIMIT))
        passed = report("passed", when=when)
        Stop(limit=LIMIT).after(passed, sandbox=True)
        assert passed.outcome == "passed"


def test_a_failure_naming_the_limit_already_isnt_given_it_twice() -> None:
    refused = report("failed", f"Failed: {LIMIT}")
    Stop(limit=LIMIT).after(refused, sandbox=True)
    assert str(refused.longrepr) == f"Failed: {LIMIT}"


def test_a_report_is_left_as_it_is_unless_a_sandbox_test_stopped_the_run() -> None:
    for stop, sandbox in ((Stop(), True), (Stop(limit=LIMIT), False)):
        passed = report("passed")
        stop.after(passed, sandbox=sandbox)
        assert passed.outcome == "passed"


def test_the_orgs_invitations_running_out_is_tried_no_more_and_stops_no_other_test() -> None:
    stop = Stop()
    invite = answered(422, "Over invitation rate limit")
    assert not policy(stop)(invite, 0).do_retry
    assert (stop.invitations, stop.stopped) == (INVITATIONS, False)


def test_the_orgs_invitations_run_out_says_so_and_when() -> None:
    assert str(INVITATIONS).startswith("the org's invitations a day ran out at 12:00:00 UTC")


def test_once_the_invitations_run_out_a_test_that_invites_is_skipped_and_any_other_runs() -> None:
    Stop(invitations=INVITATIONS).before(sandbox=True)
    with pytest.raises(pytest.skip.Exception, match="invitations a day ran out"):
        Stop(invitations=INVITATIONS).before(sandbox=True, invites=True)


def test_a_stopped_run_skips_a_test_that_invites_too_saying_its_rate_limit() -> None:
    with pytest.raises(pytest.skip.Exception, match="rate limit was hit"):
        Stop(limit=LIMIT, invitations=INVITATIONS).before(sandbox=True, invites=True)


def test_the_test_that_ran_the_invitations_out_fails_saying_so_first_and_no_other() -> None:
    ran_out = report("failed", "GitHub answered 422")
    Stop(invitations=INVITATIONS).after(ran_out, sandbox=True, invites=True)
    assert str(ran_out.longrepr) == f"{INVITATIONS}\n\nGitHub answered 422"
    passed = report("passed")
    Stop(invitations=INVITATIONS).after(passed, sandbox=True)
    assert passed.outcome == "passed"

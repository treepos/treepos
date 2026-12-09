"""One run's retry policy: what githubkit tries again, after how long, and what it records."""

from datetime import timedelta

import httpx
import pytest
from githubkit.exception import (
    GitHubException,
    PrimaryRateLimitExceeded,
    RequestError,
    RequestFailed,
    RequestTimeout,
)
from githubkit.response import Response

from treepos.adapters.github_api.retrying import BUSY_TRIES, SCHEDULE, Retrying

URL = "https://api.github.com/orgs/acme/teams"
REPOS = "https://api.github.com/orgs/acme/repos"
INVITATIONS = "https://api.github.com/orgs/acme/invitations"
DISPATCH = "https://api.github.com/repos/acme/web/dispatches"  # a POST GitHub makes each time
UNDER_A_TEAM = "https://api.github.com/orgs/acme/teams/devs/discussions"
TOKEN = "https://api.github.com/app/installations/9/access_tokens"


def steady() -> Retrying:
    """The run's policy with no jitter, so each wait is the schedule's."""
    return Retrying(jitter=0.0)


def answered(status: int, method: str = "GET", *, text: str = "", url: str = URL) -> RequestFailed:
    raw = httpx.Response(status, text=text, request=httpx.Request(method, url))
    return RequestFailed(Response(raw, object))


def limited(seconds: float, method: str = "POST") -> PrimaryRateLimitExceeded:
    raw = httpx.Response(403, request=httpx.Request(method, URL))
    return PrimaryRateLimitExceeded(Response(raw, object), timedelta(seconds=seconds))


def lost(method: str = "GET", url: str = URL) -> RequestError[httpx.RemoteProtocolError]:
    cut = httpx.RemoteProtocolError("peer closed", request=httpx.Request(method, url))
    return RequestError(cut)


def waited(policy: Retrying, failure: GitHubException, count: int = 0) -> float | None:
    """How long `policy` waits before trying `failure`'s request again, none for not at all."""
    option = policy(failure, count)
    return option.retry_after.total_seconds() if option.do_retry and option.retry_after else None


@pytest.mark.parametrize(
    ("failure", "wait"),
    [
        (answered(503, "GET"), SCHEDULE[0]),
        (answered(502, "PATCH"), SCHEDULE[0]),
        (answered(500, "PUT"), SCHEDULE[0]),
        (answered(504, "DELETE"), SCHEDULE[0]),
        (answered(503, "POST"), SCHEDULE[0]),
        (answered(500, "POST", url=REPOS), SCHEDULE[0]),
        (answered(502, "POST", url=INVITATIONS), SCHEDULE[0]),
        (answered(503, "POST", url=DISPATCH), None),
        (answered(503, "POST", url=TOKEN), SCHEDULE[0]),
        (RequestTimeout(httpx.ReadTimeout("slow", request=httpx.Request("GET", URL))), SCHEDULE[0]),
        (lost("GET"), SCHEDULE[0]),
        (lost("POST", REPOS), SCHEDULE[0]),
        (lost("POST", URL), SCHEDULE[0]),
        (lost("POST", INVITATIONS), SCHEDULE[0]),
        (lost("POST", DISPATCH), None),
        (lost("POST", UNDER_A_TEAM), None),
        (limited(30), 30.0),
        (limited(0), SCHEDULE[0]),
        (limited(600), None),
        (answered(429, "POST"), SCHEDULE[0]),
        (answered(409, "PATCH"), SCHEDULE[0]),
        (answered(422, "PATCH", text="an operation is still in progress"), SCHEDULE[0]),
        (
            answered(422, "PATCH", text="name retired namespace lock could not be acquired"),
            SCHEDULE[0],
        ),
        (answered(409, "GET"), None),
        (answered(422, "PATCH", text="Validation Failed: name already exists"), None),
        (answered(401), None),
        (answered(403), None),
        (answered(404, "DELETE"), None),
        (GitHubException("a bug"), None),
    ],
    ids=[
        "5xx read",
        "5xx update",
        "5xx set",
        "5xx delete",
        "5xx team's create",
        "5xx repo's create",
        "5xx invitation",
        "5xx other POST",
        "5xx installation token",
        "timeout",
        "lost read",
        "lost repo's create",
        "lost team's create",
        "lost invitation",
        "lost other POST",
        "lost POST under a team's path",
        "rate limit",
        "rate limit naming no wait",
        "rate limit too long",
        "bare 429",
        "write still changing (409)",
        "write still changing (422)",
        "rename's name still locked (422)",
        "read's 409",
        "other 422",
        "401",
        "403",
        "404",
        "not GitHub's answer",
    ],
)
def test_what_github_answered_is_tried_again_after_its_wait_or_not_at_all(
    failure: GitHubException, wait: float | None
) -> None:
    assert waited(steady(), failure) == wait


def test_a_failure_while_getting_an_installation_token_is_judged_by_the_tokens_request() -> None:
    wrapped = RequestError(answered(502, "POST", url=TOKEN))
    assert waited(steady(), wrapped) == SCHEDULE[0]


def test_each_try_again_waits_the_schedules_next_step_and_none_past_its_end() -> None:
    policy, failure = steady(), answered(503)
    waits = [waited(policy, failure, count) for count in range(len(SCHEDULE) + 1)]
    assert waits == [*SCHEDULE, None]


def test_a_write_still_changing_is_tried_again_only_so_many_times() -> None:
    policy, busy = steady(), answered(409, "PATCH")
    assert waited(policy, busy, BUSY_TRIES - 1) is not None
    assert waited(policy, busy, BUSY_TRIES) is None


def test_a_wait_is_up_to_a_fifth_longer_at_random() -> None:
    assert waited(Retrying(draw=lambda: 1.0), answered(503)) == pytest.approx(SCHEDULE[0] * 1.2)


def test_a_rate_limits_wait_is_up_to_a_fifth_longer_too_however_long_github_said() -> None:
    longest = Retrying(draw=lambda: 1.0)
    assert waited(longest, limited(30)) == pytest.approx(36.0)
    assert waited(longest, limited(120)) == pytest.approx(144.0)  # GitHub's wait is within limit


def test_a_run_waits_no_longer_in_all_than_its_budget() -> None:
    policy = Retrying(budget=10.0, jitter=0.0)
    waits = [waited(policy, answered(503), count) for count in range(4)]  # 1, 2, 4, then 8
    assert waits == [1.0, 2.0, 4.0, None]
    assert policy.spent == 7.0


def test_a_request_tried_again_on_a_5xx_or_a_lost_answer_is_recorded_so_until_the_next() -> None:
    policy = steady()
    policy(answered(503), 0)
    assert policy.retried
    policy(answered(404), 0)  # the next request
    assert not policy.retried


def test_a_create_sent_again_on_a_lost_answer_is_recorded_as_tried_again() -> None:
    policy = steady()
    policy(lost("POST", REPOS), 0)
    assert policy.retried


def test_a_request_tried_again_on_a_rate_limit_or_a_busy_answer_isnt_recorded_as_retried() -> None:
    policy = steady()
    policy(limited(1), 0)
    policy(answered(409, "PATCH"), 1)
    assert not policy.retried


@pytest.mark.parametrize(
    "failure",
    [
        RequestError(answered(502, "POST", url=TOKEN)),
        RequestError(httpx.ConnectError("refused", request=httpx.Request("POST", TOKEN))),
    ],
    ids=["5xx", "lost answer"],
)
def test_a_request_tried_again_on_failing_to_get_its_token_isnt_recorded_as_retried(
    failure: GitHubException,
) -> None:
    policy = steady()
    assert waited(policy, failure) == SCHEDULE[0]
    assert not policy.retried  # githubkit gets the token first, so the request wasn't sent


def test_a_wait_is_never_none_at_all_which_githubkit_takes_for_a_minute() -> None:
    policy = Retrying(schedule=(0.0,), jitter=0.0)
    assert waited(policy, answered(503)) == pytest.approx(0.001)

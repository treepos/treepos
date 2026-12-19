"""A sandbox run's stop at a GitHub rate limit, which GitHub warns may get the token banned if it's
kept being hit (https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api).

Every client a sandbox test builds tries GitHub again by `StoppingAtLimits`: the run's own policy,
but the run's first rate limit is waited out if it resets within `SHORT`, and any other stops the
run, kept in `STOP`. That's the one module-level value the tests change, on purpose, since it's
what makes one test's limit stop the rest: `STOP.after` fails the test that hit it, saying which
limit and when it resets, and `STOP.before` skips every later sandbox test with the same line,
and the support's loops and cleanup ask GitHub nothing more. The next run's setup clears what
this one made.

The org's invitations a day running out, which GitHub answers with a 403 or a 422 naming its
invitation rate limit, is no rate limit: it stops only the tests marked `invites`, the one that hit
it failing and every later one skipped, and the run's other tests go on.
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Literal, cast

import httpx
import pytest
from githubkit.exception import (
    GitHubException,
    RateLimitExceeded,
    RequestFailed,
    SecondaryRateLimitExceeded,
)
from githubkit.retry import RetryOption

from treepos.adapters.github_api.retrying import Retrying, unwrapped

SHORT = timedelta(minutes=1)  # the run's first limit is waited out if it resets within this
MARGIN = timedelta(seconds=2)  # waited beyond a reset, which GitHub gives to the second

type Which = Literal["primary", "secondary", "invitation"]


@dataclass(frozen=True)
class Limit:
    """A limit GitHub answered with: which, when, and when it resets, if GitHub said."""

    which: Which  # a rate limit, primary or secondary, or the org's invitations a day
    hit: datetime
    resets: datetime | None

    @property
    def wait(self) -> timedelta | None:
        return None if self.resets is None else self.resets - self.hit

    def __str__(self) -> str:
        if self.which == "invitation":
            return (
                f"the org's invitations a day ran out at {self.hit:%H:%M:%S} UTC, so the run's"
                " other tests that invite are skipped"
            )
        resets = (
            "when GitHub didn't say" if self.resets is None else f"at {self.resets:%H:%M:%S} UTC"
        )
        return (
            f"GitHub's {self.which} rate limit was hit at {self.hit:%H:%M:%S} UTC and resets "
            f"{resets}, so the rest of the sandbox run is skipped"
        )


def limit_of(failure: GitHubException, now: datetime) -> Limit | None:
    """The limit `failure` is, if it's one: the org's invitations a day, where a 403 or a 422 names
    GitHub's invitation rate limit; else a rate limit as githubkit tells one, from `x-ratelimit-*`
    or `retry-after` on a 403 or 429, or such an answer whose message names a rate limit with
    neither header."""
    if (
        isinstance(failure, RequestFailed)
        and failure.response.status_code in (403, 422)
        and "invitation rate limit" in failure.response.text.lower()
    ):
        return Limit("invitation", now, None)
    if isinstance(failure, RateLimitExceeded):
        which = "secondary" if isinstance(failure, SecondaryRateLimitExceeded) else "primary"
        response: Any = failure.response  # githubkit's, its headers untyped
        headers = cast(httpx.Headers, response.headers)
        said = "retry-after" in headers or "x-ratelimit-reset" in headers  # else githubkit guesses
        return Limit(which, now, now + failure.retry_after if said else None)
    if isinstance(failure, RequestFailed) and failure.response.status_code in (403, 429):
        said = failure.response.text.lower()
        if "rate limit" in said:
            return Limit("secondary" if "secondary" in said else "primary", now, None)
    return None


@dataclass
class Stop:
    """Whether the run has waited out a limit, whether it has stopped at one and at which, and
    whether the org's invitations a day have run out, which stops only the tests that invite."""

    waited: bool = False
    limit: Limit | None = None
    invitations: Limit | None = None

    @property
    def stopped(self) -> bool:
        return self.limit is not None

    def refuse_if_stopped(self) -> None:
        """Fail the test asking GitHub again once the run has stopped, as a loop that swallowed the
        limit's error would."""
        if self.stopped:
            pytest.fail(str(self.limit))

    def stopping(self, invites: bool) -> Limit | None:
        """The limit that stops a test, which invites someone or doesn't, if one does."""
        return self.limit or (self.invitations if invites else None)

    def before(self, sandbox: bool, invites: bool = False) -> None:
        """Skip a sandbox test once the run has stopped, or one that invites once the org's
        invitations have run out."""
        if sandbox and (limit := self.stopping(invites)) is not None:
            pytest.skip(str(limit))

    def after(self, report: pytest.TestReport, sandbox: bool, invites: bool = False) -> None:
        """A sandbox test's report once a limit stops it, in setup, call or teardown: failed, the
        limit said first, even a call that passed, as one expecting an error passes on a
        limit's."""
        limit = self.stopping(invites)
        if not sandbox or limit is None:
            return
        if report.failed or (report.when == "call" and report.passed):
            report.outcome = "failed"
            said = _text(report)
            if str(limit) not in said:  # as a test failed by `refuse_if_stopped` says it already
                report.longrepr = "\n\n".join(filter(None, (str(limit), said)))


def _text(report: pytest.TestReport) -> str:
    return "" if report.longrepr is None else str(report.longrepr)


STOP = Stop()


@dataclass
class StoppingAtLimits(Retrying):
    """The run's retry policy, but for a rate limit: the run's first is waited out once if it
    resets within `SHORT`, and any other stops the run."""

    stop: Stop = field(default_factory=lambda: STOP)
    now: datetime | None = None  # the time a limit is taken as hit at, for a test; else the clock's

    def __call__(self, failure: GitHubException, count: int) -> RetryOption:
        limit = limit_of(unwrapped(failure), self.now or datetime.now(UTC))
        if limit is None:
            return super().__call__(failure, count)
        if count == 0:
            self.retried = False  # `Retrying`'s rule for a new request, whose call this skips
        stop, wait = self.stop, limit.wait
        if limit.which == "invitation":
            stop.invitations = stop.invitations or limit
            return RetryOption(False)
        if not stop.waited and stop.limit is None and wait is not None and wait <= SHORT:
            stop.waited = True
            return RetryOption(True, max(wait, timedelta()) + MARGIN)
        stop.limit = stop.limit or limit
        return RetryOption(False)

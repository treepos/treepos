"""One run's retry policy: whether githubkit tries a failed request again, and after how long
(research's adapters/github "How it retries").

githubkit asks a policy after each failed request (`auto_retry`) and does the waiting itself. Every
client a run builds is given the run's one `Retrying`, so its budget covers the whole run. It tries
again a rate limit it may wait out, a write GitHub answers is still changing, and a server error or
a lost answer for a request that's safe to make twice, or for a create GitHub won't make twice, its
writer reading back what's there if GitHub refuses it (`writing.py`); nothing else. Each wait is up
to `JITTER` longer at random. A failure getting the installation token a request needs is decided
on as itself. It records whether the request it's deciding on was tried again on a server error or
a lost answer, which may then already have been carried out (`retried`), for the adapter to say on
the error it raises.
"""

import random
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any, cast

import httpx
from githubkit.exception import (
    GitHubException,
    RateLimitExceeded,
    RequestError,
    RequestFailed,
    RequestTimeout,
)
from githubkit.retry import RetryOption

SCHEDULE = (1.0, 2.0, 4.0, 8.0, 15.0, 30.0, 30.0, 30.0)  # seconds before each try again
BUSY_TRIES = 6  # tries again of a write GitHub answers is still changing: about a minute
LONGEST_LIMIT = 120.0  # seconds a rate limit is waited out; a longer one fails the request
BUDGET = 600.0  # seconds one run spends waiting, across all its requests
JITTER = 0.2  # each wait is up to this much longer at random, so clients don't retry in step
LEAST = 0.001  # never no wait at all, which githubkit takes for a minute

# What GitHub's 422 says of a write refused only until what it changes settles: a repo made moments
# ago, and a rename while the old name's lock is held (both seen in sandbox runs).
STILL_CHANGING = ("still in progress", "lock could not be acquired")
SAFE_TWICE = frozenset({"GET", "PUT", "PATCH", "DELETE"})
# The creates GitHub refuses a second of, as taken: a repo's or team's name, an invitation's person.
_ONCE = re.compile(r"^/orgs/[^/]+/(repos|teams|invitations)$")
_TOKEN = "/access_tokens"  # an installation token's `POST`, safe to make twice
_NOT_RETRIED = RetryOption(False)


@dataclass
class Retrying:
    """The policy, its numbers settings; one for a run."""

    schedule: tuple[float, ...] = SCHEDULE
    busy_tries: int = BUSY_TRIES
    longest_limit: float = LONGEST_LIMIT
    budget: float = BUDGET
    jitter: float = JITTER
    draw: Callable[[], float] = field(default=random.random, repr=False)
    spent: float = 0.0  # seconds waited so far this run
    retried: bool = False  # the request being decided on was tried again on a 5xx or lost answer

    def __call__(self, failure: GitHubException, count: int) -> RetryOption:
        if count == 0:
            self.retried = False
        failure = unwrapped(failure)
        if count >= len(self.schedule):
            return _NOT_RETRIED
        base, passing = self._wait(failure, count, self.schedule[count])
        if base is None:
            return _NOT_RETRIED
        wait = base * (1 + self.jitter * self.draw())
        if self.spent + wait > self.budget:
            return _NOT_RETRIED
        self.spent += wait
        self.retried = self.retried or passing
        return RetryOption(True, timedelta(seconds=max(wait, LEAST)))

    def _wait(self, failure: GitHubException, count: int, step: float) -> tuple[float | None, bool]:
        """How long to wait before trying `failure`'s request again, before jitter, none for not
        at all, and whether it's tried again on an answer it may already have been carried out
        on: never when it failed getting its installation token, so wasn't sent."""
        if isinstance(failure, RateLimitExceeded):
            wait = max(failure.retry_after.total_seconds(), step)
            return (wait if wait <= self.longest_limit else None), False
        if isinstance(failure, RequestFailed):
            request = _attribute(failure, "request", httpx.Request)
            status, method = failure.response.status_code, request.method
            if status == 429:
                return step, False
            if status >= 500:
                return (step if _sent_again(request) else None), not _minting(request)
            if method != "GET" and count < self.busy_tries and _busy(status, failure):
                return step, False
            return None, False
        request = _request_of(failure)
        if request is not None and _sent_again(request):
            return step, not _minting(request)
        return None, False


def unwrapped(failure: GitHubException) -> GitHubException:
    """`failure`, or the one githubkit wrapped in it while getting an installation token."""
    wrapped = _attribute(failure, "exc", object) if _bare(failure) else None
    return wrapped if isinstance(wrapped, GitHubException) else failure


def _request_of(failure: GitHubException) -> httpx.Request | None:
    """The request a lost answer was to: a timeout's, or one httpx couldn't send or lost."""
    if isinstance(failure, RequestTimeout):
        return _attribute(failure, "request", httpx.Request)
    lost = _attribute(failure, "exc", object) if _bare(failure) else None
    if isinstance(lost, httpx.TransportError):
        try:
            return lost.request
        except RuntimeError:  # httpx raises where the error carries no request
            return None
    return None


def _sent_again(request: httpx.Request) -> bool:
    """Whether `request` may be sent again after a server error or a lost answer: it's the same
    made twice, or it makes what GitHub won't make a second of."""
    return request.method in SAFE_TWICE or _minting(request) or _made_once(request)


def _made_once(request: httpx.Request) -> bool:
    """Whether `request` makes what GitHub won't make a second of: sent again, it's made or
    refused."""
    return request.method == "POST" and _ONCE.match(request.url.path) is not None


def _minting(request: httpx.Request) -> bool:
    """Whether `request` gets an installation token, which githubkit makes before the request it's
    for, inside the same call."""
    return request.method == "POST" and request.url.path.endswith(_TOKEN)


def _busy(status: int, failure: RequestFailed) -> bool:
    """Whether GitHub refused a write only because what it changes is still changing, as its 422
    says, `STILL_CHANGING`, or a 409. A bare 422,
    as it gives an archive moments after a create, isn't taken so: no plan archives a repo it
    made."""
    text = failure.response.text
    return status == 409 or (status == 422 and any(each in text for each in STILL_CHANGING))


def _attribute[T](failure: GitHubException, name: str, kind: type[T]) -> T:
    """`failure`'s attribute `name`, which githubkit's exceptions don't type, as a `kind`."""
    untyped: Any = failure
    return cast(T, getattr(untyped, name))


def _bare(failure: GitHubException) -> bool:
    """Whether `failure` is githubkit's bare request error, which only wraps another."""
    return type(failure) is RequestError

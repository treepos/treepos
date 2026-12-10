"""Every call to GitHub, made one way: a failure is an `ApiError`, which says whether its request
was tried again on an answer it may already have been carried out on (`ApiError.retried`), and a
rate limit not waited out says when it resets."""

import json
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any, cast

from githubkit import GitHub
from githubkit.exception import GitHubException, RateLimitExceeded, RequestFailed
from githubkit.versions import RestVersionSwitcher
from pydantic import ValidationError

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.retrying import Retrying, unwrapped

PER_PAGE = 100  # GitHub's largest page, so a list takes the fewest calls


class Transport:
    """A githubkit client, which every kind's client calls GitHub through."""

    def __init__(self, github: GitHub[Any]) -> None:
        self._github = github

    @property
    def rest(self) -> RestVersionSwitcher:
        """githubkit's REST namespaces, called through `call` or `send`."""
        return self._github.rest

    def send[T](self, call: Callable[[], T]) -> T:
        """A write whose body githubkit checks before sending it: a value the body can't hold is an
        `ApiError`, as a refusal of GitHub's own is."""
        try:
            return self.call(call)
        except ValidationError as error:
            first = error.errors()[0]
            raise ApiError(
                f"GitHub's API takes no {first['input']!r} for {first['loc'][0]}"
            ) from error

    def call[T](self, call: Callable[[], T]) -> T:
        """`call`'s answer, or its failure as an `ApiError`."""
        try:
            return call()
        except GitHubException as error:
            raise self._refusal(unwrapped(error)) from error

    def _refusal(self, failure: GitHubException) -> ApiError:
        """`failure` as an `ApiError`: one getting an installation token, as itself."""
        retried = self._retried()
        if isinstance(failure, RateLimitExceeded):
            resets = datetime.now(UTC) + failure.retry_after
            said = _message(failure.response.text)
            return ApiError(
                f"GitHub rate limited it until {resets:%H:%M:%S} UTC: {said}",
                status=failure.response.status_code,
                retried=retried,
            )
        if isinstance(failure, RequestFailed):
            response = failure.response
            return ApiError(
                f"GitHub answered {response.status_code}: {_message(response.text)}",
                status=response.status_code,
                retried=retried,
            )
        return ApiError(f"GitHub's answer never came: {failure}", retried=retried)

    def _retried(self) -> bool:
        """Whether the request that just failed was tried again on an answer it may already have
        been carried out on, as the client's policy recorded it."""
        policy = self._github.config.auto_retry
        return isinstance(policy, Retrying) and policy.retried


def _message(text: str) -> str:
    """GitHub's own message from an error's body, with each reason its `errors` gives, such as a
    422's, or the body itself."""
    try:
        body = json.loads(text)
    except ValueError:
        return text
    if not isinstance(body, dict):
        return text
    answer = cast(dict[str, object], body)
    reasons = [_reason(each) for each in _listed(answer.get("errors"))]
    message = str(answer.get("message", text))
    return f"{message}: {'; '.join(reasons)}" if reasons else message


def _listed(errors: object) -> list[object]:
    return list(cast(list[object], errors)) if isinstance(errors, list) else []


def _reason(error: object) -> str:
    """One of GitHub's reasons: its message, or else its field and code."""
    if isinstance(error, str):
        return error
    if not isinstance(error, dict):
        return str(error)
    detail = cast(dict[str, object], error)
    if isinstance(message := detail.get("message"), str):
        return message
    return " ".join(str(detail[key]) for key in ("field", "code") if key in detail) or str(detail)

"""The errors a test makes GitHub answer with: each carries the status GitHub gives and says so."""

import pytest

from tests.support.api_errors import bad_gateway, forbidden, not_found, retried, unprocessable
from treepos.adapters.github_api.api.errors import ApiError


@pytest.mark.parametrize(
    ("error", "status", "says"),
    [
        (bad_gateway(), 502, "GitHub answered 502: Bad Gateway"),
        (not_found(), 404, "GitHub answered 404: Not Found"),
        (forbidden(), 403, "GitHub answered 403: Forbidden"),
        (unprocessable(), 422, "GitHub answered 422: Validation Failed"),
    ],
    ids=["bad gateway", "not found", "forbidden", "unprocessable"],
)
def test_an_error_has_githubs_status_and_says_what_github_answered(
    error: ApiError, status: int, says: str
) -> None:
    assert (error.status, str(error)) == (status, says)


def test_only_an_error_after_a_try_again_says_it_was_retried() -> None:
    error = retried(404)
    assert (error.status, error.retried, not_found().retried) == (404, True, False)


def test_an_unprocessable_write_says_the_reason_github_gives() -> None:
    assert str(unprocessable("name already exists")) == "GitHub answered 422: name already exists"

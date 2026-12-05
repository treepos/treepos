"""The errors a test makes GitHub answer with: each carries the status GitHub gives and says so."""

import pytest

from tests.support.api_errors import bad_gateway, conflict, forbidden, not_found, unprocessable
from treepos.adapters.github_api.api import ApiError


@pytest.mark.parametrize(
    ("error", "status", "says"),
    [
        (bad_gateway(), 502, "GitHub answered 502: Bad Gateway"),
        (not_found(), 404, "GitHub answered 404: Not Found"),
        (forbidden(), 403, "GitHub answered 403: Forbidden"),
        (conflict(), 409, "GitHub answered 409: Conflict"),
        (unprocessable(), 422, "GitHub answered 422: Validation Failed"),
    ],
    ids=["bad gateway", "not found", "forbidden", "conflict", "unprocessable"],
)
def test_an_error_has_githubs_status_and_says_what_github_answered(
    error: ApiError, status: int, says: str
) -> None:
    assert (error.status, str(error)) == (status, says)


def test_an_unprocessable_write_says_the_reason_github_gives() -> None:
    assert str(unprocessable("name already exists")) == "GitHub answered 422: name already exists"

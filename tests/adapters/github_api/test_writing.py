"""How a writer makes a write: a refusal is a `WriteRefused`, unless it was tried again and done."""

from collections.abc import Callable

import pytest
from tests.support.api_errors import not_found, retried

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.writing import Done, gone, write
from treepos.ports.github import WriteRefused

WHAT = "team devs in acme"


def refusing(error: ApiError) -> Callable[[], None]:
    def call() -> None:
        raise error

    return call


def test_a_write_github_takes_is_made() -> None:
    made: list[bool] = []
    write(WHAT, lambda: made.append(True))
    assert made == [True]


def test_a_refusal_is_a_write_refused_naming_what_it_was_to_write() -> None:
    with pytest.raises(WriteRefused, match=r"^team devs in acme: GitHub answered 404"):
        write(WHAT, refusing(not_found()), done=gone)


def test_a_refusal_after_it_was_tried_again_is_done_where_done_says_so() -> None:
    write(WHAT, refusing(retried(404)), done=gone)


@pytest.mark.parametrize("done", [None, gone], ids=["nothing to read back", "not gone"])
def test_a_refusal_after_it_was_tried_again_is_refused_unless_done(done: Done | None) -> None:
    with pytest.raises(WriteRefused, match="502"):
        write(WHAT, refusing(retried(502)), done=done)

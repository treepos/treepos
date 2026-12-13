"""What the sandbox tests share, where it needs no sandbox: telling a write GitHub refused from
one it took."""

import pytest

from tests.support.sandbox import refused
from treepos.adapters.github_api.api.errors import ApiError
from treepos.ports.github import WriteRefused


def _answered(status: int | None, *, retried: bool = False) -> None:
    try:
        raise ApiError("GitHub answered", status=status, retried=retried)
    except ApiError as error:
        raise WriteRefused("the write") from error


@pytest.mark.parametrize("status", [400, 422])
def test_a_write_github_answers_as_invalid_is_refused(status: int) -> None:
    assert refused(lambda: _answered(status))


def test_a_write_github_takes_isnt_refused() -> None:
    assert not refused(lambda: None)


@pytest.mark.parametrize(
    ("status", "retried"),
    [(403, False), (409, False), (502, False), (None, False), (422, True)],
    ids=["forbidden", "busy", "github's fault", "no answer", "tried again"],
)
def test_any_other_failure_is_raised(status: int | None, retried: bool) -> None:
    with pytest.raises(WriteRefused):
        refused(lambda: _answered(status, retried=retried))


def test_a_refusal_github_didnt_answer_is_raised() -> None:
    def refuses() -> None:
        raise WriteRefused("the owner isn't known")

    with pytest.raises(WriteRefused):
        refused(refuses)

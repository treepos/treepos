"""How a writer makes a write: one GitHub refuses, or whose answer never came, so that it may or
may not have been made, is a `WriteRefused`; the next plan reads what's there. A write the client
tried again may already have been carried out the first time (`ApiError.retried`), so one GitHub
then refuses is done if what it was to make reads back: a delete answering that there's nothing
there (`gone`), a rename whose new name the writer reads, or a create, which GitHub refuses as
taken where it was made, whose writer reads back what it sent."""

from collections.abc import Callable

from treepos.adapters.github_api.api.errors import NOT_FOUND, ApiError
from treepos.ports.github import WriteRefused

type Done = Callable[[ApiError], bool]


def write(what: str, call: Callable[[], None], *, done: Done | None = None) -> None:
    """`call` made, or a `WriteRefused` naming `what`, unless it was tried again and `done`."""
    try:
        call()
    except ApiError as error:
        if not (error.retried and done is not None and done(error)):
            raise WriteRefused(f"{what}: {error}") from error


def gone(error: ApiError) -> bool:
    """Whether a delete GitHub tried again then refused had already been carried out."""
    return error.status == NOT_FOUND

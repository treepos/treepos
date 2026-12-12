"""A list of named things written in place: each handle once, or an error naming it."""

import pytest
from pydantic import ValidationError

from treepos.framework.named import Named
from treepos.framework.spec import Spec


class Entry(Spec):
    handle: str
    size: int = 0


class Holder(Spec):
    entries: Named[Entry] = ()


def test_entries_with_handles_of_their_own_read_in_order() -> None:
    read = Holder.model_validate({"entries": [{"handle": "b"}, {"handle": "a"}]})
    assert [e.handle for e in read.entries] == ["b", "a"]


def test_a_handle_written_twice_is_a_duplicate_entry_whatever_else_differs() -> None:
    with pytest.raises(ValidationError, match="'a' is written twice") as raised:
        Holder.model_validate({"entries": [{"handle": "a"}, {"handle": "a", "size": 2}]})
    [error] = raised.value.errors()
    assert (error["type"], error["loc"]) == ("duplicate_entry", ("entries",))

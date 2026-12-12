"""The envelope: its fields, and the handle a kind's role needs."""

from typing import Any

import pytest
from pydantic import ValidationError

from treepos.framework.envelope import envelope_for
from treepos.framework.spec import Spec


class Thing(Spec):
    name: str = "x"


def written(**fields: Any) -> dict[str, Any]:
    envelope: dict[str, Any] = {"kind": "thing", "spec": {}}
    return envelope | fields


def test_a_role_that_needs_a_handle_reads_it() -> None:
    envelope = envelope_for("Thing", Thing, needs_handle=True)
    assert envelope.model_validate(written(handle="t")).handle == "t"


@pytest.mark.parametrize("handle", [{}, {"handle": None}], ids=["left out", "null"])
def test_a_role_that_needs_a_handle_refuses_one_left_out(handle: dict[str, None]) -> None:
    envelope = envelope_for("Thing", Thing, needs_handle=True)
    with pytest.raises(ValidationError, match="handle"):
        envelope.model_validate(written(**handle))


def test_any_other_role_may_leave_it_out() -> None:
    envelope = envelope_for("Thing", Thing, needs_handle=False)
    assert envelope.model_validate(written()).handle is None


@pytest.mark.parametrize("field", ["handle", "description"])
def test_an_optional_field_written_as_null_is_left_out(field: str) -> None:
    envelope = envelope_for("Thing", Thing, needs_handle=False)
    assert getattr(envelope.model_validate(written(**{field: None})), field) is None
    assert "default" not in envelope.model_json_schema()["properties"][field]


def test_nothing_else_stands_beside_the_envelope() -> None:
    envelope = envelope_for("Thing", Thing, needs_handle=False)
    with pytest.raises(ValidationError, match="metadata"):
        envelope.model_validate(written(metadata={}))

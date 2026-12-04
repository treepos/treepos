"""The envelope: its fields, and the handle a kind's role needs."""

from typing import Any

import pytest
from pydantic import ValidationError

from treepos.framework.envelope import envelope_for
from treepos.framework.spec import Spec


class Thing(Spec):
    name: str = "x"


def written(**fields: Any) -> dict[str, Any]:
    envelope: dict[str, Any] = {"kind": "thing", "version": "0.1.0", "spec": {}}
    return envelope | fields


def test_a_role_that_needs_a_handle_reads_it() -> None:
    envelope = envelope_for("Thing0_1", Thing, needs_handle=True)
    assert envelope.model_validate(written(handle="t")).handle == "t"


def test_a_role_that_needs_a_handle_refuses_one_left_out() -> None:
    envelope = envelope_for("Thing0_1", Thing, needs_handle=True)
    with pytest.raises(ValidationError, match="handle"):
        envelope.model_validate(written())


def test_any_other_role_may_leave_it_out() -> None:
    envelope = envelope_for("Thing0_1", Thing, needs_handle=False)
    assert envelope.model_validate(written()).handle is None


@pytest.mark.parametrize("field", ["handle", "description"])
def test_an_optional_field_is_left_out_never_null(field: str) -> None:
    envelope = envelope_for("Thing0_1", Thing, needs_handle=False)
    with pytest.raises(ValidationError, match="leave it out rather than writing null"):
        envelope.model_validate(written(**{field: None}))
    written_as = envelope.model_json_schema()["properties"][field]
    assert "anyOf" not in written_as  # no null beside it
    assert "default" not in written_as


def test_nothing_else_stands_beside_the_envelope() -> None:
    envelope = envelope_for("Thing0_1", Thing, needs_handle=False)
    with pytest.raises(ValidationError, match="metadata"):
        envelope.model_validate(written(metadata={}))

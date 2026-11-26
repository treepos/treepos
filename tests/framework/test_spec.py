"""What every spec is: strict, frozen, and closed to fields it doesn't define."""

import pytest
from pydantic import ValidationError

from treepos.framework.spec import Spec


class Sized(Spec):
    size: int
    label: str = ""


@pytest.mark.parametrize(
    ("fields", "problem"),
    [({"size": "2"}, "valid integer"), ({"size": 2, "label": 22}, "valid string")],
    ids=["a string for a number", "a number for a string"],
)
def test_a_value_of_the_wrong_type_is_never_coerced(
    fields: dict[str, object], problem: str
) -> None:
    with pytest.raises(ValidationError, match=problem):
        Sized.model_validate(fields)


def test_a_field_it_doesnt_define_is_refused() -> None:
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        Sized.model_validate({"size": 2, "colour": "red"})


def test_it_cant_be_changed_once_read() -> None:
    sized = Sized(size=2)
    with pytest.raises(ValidationError, match="frozen"):
        sized.size = 3  # pyright: ignore[reportAttributeAccessIssue]

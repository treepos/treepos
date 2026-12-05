"""A field of several things refuses what's none of them as one problem saying what it holds."""

from typing import Annotated

import pytest
from pydantic import ValidationError

from treepos.framework.one_of import one_of
from treepos.framework.spec import Spec
from treepos.framework.written import TEXT, WHOLE_NUMBER


class Holder(Spec):
    value: Annotated[str | int, one_of(TEXT, WHOLE_NUMBER)]


def test_a_value_any_of_them_takes_is_held() -> None:
    assert (Holder(value="x").value, Holder(value=3).value) == ("x", 3)


def test_a_value_none_of_them_takes_is_one_problem_saying_what_the_field_holds() -> None:
    with pytest.raises(ValidationError) as raised:
        Holder.model_validate({"value": [1]})
    [problem] = raised.value.errors()
    assert (problem["loc"], str(problem.get("ctx", {}).get("error"))) == (
        ("value",),
        "is text or a whole number, not a list",
    )

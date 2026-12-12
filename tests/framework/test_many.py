"""A list in config, held as a tuple."""

import pytest
from pydantic import ValidationError

from treepos.framework.many import Many
from treepos.framework.spec import Spec


class Tagged(Spec):
    tags: Many[str] = ()


def test_a_list_in_config_is_held_as_a_tuple_repeats_and_all() -> None:
    assert Tagged.model_validate({"tags": ["a", "b", "a"]}).tags == ("a", "b", "a")
    assert Tagged().tags == ()


def test_its_items_stay_strict() -> None:
    with pytest.raises(ValidationError, match="valid string"):
        Tagged.model_validate({"tags": [22]})

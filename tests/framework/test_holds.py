"""Where a model holds objects, read from its type and from its values."""

from typing import Annotated

import pytest

from treepos.core.paths import FieldPath
from treepos.framework.errors import DefinitionError
from treepos.framework.holds import Held, Holds, held_in, held_kinds
from treepos.framework.many import Many
from treepos.framework.spec import Spec


class Bed(Spec):
    plants: Annotated[Many[Held], Holds("plant")] = ()


class Garden(Spec):
    beds: Many[Bed] = ()
    tree: Annotated[Held | None, Holds("tree", "shrub")] = None


def test_a_types_held_kinds_include_those_of_the_models_it_holds() -> None:
    assert held_kinds(Garden) == {"plant", "tree", "shrub"}


def test_a_models_values_give_each_held_object_and_where_it_is() -> None:
    garden = Garden.model_validate(
        {"beds": [{"plants": [{"kind": "plant"}]}, {}], "tree": {"kind": "tree"}}
    )
    assert [(str(at), holds.kinds, held) for at, holds, held in held_in(garden)] == [
        ("beds[0].plants[0]", ("plant",), {"kind": "plant"}),
        ("tree", ("tree", "shrub"), {"kind": "tree"}),
    ]
    assert list(held_in(Garden())) == []
    assert all(isinstance(at, FieldPath) for at, _, _ in held_in(garden))


class InASet(Spec):
    beds: frozenset[Bed] = frozenset()


class Twice(Spec):
    plants: Annotated[Many[Held], Holds("plant"), Holds("tree")] = ()


@pytest.mark.parametrize(
    ("model", "problem"),
    [(InASet, "keeps objects in a set"), (Twice, "says what it holds twice")],
)
def test_a_model_holding_objects_where_nothing_reads_them_is_refused(
    model: type[Spec], problem: str
) -> None:
    with pytest.raises(DefinitionError, match=problem):
        held_kinds(model)

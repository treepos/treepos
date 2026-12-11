"""Where a model holds objects, read from its type and from its values."""

from typing import Annotated

import pytest
from pydantic import Field

from treepos.core.paths import FieldPath
from treepos.framework.errors import DefinitionError
from treepos.framework.holds import Held, Holds, held_in, holding_fields
from treepos.framework.many import Many
from treepos.framework.spec import Spec


class Bed(Spec):
    plants: Annotated[Many[Held], Holds("plant")] = ()


class Garden(Spec):
    beds: Many[Bed] = ()
    tree: Annotated[Held | None, Holds("tree", "shrub")] = None


class Tulip(Spec):
    bulbs: Annotated[Many[Held], Holds("bulb")] = ()


class Rose(Spec):
    bulbs: Annotated[Many[Held], Holds("seed")] = ()


class Either(Spec):
    flower: Tulip | Rose | None = None


def test_a_path_holding_different_kinds_by_its_type_is_refused() -> None:
    with pytest.raises(DefinitionError, match=r"flower.bulbs holds different kinds"):
        holding_fields(Either)


def test_a_models_values_give_each_held_object_and_where_it_is() -> None:
    garden = Garden.model_validate(
        {"beds": [{"plants": [{"kind": "plant"}]}, {}], "tree": {"kind": "tree"}}
    )
    assert [(str(at), field, holds.kinds, held) for at, field, holds, held in held_in(garden)] == [
        ("beds[0].plants[0]", "beds.plants", ("plant",), {"kind": "plant"}),
        ("tree", "tree", ("tree", "shrub"), {"kind": "tree"}),
    ]
    assert all(isinstance(at, FieldPath) for at, _, _, _ in held_in(garden))


def test_a_model_holding_nothing_gives_no_held_object() -> None:
    assert list(held_in(Garden())) == []


def test_a_models_fields_holding_objects_are_named_by_their_paths() -> None:
    assert {path: holds.kinds for path, holds in holding_fields(Garden).items()} == {
        "beds.plants": ("plant",),
        "tree": ("tree", "shrub"),
    }


class Cabinet(Spec):
    by_name: dict[str, Held]


class Empty(Spec):
    plants: Annotated[Many[Held], Holds()] = ()


class InASet(Spec):
    beds: frozenset[Bed] = frozenset()


class Twice(Spec):
    plants: Annotated[Many[Held], Holds("plant"), Holds("tree")] = ()


@pytest.mark.parametrize(
    ("model", "problem"),
    [
        (InASet, "keeps objects in a set"),
        (Cabinet, "keeps objects in a mapping"),
        (Twice, "says what it holds twice"),
        (Empty, "Empty.plants holds no kinds"),
    ],
)
def test_a_model_holding_objects_where_nothing_reads_them_is_refused(
    model: type[Spec], problem: str
) -> None:
    with pytest.raises(DefinitionError, match=problem):
        holding_fields(model)


class Key(Spec):
    from_: Annotated[Held, Holds("secret")] = Field(alias="from")


class Ring(Spec):
    keys: Many[Key] = ()


def test_a_field_is_named_as_config_writes_it_by_its_alias_where_it_has_one() -> None:
    ring = Ring.model_validate({"keys": [{"from": {"kind": "secret"}}]})
    assert [(str(at), field) for at, field, _, _ in held_in(ring)] == [
        ("keys[0].from", "keys.from")
    ]
    assert set(holding_fields(Ring)) == {"keys.from"}

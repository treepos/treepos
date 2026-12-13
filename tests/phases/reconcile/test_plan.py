"""A plan's operations, each known by an ID from its position."""

from treepos.phases.reconcile.plan import operation_id


def test_an_operations_id_is_its_position_counted_from_1() -> None:
    assert [operation_id(position) for position in range(3)] == [1, 2, 3]

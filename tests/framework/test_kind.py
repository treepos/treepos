"""A kind's role, and the contract an implementation's name says it fills."""

import pytest

from treepos.framework.kind import Kind, Role, Version
from treepos.framework.spec import Spec


@pytest.mark.parametrize(
    ("role", "needs"),
    [
        (Role.OBJECT, True),
        (Role.REF, True),
        (Role.ENTRY, False),
        (Role.VALUE, False),
        (Role.CONTRACT, False),
    ],
)
def test_objects_and_refs_need_a_handle_and_nothing_else_does(role: Role, needs: bool) -> None:
    assert role.needs_handle is needs


@pytest.mark.parametrize(
    ("name", "contract"), [("revision/branch", "revision"), ("revision", None), ("team", None)]
)
def test_an_implementation_is_named_for_the_contract_it_fills(
    name: str, contract: str | None
) -> None:
    version = Version[Spec, Spec](line="0.1", spec=Spec)
    kind = Kind(name=name, role=Role.VALUE, model=Spec, versions=(version,))
    assert kind.implements == contract

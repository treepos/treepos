"""Claims: no GitHub object is wanted by two objects in the tree (research's I2).

Each object claims its address, and each former address it may still be under, from
`previously`. Two claims of one are both errors, each naming the other, until one is removed.

An object of a type with unowned addresses, such as a repo, whose own is live by its marks, takes no
other, so it claims only the name that one has and the name it wants for it. It keeps the name that
one has: there, only the newcomers are errors.
"""

from collections.abc import Mapping, Sequence
from typing import Any

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.framework.tree import Wanted

type Claim = tuple[str, str, bool]  # an object type's name, an address, and whether it's former


def claimed_twice(
    wanted: Sequence[Wanted[Any]], live: Mapping[str, Mapping[str, Any]]
) -> tuple[Finding, ...]:
    """An error for each claim of what another object claims too, but for one that keeps it; `live`
    is the live objects of each type read, by address."""
    claims: dict[Claim, list[int]] = {}
    kept: set[tuple[Claim, int]] = set()
    for index, each in enumerate(wanted):
        type, address, former = each.type, each.type.address(each.model), each.former
        claims.setdefault((type.name, address, False), []).append(index)
        own = live.get(type.name, {}).get(address)
        if own is not None and type.unowned is not None:
            former = (type.unowned(own), type.unowned(each.model))
            kept.add(((type.name, former[0], True), index))
        for at in dict.fromkeys(former):  # once each, however often it's written
            claims.setdefault((type.name, at, True), []).append(index)
    return tuple(
        _finding(claim, wanted, index, [other for other in claimants if other != index])
        for claim, claimants in claims.items()
        if len(claimants) > 1
        for index in claimants
        if (claim, index) not in kept
    )


def _finding(claim: Claim, wanted: Sequence[Wanted[Any]], index: int, others: list[int]) -> Finding:
    type_name, address, _ = claim
    other = ", ".join(str(wanted[each].node) for each in others)
    params = {"type": type_name, "address": address, "other": other}
    return Finding(Code.NAME_CLAIMED_TWICE, wanted[index].node, params)

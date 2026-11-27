"""Claims: no GitHub object is wanted by two objects in the tree (research's I2).

Each object claims its address, and each former address it may still be under, from
`previously`. Teams carry no marks to say which came first, so two claims of one are both
errors, each naming the other, until one is removed.
"""

from collections.abc import Sequence
from typing import Any

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.framework.tree import Wanted

type Claim = tuple[str, str, bool]  # an object type's name, an address, and whether it's former


def claimed_twice(wanted: Sequence[Wanted[Any]]) -> tuple[Finding, ...]:
    claims: dict[Claim, list[int]] = {}
    for index, each in enumerate(wanted):
        claims.setdefault((each.type.name, each.type.address(each.model), False), []).append(index)
        for former in dict.fromkeys(each.former):  # once each, however often it's written
            claims.setdefault((each.type.name, former, True), []).append(index)
    return tuple(
        _finding(claim, wanted, index, [other for other in claimants if other != index])
        for claim, claimants in claims.items()
        if len(claimants) > 1
        for index in claimants
    )


def _finding(claim: Claim, wanted: Sequence[Wanted[Any]], index: int, others: list[int]) -> Finding:
    type_name, address, _ = claim
    other = ", ".join(str(wanted[each].node) for each in others)
    params = {"type": type_name, "address": address, "other": other}
    return Finding(Code.NAME_CLAIMED_TWICE, wanted[index].node, params)

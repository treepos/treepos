"""Claims: no GitHub object is wanted by two objects in the tree (research's I2).

Each object claims its address, and each former address it may still be under, from
`previously`. Of two claims of one, at most one is kept, and each other is an error, until it's
removed. The object in a node above every other claimant's keeps it, so a node never holds one above
by claiming what's there. Where no node is above the rest, nobody does.

An object of a type with unowned addresses, such as a repo, whose own is live by its marks, takes no
other, so it claims only the name that one has and the name it wants for it. It keeps the name that
one has, whatever node claims it too.
"""

from collections.abc import Mapping, Sequence
from typing import Any

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.paths import NodePath
from treepos.framework.tree import Wanted

type Claim = tuple[str, str, bool]  # an object type's name, an address, and whether it's former


def claimed_twice(
    wanted: Sequence[Wanted[Any]], live: Mapping[str, Mapping[str, Any]]
) -> tuple[Finding, ...]:
    """An error for each claim of what another object claims too, but for one that keeps it; `live`
    is the live objects of each type read, by address."""
    claims: dict[Claim, list[int]] = {}
    has: dict[Claim, int] = {}  # the object whose own live one has the name claimed
    for index, each in enumerate(wanted):
        type, address, former = each.type, each.type.address(each.model), each.former
        claims.setdefault((type.name, address, False), []).append(index)
        own = live.get(type.name, {}).get(address)
        if own is not None and type.unowned is not None:
            former = (type.unowned(own), type.unowned(each.model))
            has[type.name, former[0], True] = index
        for at in dict.fromkeys(former):  # once each, however often it's written
            claims.setdefault((type.name, at, True), []).append(index)
    found: list[Finding] = []
    for claim, claimants in claims.items():
        nodes = {index: wanted[index].node for index in claimants}
        keeper = has.get(claim, _highest(nodes))
        found += (_finding(claim, nodes, index) for index in claimants if index != keeper)
    return tuple(found)


def _highest(nodes: Mapping[int, NodePath]) -> int | None:
    """The claimant whose node is above every other's, if one is: the only one, where it's alone."""
    for index, node in nodes.items():
        if all(node.is_above(other) for each, other in nodes.items() if each != index):
            return index
    return None


def _finding(claim: Claim, nodes: Mapping[int, NodePath], index: int) -> Finding:
    """The error for a claimant, which names the others, unless one is in a node above, which
    whoever writes this one may not be able to see."""
    type_name, address, _ = claim
    node = nodes[index]
    others = [other for each, other in nodes.items() if each != index]
    if any(other.is_above(node) for other in others):
        problem = "can't be claimed here: another claims it"
    else:
        problem = f"is claimed here and by {', '.join(map(str, others))}: one must go"
    params = {"type": type_name, "address": address, "problem": problem}
    return Finding(Code.NAME_CLAIMED_TWICE, node, params)

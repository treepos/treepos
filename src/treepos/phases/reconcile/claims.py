"""Claims: no GitHub object is wanted by two objects in the tree (research's I2).

Each object claims the address it wants, and the live one it would be paired with under another:
its own, or one under a former address. Of two claims of one, at most one is kept, and each other is
an error, until it's removed. The object whose own the live one surely is keeps it, whatever node
claims it too. Where it's nobody's, one that wants the address comes before one that's only leaving
it, and then the object in a node above every other's, so a node never holds one above by claiming
what's there. Where no node is above the rest, nobody does.
"""

from collections.abc import Mapping, Sequence
from enum import IntEnum
from typing import Any

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.paths import NodePath
from treepos.framework.tree import Wanted
from treepos.phases.reconcile.pairing import paired


class By(IntEnum):
    """What an object claims an address by, the strongest first."""

    OWN = 1
    ADDRESS = 2
    FORMER = 3


def claimed_twice(
    wanted: Sequence[Wanted[Any]], live: Mapping[str, Mapping[str, Any]]
) -> tuple[Finding, ...]:
    """An error for each claim of what another object claims too, but for one that keeps it; `live`
    is the live objects of each type read, by address."""
    claims: dict[tuple[str, str], dict[int, By]] = {}
    for index, each in enumerate(wanted):
        for address, by in _claims(each, live.get(each.type.name, {})).items():
            claims.setdefault((each.type.name, address), {})[index] = by
    found: list[Finding] = []
    for claim, claimants in claims.items():
        nodes = {index: wanted[index].node for index in claimants}
        best = min(claimants.values())
        keeper = _highest({i: nodes[i] for i, by in claimants.items() if by is best})
        found += (_finding(claim, nodes, index) for index in claimants if index != keeper)
    return tuple(found)


def _claims(w: Wanted[Any], live: Mapping[str, Any]) -> dict[str, By]:
    """Each address `w` claims, and what by. One it isn't sure is its own it claims as it does the
    address it wants, so another claiming it too is an error."""
    claims = {w.type.address(w.model): By.ADDRESS}
    if w.own is not None:
        return claims | {w.own.address: By.OWN if w.own.sure else By.ADDRESS}
    at = paired(w, live)
    return claims if at is None or at in claims else claims | {at: By.FORMER}


def _highest(nodes: Mapping[int, NodePath]) -> int | None:
    """The claimant whose node is above every other's, if one is: the only one, where it's alone."""
    for index, node in nodes.items():
        if all(node.is_above(other) for each, other in nodes.items() if each != index):
            return index
    return None


def _finding(claim: tuple[str, str], nodes: Mapping[int, NodePath], index: int) -> Finding:
    """The error for a claimant, which names the others, unless one is in a node above, which
    whoever writes this one may not be able to see."""
    type_name, address = claim
    node = nodes[index]
    others = list(dict.fromkeys(other for each, other in nodes.items() if each != index))
    if any(other.is_above(node) for other in others):
        problem = "can't be claimed here: another claims it"
    elif others == [node]:
        problem = "is claimed by more than one entry here, as its name or one it still has: one"
        problem += " must go"
    else:
        elsewhere = ", ".join(str(other) for other in others if other != node)
        problem = f"is claimed here and by {elsewhere}: one must go"
    params = {"type": type_name, "address": address, "problem": problem}
    return Finding(Code.NAME_CLAIMED_TWICE, node, params)

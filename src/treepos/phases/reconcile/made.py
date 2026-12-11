"""What GitHub makes by itself as the plan runs, as the account it's applied as, such as a team's
creator: it's live too, once the operation that makes it has run, and is changed or removed."""

from collections.abc import Mapping, Sequence
from typing import Any

from treepos.framework.object_type import ObjectType
from treepos.framework.tree import Wanted
from treepos.phases.reconcile.live import Live


def made(
    planning: Sequence[Wanted[Any]],
    diffs: Sequence[tuple[Any, ...]],
    account: int,
    live: Live,
    types: Mapping[str, ObjectType[Any, Any]],
) -> Live:
    """`live`, with what GitHub makes by itself as `diffs` run as `account`, of each type read;
    `live` itself where it makes nothing."""
    making = [
        (name, each)
        for w, ops in zip(planning, diffs, strict=True)
        for op in ops
        for name, each in w.type.alongside(op, account, live)
        if name in live
    ]
    if not making:
        return live
    grown = {name: dict(found) for name, found in live.items()}
    for name, each in making:
        grown[name][types[name].address(each)] = each
    return grown

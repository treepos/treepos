"""Pairing: the live object a wanted one is, by address.

It's the one under its own address, or else one under a former address from `previously`, its own
first where it has one. No two wanted objects are paired with one: `claims.py` makes that an error.
"""

from collections.abc import Mapping
from typing import Any

from treepos.framework.tree import Wanted


def paired(w: Wanted[Any], live: Mapping[str, Any]) -> str | None:
    """The address of the live object `w` is, of its type's, if there is one."""
    address = w.type.address(w.model)
    own = () if w.own is None or w.own.address not in w.former else (w.own.address,)
    return next((at for at in (address, *own, *w.former) if at in live), None)

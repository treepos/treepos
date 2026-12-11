"""The mark properties an org defines, of its custom properties: none of them, or all, as
`DEFINITIONS` says. Anything else was changed by hand, which is never read as none (I6)."""

from collections.abc import Iterable, Mapping

from treepos.github.mark_properties.definitions import DEFINITIONS, Definition
from treepos.github.mark_properties.model import ADDRESS, MarkProperties


class ChangedByHand(Exception):
    """Which mark properties are missing, or defined otherwise."""


def as_read(defined: Iterable[Definition]) -> Mapping[str, MarkProperties]:
    found = {each.name: each for each in defined}
    if not any(d.name in found for d in DEFINITIONS):
        return {}
    if changed := [d.name for d in DEFINITIONS if found.get(d.name) != d]:
        raise ChangedByHand(
            f"mark properties {', '.join(changed)} are missing or defined otherwise"
        )
    return {ADDRESS: MarkProperties()}

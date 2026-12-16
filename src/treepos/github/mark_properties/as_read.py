"""The mark properties an org defines, of the custom properties it lists: none of treepos's, or
all, as `DEFINITIONS` says. Anything else was changed by hand, which is never read as none (I6)."""

from treepos.framework.object_type import Unreadable
from treepos.github.mark_properties.definitions import DEFINITIONS
from treepos.github.mark_properties.model import MarkProperties


def as_read(live: MarkProperties) -> MarkProperties:
    found = {each.name: each for each in live.defined}
    if not any(d.name in found for d in DEFINITIONS):
        return MarkProperties()
    if changed := [d.name for d in DEFINITIONS if found.get(d.name) != d]:
        raise Unreadable(f"mark properties {', '.join(changed)} are missing or defined otherwise")
    return MarkProperties(DEFINITIONS)

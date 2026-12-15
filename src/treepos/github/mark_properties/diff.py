"""The mark properties' diff: defined where they aren't, and nothing where they are."""

from treepos.framework.run import Run
from treepos.github.mark_properties.model import MarkProperties
from treepos.github.mark_properties.operations import DefineMarkProperties


def diff(desired: MarkProperties, live: MarkProperties | None) -> tuple[DefineMarkProperties, ...]:
    return (DefineMarkProperties(desired.defined),) if live is None or not live.defined else ()


def remove(live: object, run: Run) -> tuple[DefineMarkProperties, ...]:
    """Never: undefining them would clear every repo's marks, so they stay once defined."""
    return ()

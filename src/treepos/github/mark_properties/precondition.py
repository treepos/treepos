"""The definition's precondition, re-checked just before it's written: none defined yet."""

from collections.abc import Mapping

from treepos.github.mark_properties.model import MarkProperties
from treepos.github.mark_properties.operations import MarkPropertiesOperation


def unmet(operation: MarkPropertiesOperation, live: Mapping[str, MarkProperties]) -> str | None:
    return "the org defines treepos's mark properties already" if live else None

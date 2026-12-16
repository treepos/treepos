"""What a plan holds for the mark properties: defining them, as data."""

from dataclasses import dataclass

from treepos.github.mark_properties.model import Definition


@dataclass(frozen=True)
class DefineMarkProperties:
    """Each of these defined, in an org that defines none of treepos's."""

    definitions: tuple[Definition, ...]


type MarkPropertiesOperation = DefineMarkProperties

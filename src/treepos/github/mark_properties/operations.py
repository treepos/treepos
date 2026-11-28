"""What a plan holds for the mark properties: defining them, as data."""

from dataclasses import dataclass


@dataclass(frozen=True)
class DefineMarkProperties:
    """Every mark property defined, in an org that defines none."""


type MarkPropertiesOperation = DefineMarkProperties

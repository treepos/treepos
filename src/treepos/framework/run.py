"""What a run knows that no object in the tree says: the ID the tree's marks name it by, which its
runner object declares. A part or a type's hook that needs a fact of the run is given this one
value, so a new fact is a field here."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Run:
    tree_id: str

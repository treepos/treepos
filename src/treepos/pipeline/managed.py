"""Which live objects a run's tree manages, as each object type says: what an adapter is told to
read in full."""

from typing import Any

from treepos.catalogue import OBJECT_TYPES
from treepos.framework.run import Run
from treepos.ports.github import Managed


def managed_by(run: Run) -> Managed:
    def managed(type_name: str, live: Any) -> bool:
        return OBJECT_TYPES[type_name].managed(live, run)

    return managed

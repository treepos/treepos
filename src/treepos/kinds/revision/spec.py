"""What every revision provides: a commit to read, resolved when the tree is built."""

from treepos.core.files import Revision
from treepos.framework.spec import Spec


class RevisionSpec(Spec):
    """The contract's fields, of which there are none beyond the envelope's."""

    def revision(self) -> Revision:
        """Which version of the repo is read. Each implementation says how."""
        raise NotImplementedError

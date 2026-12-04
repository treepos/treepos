"""What every revision provides, in the contract's 0.1: a commit to read, resolved at build."""

from treepos.core.files import Revision
from treepos.framework.spec import Spec


class RevisionSpec0_1(Spec):
    """The contract's fields, of which there are none beyond the envelope's."""

    def revision(self) -> Revision:
        """Which version of the repo is read. Each implementation says how."""
        raise NotImplementedError

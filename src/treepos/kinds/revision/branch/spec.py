"""`revision/branch`: the commit a branch points at when the build reads it.

The branch is named, never matched, and only read, so a name that's no branch fails at plan with
GitHub's own error.
"""

from treepos.core.files import Branch, Revision
from treepos.kinds.revision.spec import RevisionSpec


class BranchSpec(RevisionSpec):
    name: str

    def revision(self) -> Revision:
        return Branch(self.name)

"""Where a `ref/repo` points: its path in its repo, at the revision it names."""

from treepos.core.files import FileAt
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.parts import LocateError
from treepos.kinds.ref.repo.spec_0_1 import RefRepoSpec0_1
from treepos.kinds.revision.spec_0_1 import RevisionSpec0_1

_AT = FieldPath(("at",))


def locate(ref: Built, within: FileAt) -> FileAt:
    spec: RefRepoSpec0_1 = ref.placed.spec
    held = ref.child(_AT)
    if held is None:  # its revision didn't validate, and the walk has reported why
        raise LocateError("its revision isn't valid, so it points nowhere")
    revision: RevisionSpec0_1 = held.placed.spec
    return FileAt(spec.repo, revision.revision(), spec.path)

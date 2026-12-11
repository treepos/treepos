"""Where a `ref/repo` points: its path in its repo, at the revision it names; a repo named alone is
in the tree's org."""

from treepos.core.files import FileAt
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.parts import Located, LocateError
from treepos.kinds.ref.renderer import named_renderer
from treepos.kinds.ref.repo.spec import RefRepoSpec
from treepos.kinds.revision.spec import RevisionSpec

_AT = FieldPath(("at",))


def locate(ref: Built, within: FileAt, org: str | None) -> Located:
    """Where `ref` points, its repo named `org/repo` if it's named alone and `org` is known."""
    spec: RefRepoSpec = ref.placed.spec
    held = ref.child(_AT)
    if held is None:  # its revision didn't validate, and the walk has reported why
        raise LocateError("its revision isn't valid, so it points nowhere")
    revision: RevisionSpec = held.placed.spec
    repo = spec.repo if "/" in spec.repo or org is None else f"{org}/{spec.repo}"
    return Located(FileAt(repo, revision.revision(), spec.path), named_renderer(ref))

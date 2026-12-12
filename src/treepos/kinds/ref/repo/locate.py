"""Where a `ref/repo` points: its path in its repo, at the revision it names; a repo named on its
own is named in full as the runner says."""

from treepos.core.files import FileAt
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.parts import InFull, Located, LocateError
from treepos.github.values.full_name import owner_and_name
from treepos.kinds.ref.renderer import named_renderer
from treepos.kinds.ref.repo.spec import RefRepoSpec
from treepos.kinds.revision.spec import RevisionSpec

_AT = FieldPath(("at",))


def locate(ref: Built, within: FileAt, in_full: InFull | None) -> Located:
    """Where `ref` points, its repo named in full as `in_full` says, if it's named on its own and
    that's known."""
    spec: RefRepoSpec = ref.placed.spec
    held = ref.child(_AT)
    if held is None:  # its revision didn't validate, and the walk has reported why
        raise LocateError("its revision isn't valid, so it points nowhere")
    revision: RevisionSpec = held.placed.spec
    owner, name = owner_and_name(spec.repo)
    repo = in_full(name) if owner is None and in_full is not None else spec.repo
    return Located(FileAt(repo, revision.revision(), spec.path), named_renderer(ref))

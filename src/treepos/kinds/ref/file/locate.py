"""Where a `ref/file` points: its file, beside the one the ref is written in."""

from treepos.core.files import FileAt, PathError
from treepos.framework.built import Built
from treepos.framework.parts import InFull, Located, LocateError
from treepos.kinds.ref.file.spec import RefFileSpec
from treepos.kinds.ref.renderer import named_renderer


def locate(ref: Built, within: FileAt, in_full: InFull | None) -> Located:
    """Where `ref` points, from `within`; a file beside it is in its repo, whatever `in_full` is."""
    spec: RefFileSpec = ref.placed.spec
    try:
        file = within.beside(spec.file)
    except PathError as error:  # `..` out of the repo, from where this file is
        raise LocateError(str(error)) from error
    return Located(file, named_renderer(ref))

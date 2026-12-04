"""Where a `ref/file` points: its file, beside the one the ref is written in."""

from treepos.core.files import FileAt, PathError
from treepos.framework.built import Built
from treepos.framework.parts import LocateError
from treepos.kinds.ref.file.spec_0_1 import RefFileSpec0_1


def locate(ref: Built, within: FileAt) -> FileAt:
    spec: RefFileSpec0_1 = ref.placed.spec
    try:
        return within.beside(spec.file)
    except PathError as error:  # `..` out of the repo, from where this file is
        raise LocateError(str(error)) from error

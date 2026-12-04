"""`ref/file` 0.1: a file in the same repo, relative to the file the ref is written in."""

from typing import Annotated

from pydantic import AfterValidator

from treepos.core.files import PathError, relative_path
from treepos.kinds.ref.spec_0_1 import RefSpec0_1


def _relative(path: str) -> str:
    """Whether it leaves the repo is known only once the referencing file is: see `locate`."""
    try:
        return relative_path(path)
    except PathError as error:
        raise ValueError(str(error)) from error


class RefFileSpec0_1(RefSpec0_1):
    file: Annotated[str, AfterValidator(_relative)]

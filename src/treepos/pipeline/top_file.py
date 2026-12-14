"""The top file, which a run is pointed at, of any name: `.treepos/base.yaml` by convention.

It holds the tree's top object. Its folder is the runner's own, read from disk, the checkout the
runner runs in, as a working copy at a revision of its own, `local`, named after the folder: a
ref in the top file, and the refs beside it, point at files there. So a ref naming the top
file's folder at any other revision reads another revision.
"""

from dataclasses import dataclass
from pathlib import Path

from treepos.core.files import Checkout, FileAt
from treepos.pipeline.errors import BootstrapError

TOP_FILE = ".treepos/base.yaml"  # the convention, which the workflow passes
LOCAL = Checkout()


@dataclass(frozen=True)
class TopFile:
    folder: Path
    file: FileAt  # the top file, in the folder, read as a repo named after it


def top_file(path: Path) -> TopFile:
    resolved = path.resolve()
    if not resolved.is_file():
        raise BootstrapError(f"there's no top file at {path}")
    folder = resolved.parent
    return TopFile(folder, FileAt(folder.name, LOCAL, resolved.name))

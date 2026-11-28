"""The runner file, which `--runner` names, of any name: `.treepos/runner.yaml` by convention.

Its folder is the runner's own, read from disk as a working copy at a revision of its own,
`local`, named after the folder: the runner object's other refs, and a `top` through a ref, point
at files there. So a ref naming the runner's folder at any other revision reads another revision,
which the runner's top may not be.
"""

from dataclasses import dataclass
from pathlib import Path

from treepos.core.files import Branch, FileAt
from treepos.pipeline.errors import BootstrapError

RUNNER_FILE = ".treepos/runner.yaml"  # the convention, which the action passes
LOCAL = Branch("local")


@dataclass(frozen=True)
class RunnerFolder:
    path: Path
    file: FileAt  # the runner file, in the folder, read as a repo named after it
    named: str  # the folder as it was named, which a result reports, so it reads the same anywhere

    @property
    def source(self) -> tuple[str, str]:
        """The repo the folder stands in for, and the folder as named: its `sources` entry."""
        return (self.file.repo, self.named)


def runner_folder(path: Path) -> RunnerFolder:
    resolved = path.resolve()
    if not resolved.is_file():
        raise BootstrapError(f"there's no runner file at {path}")
    folder = resolved.parent
    return RunnerFolder(folder, FileAt(folder.name, LOCAL, resolved.name), path.parent.as_posix())

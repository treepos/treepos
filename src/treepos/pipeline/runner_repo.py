"""The runner repo, found from its runner file: the folder holding `.treepos/runner.yaml`.

It's read from disk as its working copy, at a revision of its own, `local`. So a ref naming the
runner repo at any other revision reads another revision, which the runner's top may not be.
"""

from dataclasses import dataclass
from pathlib import Path

from treepos.core.files import Branch, FileAt
from treepos.pipeline.errors import BootstrapError

RUNNER_FILE = ".treepos/runner.yaml"
LOCAL = Branch("local")
PREVIEW = ("sources",)  # a result read from the folder is a preview: a source override read it


@dataclass(frozen=True)
class RunnerRepo:
    folder: Path
    file: FileAt  # the runner file, in the repo named after its folder


def runner_repo(path: Path) -> RunnerRepo:
    resolved = path.resolve()
    if (resolved.parent.name, resolved.name) != (".treepos", "runner.yaml"):
        raise BootstrapError(f"{path} isn't a runner file, which is {RUNNER_FILE} in its repo")
    if not resolved.is_file():
        raise BootstrapError(f"there's no runner file at {path}")
    folder = resolved.parent.parent
    return RunnerRepo(folder, FileAt(folder.name, LOCAL, RUNNER_FILE))

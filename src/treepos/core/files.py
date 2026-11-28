"""Where a file is: a repo, the revision it's read at, and a path inside the repo."""

import posixpath
from dataclasses import dataclass


@dataclass(frozen=True)
class Branch:
    name: str


@dataclass(frozen=True)
class Commit:
    sha: str


@dataclass(frozen=True)
class Checkout:
    """A working copy on disk, uncommitted changes included: no branch or commit, so no ref can
    name it, and so nothing a ref writes reads it in place of a repo on GitHub."""

    name: str = "local"  # how it's shown


type Revision = Branch | Commit | Checkout


class PathError(ValueError):
    """A path that's absolute, or that leaves its repo."""


def relative_path(path: str) -> str:
    """A path to a file, relative to some folder: never absolute, never a folder itself."""
    if not path or path.startswith("/") or "\\" in path:
        raise PathError(f"{path!r} must be a relative path, with forward slashes")
    if path.endswith("/") or posixpath.normpath(path) == ".":
        raise PathError(f"{path!r} names a folder, not a file")
    return path


def repo_path(path: str) -> str:
    """A repo-relative path, normalised; absolute paths and `..` out of the repo are refused."""
    normal = posixpath.normpath(relative_path(path))
    if normal == ".." or normal.startswith("../"):
        raise PathError(f"{path!r} leaves the repo")
    return normal


@dataclass(frozen=True)
class FileAt:
    repo: str
    revision: Revision
    path: str  # from the repo's root

    def beside(self, relative: str) -> FileAt:
        """A file named relative to this one's folder, in the same repo and revision."""
        folder = posixpath.dirname(self.path)
        joined = posixpath.join(folder, relative_path(relative))
        return FileAt(self.repo, self.revision, repo_path(joined))

    def __str__(self) -> str:
        at = self.revision.sha[:7] if isinstance(self.revision, Commit) else self.revision.name
        return f"{self.repo}@{at}:{self.path}"

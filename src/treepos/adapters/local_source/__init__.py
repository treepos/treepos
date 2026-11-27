"""A source read from local folders: each a repo at a revision, uncommitted changes included.

A folder stands in for one repo at one revision, such as the working copy of the runner repo. A
path is read as GitHub would read it: a repo path, its case exact even where the disk ignores
case, and inside its folder only, a symlink followed only to a file inside it. Git's blob and tree
hashes, which change detection needs, aren't read yet.
"""

import os
from collections.abc import Mapping
from pathlib import Path

from treepos.core.files import FileAt, PathError, Revision, repo_path
from treepos.ports.source import SourceError


class LocalSource:
    def __init__(self, folders: Mapping[tuple[str, Revision], Path]) -> None:
        self._folders = dict(folders)

    def read(self, at: FileAt) -> str:
        folder = self._folders.get((at.repo, at.revision))
        if folder is None:
            raise SourceError(f"there's no local folder for {at.repo} at {at.revision}")
        try:
            path = repo_path(at.path)
            root = folder.resolve(strict=True)
            if not _exact(root, path):
                raise SourceError(f"{at} doesn't exist")
            target = (root / path).resolve(strict=True)
        except PathError as error:
            raise SourceError(f"{at} isn't a path in a repo: {error}") from error
        except FileNotFoundError as error:
            raise SourceError(f"{at} doesn't exist: {error}") from error
        except (OSError, RuntimeError, ValueError) as error:  # a symlink loop, a NUL byte
            raise SourceError(f"{at} can't be read: {error}") from error
        if not target.is_relative_to(root):
            raise SourceError(f"{at} leads outside its folder, {folder}")
        if not target.is_file():
            raise SourceError(f"{at} isn't a file")
        return _text(target, at)


def _exact(root: Path, path: str) -> bool:
    """Whether each part of `path` is named on disk as written, case and all."""
    here = root
    for part in path.split("/"):
        if part not in os.listdir(here):
            return False
        here = here / part
    return True


def _text(target: Path, at: FileAt) -> str:
    try:
        with target.open(encoding="utf-8", newline="") as file:
            return file.read()
    except UnicodeDecodeError as error:
        raise SourceError(f"{at} isn't UTF-8: {error}") from error
    except OSError as error:
        raise SourceError(f"{at} can't be read: {error}") from error

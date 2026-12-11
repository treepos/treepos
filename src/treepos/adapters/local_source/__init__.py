"""A source read from local folders: each a repo at a revision, uncommitted changes included.

A folder stands in for one repo at one revision, such as the working copy of the runner repo. The
folder itself is resolved first, so a link on the way to it, which whoever named it chose, is
followed. Inside it, a path is read as a repo path, its case exact even where the disk ignores
case, and a file reached through a symlink, or a Windows junction, is refused wherever the link
points. Git's blob and tree hashes, which change detection needs,
aren't read yet.
"""

import os
from collections.abc import Mapping
from pathlib import Path

from treepos.core.files import FileAt, PathError, Revision, repo_path
from treepos.ports.source import NoRepo, NotAFile, SourceError


class LocalSource:
    def __init__(self, folders: Mapping[tuple[str, Revision], Path]) -> None:
        self._folders = dict(folders)

    def read(self, at: FileAt) -> str:
        folder = self._folders.get((at.repo, at.revision))
        if folder is None and not any(repo == at.repo for repo, _ in self._folders):
            raise NoRepo(f"there's no local folder for {at.repo}", repo=at.repo)
        if folder is None:
            raise SourceError(f"there's no local folder for {at.repo} at {at.revision}")
        try:
            path = repo_path(at.path)
            target = _walk(folder.resolve(strict=True), path, at)
        except PathError as error:
            raise SourceError(f"{at} isn't a path in a repo: {error}") from error
        except FileNotFoundError as error:
            raise SourceError(f"{at} doesn't exist: {error}") from error
        except (OSError, ValueError) as error:  # a NUL byte, a path too long
            raise SourceError(f"{at} can't be read: {error}") from error
        if not target.is_file():
            raise NotAFile(f"{at} isn't a file")
        return _text(target, at)


def _walk(root: Path, path: str, at: FileAt) -> Path:
    """`path` under `root`, each part named on disk as written, case and all, and none a link."""
    here = root
    for part in path.split("/"):
        if part not in os.listdir(here):
            raise SourceError(f"{at} doesn't exist")
        here = here / part
        if here.is_symlink() or here.is_junction():  # a junction is Windows' link to a folder
            raise NotAFile(f"{at} is read through a symlink or junction, {here}")
    return here


def _text(target: Path, at: FileAt) -> str:
    try:
        with target.open(encoding="utf-8", newline="") as file:
            return file.read()
    except UnicodeDecodeError as error:
        raise SourceError(f"{at} isn't UTF-8: {error}") from error
    except OSError as error:
        raise SourceError(f"{at} can't be read: {error}") from error

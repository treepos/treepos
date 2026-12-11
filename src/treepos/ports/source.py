"""The source port: reading a file from a repo at a revision."""

from typing import Protocol

from treepos.core.files import FileAt


class SourceError(Exception):
    """A file that can't be read: its repo, revision or path is missing, or reading it failed."""


class NoRepo(SourceError):
    """A file whose repo isn't there, or can't be seen, which GitHub answers alike."""

    def __init__(self, message: str, *, repo: str) -> None:
        super().__init__(message)
        self.repo = repo  # as the source names it


class NotAFile(SourceError):
    """A path that names something other than a file, such as a folder or a link."""


class Source(Protocol):
    def read(self, at: FileAt) -> str:
        """The file's text; a `SourceError` says why it can't be read. Never an empty stand-in."""
        ...

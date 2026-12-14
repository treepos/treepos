"""The source port: reading a file from a repo at a revision."""

from typing import Protocol

from treepos.core.files import FileAt


class SourceError(Exception):
    """A file that can't be read: its repo, revision or path is missing, or reading it failed."""


class NoRepo(SourceError):
    """A file whose repo isn't there, or can't be seen, which GitHub answers alike."""


class NotAFile(SourceError):
    """A path that names something other than a file, such as a folder or a link."""


class Source(Protocol):
    def read(self, at: FileAt) -> str:
        """The file's text; a `SourceError` says why it can't be read. Never an empty stand-in."""
        ...

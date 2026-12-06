"""What a contract test's checks after a write wait for: the write to show. GitHub takes a write
before it shows it, in what it reads and what it enforces, as sandbox runs found; the in-memory
GitHub shows a write before it returns. So a contract test reads and asserts after a write through
`settled`, which checks once here and, in the sandbox, again until it holds
(`tests/support/sandbox.py`)."""

from collections.abc import Callable


class Settles:
    def settled(self, check: Callable[[], None]) -> None:
        """`check`, a test's reads and assertions after its writes, once the writes show."""
        check()

"""treepos's mark properties, as an org defines them: every one, or none.

Once defined they're never taken away: removing them would clear every repo's marks. One defined
without the others is a definition changed by hand, which is read as a read failure, never as
none.
"""

from dataclasses import dataclass

ADDRESS = "treepos"  # the one set an org has


@dataclass(frozen=True)
class MarkProperties:
    pass

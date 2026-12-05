"""The org as GitHub keeps it, and as a tree declares it: one per org, at a fixed address.

Its plan is GitHub's name for it, as the org's read gives it, such as `free` or `team`: none in a
declaration, which never sets it, and none where the account reading can't see it. Org settings
join it as they're managed.
"""

from dataclasses import dataclass

ADDRESS = "org"  # the one an org has
FREE = "free"  # GitHub's name for GitHub Free, as an org's read gives it


@dataclass(frozen=True)
class Org:
    plan: str | None = None

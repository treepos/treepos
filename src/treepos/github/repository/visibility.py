"""Which visibility GitHub lets an org's repo have: `internal` only in an org of an enterprise."""

from treepos.github.repository.model import Visibility


def refused(visibility: Visibility, *, in_enterprise: bool) -> str | None:
    """Why GitHub refuses `visibility` for a repo in an org, if it does; `in_enterprise` is
    whether the org is one of an enterprise's."""
    if visibility == "internal" and not in_enterprise:
        return "internal visibility is only for an enterprise's orgs, and this org is in none"
    return None

"""An org's setting by GitHub's name, whichever sort it is."""

from treepos.github.organization.model import Org
from treepos.github.organization.settings import OWN


def value(org: Org, name: str) -> object:
    """The org's setting `name`, whichever sort it is; none where it's unset or unread."""
    return getattr(org, name) if name in OWN else getattr(org.provider, name)

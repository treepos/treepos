"""An org's settings, its own and its provider's, by GitHub's name: what an update may change, and
how an org is read from GitHub's answer."""

from collections.abc import Mapping

from pydantic import TypeAdapter

from treepos.github.organization.model import Org
from treepos.github.organization.provider import PROVIDER, as_read

OWN = (
    "default_repository_permission",
    "members_can_create_repositories",
    "members_can_create_public_repositories",
    "members_can_create_private_repositories",
)
SETTINGS = (*OWN, *PROVIDER)
PRIVATE = ("billing_email",)  # seen only by the org's owners, so never copied into a plan file


def org_as_read(plan: str | None, values: Mapping[str, object]) -> Org:
    """The org GitHub's answer describes: its plan, and its settings by GitHub's name, each none
    where it wasn't answered. A value the org can't hold raises pydantic's `ValidationError`."""
    own = {name: values.get(name) for name in OWN}
    return TypeAdapter(Org).validate_python({"plan": plan, **own, "provider": as_read(values)})


def unread(desired: Org, live: Org) -> tuple[str, ...]:
    """The settings `desired` declares that `live` doesn't hold, as the account reading it
    couldn't see them."""
    return tuple(n for n in SETTINGS if value(desired, n) is not None and value(live, n) is None)


def value(org: Org, name: str) -> object:
    """The org's setting `name`, whichever sort it is; none where it's unset or unread."""
    return getattr(org, name) if name in OWN else getattr(org.provider, name)

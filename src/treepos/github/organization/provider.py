"""An org's provider settings: the settings GitHub's org update takes that treepos gives no
structure of its own, under GitHub's names (research's feature map, rows `org-profile`,
`org-projects-toggle`, `org-pages-creation` and `org-forking-and-signoff`).

A setting that's none is left as GitHub has it: in a declaration, it's unmanaged; in a live org, it
wasn't read. An empty text setting is read as the empty string, as a declaration writes it: GitHub
answers one as null, or leaves it out when anyone may see it, so a text setting is unread only when
it's `PRIVATE` and left out. Settings only GitHub Enterprise has, private Pages, the deploy-key
policy and internal repos, wait for enterprises; the Secret Protection add-on's push-protection
settings for security features; and GitHub's security defaults for new repos are left out, as
GitHub is retiring them. An org kind's spec builds on these settings, so one added here is one more
optional field there.
"""

from collections.abc import Mapping

from treepos.framework.spec import Spec


class OrgProviderSettings(Spec):
    name: str | None = None  # the display name, never the login
    description: str | None = None
    company: str | None = None
    email: str | None = None
    billing_email: str | None = None
    blog: str | None = None
    location: str | None = None
    twitter_username: str | None = None
    has_organization_projects: bool | None = None
    has_repository_projects: bool | None = None
    members_can_create_pages: bool | None = None
    members_can_create_public_pages: bool | None = None
    members_can_fork_private_repositories: bool | None = None
    web_commit_signoff_required: bool | None = None


PROVIDER: tuple[str, ...] = tuple(OrgProviderSettings.model_fields)

TEXT = (
    "name",
    "description",
    "company",
    "email",
    "billing_email",
    "blog",
    "location",
    "twitter_username",
)
"""The text settings, each read as the empty string where it's empty."""

PRIVATE = ("billing_email",)  # seen only by the org's owners, so never copied into a plan file
PROFILE = tuple(name for name in TEXT if name not in PRIVATE)  # anyone may see these


def as_read(values: Mapping[str, object]) -> OrgProviderSettings:
    """Provider settings as a live org's are read, as the module says. A value they can't hold
    raises pydantic's `ValidationError`."""
    read = {k: v for k, v in values.items() if k in PROVIDER}
    empty = {k: "" for k in TEXT if k in read and read[k] is None}
    left_out = {k: "" for k in PROFILE if k not in read}
    return OrgProviderSettings.model_validate(read | empty | left_out)

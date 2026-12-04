"""A repo's provider settings: the settings GitHub's repo update takes that treepos gives no
structure of its own, under GitHub's names (research's feature map, rows `repo-profile-features`,
`repo-merging` and `repo-forking-signoff-default-branch`).

A setting that's none is left as GitHub has it: in a declaration, it's unmanaged, whether it's
left out or written as null; in a live repo, it wasn't read. GitHub writes an empty description or
homepage as null, which is read as the empty string, as a declaration writes it. The org's listing
reads some, as the sandbox's listing showed; the rest are read only from the repo alone. A kind
line's spec builds on these settings, so one added here is in every line built on them, which the
snapshots refuse once a line is released: a new setting comes with a class of its own then.
`default_branch` waits for branch rules, which it needs the branch of, and
`use_squash_pr_title_as_default` is one GitHub is retiring.
"""

from collections.abc import Mapping
from typing import Literal

from pydantic import model_validator

from treepos.framework.spec import Spec


class ProviderSettings(Spec):
    description: str | None = None
    homepage: str | None = None
    has_issues: bool | None = None
    has_projects: bool | None = None
    has_wiki: bool | None = None
    has_pull_requests: bool | None = None
    pull_request_creation_policy: Literal["all", "collaborators_only"] | None = None
    is_template: bool | None = None
    allow_squash_merge: bool | None = None
    allow_merge_commit: bool | None = None
    allow_rebase_merge: bool | None = None
    allow_auto_merge: bool | None = None
    allow_update_branch: bool | None = None
    delete_branch_on_merge: bool | None = None
    squash_merge_commit_title: Literal["PR_TITLE", "COMMIT_OR_PR_TITLE"] | None = None
    squash_merge_commit_message: Literal["PR_BODY", "COMMIT_MESSAGES", "BLANK"] | None = None
    merge_commit_title: Literal["PR_TITLE", "MERGE_MESSAGE"] | None = None
    merge_commit_message: Literal["PR_BODY", "PR_TITLE", "BLANK"] | None = None
    allow_forking: bool | None = None
    web_commit_signoff_required: bool | None = None

    @model_validator(mode="after")
    def _message_with_title(self) -> ProviderSettings:
        """GitHub takes a commit message only with its title."""
        for message, title in PAIRED:
            if getattr(self, message) is not None and getattr(self, title) is None:
                raise ValueError(f"{message} needs {title}, as GitHub sets them together")
        return self


PAIRED = (
    ("squash_merge_commit_message", "squash_merge_commit_title"),
    ("merge_commit_message", "merge_commit_title"),
)
"""Each commit message and its title, which GitHub takes only together."""


PROVIDER: tuple[str, ...] = tuple(ProviderSettings.model_fields)
LISTED = (
    "description",
    "homepage",
    "has_issues",
    "has_projects",
    "has_wiki",
    "has_pull_requests",
    "is_template",
    "allow_forking",
    "web_commit_signoff_required",
)
"""The provider settings the org's repo listing holds; the rest need the repo read alone."""


TEXT = ("description", "homepage")
"""The settings GitHub writes as null when they're empty."""


def as_read(values: Mapping[str, object]) -> ProviderSettings:
    """Provider settings as a live repo's are read: GitHub's null for an empty text as the empty
    string. A value they can't hold raises pydantic's `ValidationError`."""
    read = {k: v for k, v in values.items() if k in PROVIDER}
    return ProviderSettings.model_validate(read | {k: read.get(k) or "" for k in TEXT})

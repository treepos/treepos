"""A GitHub team as GitHub keeps it: its name, privacy, parent and ID, and its provider settings,
each none where it's left as GitHub has it."""

from dataclasses import dataclass
from typing import Literal, get_args

from treepos.github.team.provider import Notification
from treepos.github.team.slug import slug

type Privacy = Literal["secret", "closed"]
PRIVACIES: tuple[Privacy, ...] = get_args(Privacy.__value__)


@dataclass(frozen=True)
class Team:
    name: str
    privacy: Privacy
    parent: str | None = None  # the parent team's slug
    id: int | None = None  # GitHub's, once the team exists
    description: str | None = None
    notification_setting: Notification | None = None

    @property
    def slug(self) -> str:
        """What GitHub tells teams apart by, and what the API names a team with."""
        return slug(self.name)

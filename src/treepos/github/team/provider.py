"""A team's provider settings: the settings GitHub's team update takes that treepos gives no
structure of its own, under GitHub's names (research's GitHub facts, `03-organizations`): its
description and whether its members are notified when it's mentioned. A setting that's none is
left as GitHub has it: in a declaration, it's unmanaged. GitHub writes an empty description as
null, which is read as the empty string, as a declaration writes it. A team kind's spec builds on
these settings, so one added here is one more optional field there.
"""

from typing import Literal

from treepos.framework.spec import Spec

type Notification = Literal["notifications_enabled", "notifications_disabled"]


class TeamProviderSettings(Spec):
    description: str | None = None
    notification_setting: Notification | None = None


PROVIDER: tuple[str, ...] = tuple(TeamProviderSettings.model_fields)

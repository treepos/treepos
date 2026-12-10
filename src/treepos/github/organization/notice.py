"""What an org's pairing is worth telling whoever reads the plan: the settings it declares that
the account reading it couldn't see, which are never planned blind, an error until the account
may see them or they're left out."""

from collections.abc import Sequence

from treepos.core.codes import Code
from treepos.framework.notice import Notice
from treepos.framework.run import Run
from treepos.github.organization.model import Org
from treepos.github.organization.settings import unread


def notice(desired: Org, live: Org | None, unwanted: Sequence[Org], run: Run) -> tuple[Notice, ...]:
    if live is None or not (unseen := unread(desired, live)):
        return ()
    return (Notice(Code.SETTING_UNREAD, {"type": "org", "settings": ", ".join(unseen)}),)

"""What a run reaches the world through, which a test replaces: how live state is opened, signing
in where it's GitHub, and how a plan is stamped with its ID and time. The command line passes the
real ones, which are the defaults. `plan` opens either kind of live state through it; `apply`
opens live GitHub through it, and a live-state file itself, since it writes the file back."""

from collections.abc import Callable
from dataclasses import dataclass, field

from treepos.pipeline.live import Opener, open_live
from treepos.pipeline.plan.stamp import Stamp, new


@dataclass(frozen=True)
class Services:
    open_live: Opener = field(default=open_live)
    stamp: Callable[[], Stamp] = field(default=new)


REAL = Services()

"""What a run reaches the world through, each replaceable: how live state is opened, signing
in where it's GitHub, where what it signs in with is read, and how a plan is stamped with its ID
and time. The real ones are the defaults."""

from collections.abc import Callable
from dataclasses import dataclass, field

from treepos.adapters.host.secrets import HostSecrets
from treepos.pipeline.sign_in.live import Opener, open_live
from treepos.pipeline.stamp import Stamp, new
from treepos.ports.secrets import Secrets


@dataclass(frozen=True)
class Services:
    open_live: Opener = field(default=open_live)
    secrets: Secrets = field(default_factory=HostSecrets)
    stamp: Callable[[], Stamp] = field(default=new)


REAL = Services()

"""The runner's own account: a plan never removes it from the org, whoever declares it, since the
run reads and applies as it. An App has no account, so spares none."""

from collections.abc import Mapping, Set

from treepos.framework.object_type import Spared
from treepos.framework.run import Run
from treepos.github.org_member.key import address
from treepos.github.org_member.model import OrgMember


def spare(live: Mapping[str, OrgMember], declared: Set[str], run: Run) -> Spared:
    """The runner's account among the `live` members, by address, if it's one."""
    if run.account is None or (at := address(run.account)) not in live:
        return Spared()
    return Spared(frozenset({at}))

"""The org's diff and removal. A setting is changed only where it's declared and differs from what
was read, and the change expects each value read, but for the billing email, which a plan file,
read by more people than the org's owners, never copies. A declared setting the account reading
couldn't see is never written blind: `notice` says which. treepos never removes an org."""

from collections.abc import Sequence

from treepos.framework.run import Run
from treepos.github.organization.model import Org
from treepos.github.organization.operations import OrgOperation, UpdateOrg
from treepos.github.organization.provider import PRIVATE
from treepos.github.organization.settings import SETTINGS
from treepos.github.organization.value import value


def diff(desired: Org, live: Org | None) -> tuple[OrgOperation, ...]:
    if live is None:
        return ()  # an org is never made: one that isn't read is held for it
    changes = {
        name: wanted
        for name in SETTINGS
        if (wanted := value(desired, name)) is not None
        and (read := value(live, name)) is not None
        and wanted != read
    }
    if not changes:
        return ()
    return (UpdateOrg(changes, {k: value(live, k) for k in changes if k not in PRIVATE}),)


def remove(live: Sequence[Org], run: Run) -> tuple[()]:
    return ()

"""The runner's own account: a plan never removes it from the org, whoever declares it.

It's the account live state is read as, where it's read as one: the token's, for a raw token.
"""

from treepos.framework.object_type import Key
from treepos.github.org_member.type_name import TYPE_NAME as ORG_MEMBER


def spared(identity: int | None) -> frozenset[Key]:
    """What a plan never removes, for the runner signed in as `identity`."""
    return frozenset() if identity is None else frozenset({(ORG_MEMBER, str(identity))})

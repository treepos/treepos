"""What an org's node alone can want: its members. No other kind declares one, and a team's lists
name only the org's members, so no other file can be what lists one. Only the runner's `top` holds
an org, so no other node is one."""

from collections.abc import Mapping

from treepos.core.paths import NodePath
from treepos.framework.built import Built
from treepos.github.org_member.type_name import TYPE_NAME as ORG_MEMBER


def wanted_alone(org: Built) -> Mapping[str, NodePath]:
    """Each type only `org`'s node can want, with that node."""
    return {ORG_MEMBER: org.node}

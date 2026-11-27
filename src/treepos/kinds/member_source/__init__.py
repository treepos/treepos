"""`member_source`: a team's members, and who owns them: treepos, or a directory it syncs from."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.member_source.spec import MemberSourceSpec

MEMBER_SOURCE = Kind(
    name="member_source",
    role=Role.CONTRACT,
    model=MemberSourceSpec,
    versions=(Version(line="0.1", spec=MemberSourceSpec),),
)

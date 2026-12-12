"""What a team wants of GitHub: its GitHub team, with GitHub's defaults made explicit, and its
members.

Its privacy, where it writes none, is GitHub's default (`github/team/nesting.py`). Whether it's a
parent itself isn't asked here, as a live team can be under it that the tree doesn't show
(`github/team/as_parent.py`). Its parent is named by slug, and its former names are the slugs a live
team may still be under. Its members are its member source's, each a plain member, since treepos's
teams have no maintainers. With no member source or registry built, none are read, and their errors
hold the team.
"""

from collections.abc import Iterator
from typing import Any

from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.former_names import former
from treepos.framework.tree import DesiredContext, TreeContext, Wanted
from treepos.github.team.model import Team
from treepos.github.team.nesting import privacy as team_privacy
from treepos.github.team.object_type import TEAM_TYPE
from treepos.github.team.provider import PROVIDER
from treepos.github.team.slug import slug
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.object_type import TEAM_MEMBER_TYPE
from treepos.kinds.member_source.spec import MemberSourceSpec
from treepos.kinds.organization.people import tree_org
from treepos.kinds.team.spec import TeamSpec

MEMBERS = FieldPath(("github", "members"))


def desired(team: Built, ctx: DesiredContext) -> Iterator[Wanted[Any]]:
    spec: TeamSpec = team.placed.spec
    github = spec.github
    parent = slug(github.parent) if github.parent is not None else None
    privacy = team_privacy(github.privacy, parent=parent)
    provider = {name: getattr(github, name) for name in PROVIDER}
    model = Team(name=github.name, privacy=privacy, parent=parent, **provider)
    yield Wanted(TEAM_TYPE, model, team.node, former=former(github.name, spec.previously, slug))
    yield from _members(team, model.slug, ctx)


def _members(team: Built, at: str, ctx: TreeContext) -> Iterator[Wanted[Any]]:
    source, found = team.child(MEMBERS), tree_org(ctx)
    if source is None or found is None:
        return
    spec: MemberSourceSpec = source.placed.spec
    for account in spec.accounts(*found):
        yield Wanted(TEAM_MEMBER_TYPE, TeamMember(at, account), team.node)

"""What a team wants of GitHub: its GitHub team, with GitHub's defaults made explicit, and its
members.

GitHub makes a team with a parent or a child closed, and any other secret, unless it's told; its
parent is named by slug, and its former names are the slugs a live team may still be under. Its
members are those its list names, by account, but for those it excludes or the org suspends, in
the order first named, each a plain member. With no list or registry built, none are read, and
their errors hold the team. The tree is one org for now, so its children and its org are looked
for across the tree; with several orgs, within the team's own.
"""

from collections.abc import Iterator
from typing import Any

from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.tree import TreeContext, Wanted
from treepos.github.team.model import Team
from treepos.github.team.object_type import TEAM_TYPE
from treepos.github.team.provider import PROVIDER
from treepos.github.team.slug import slug
from treepos.github.team_member.model import TeamMember
from treepos.github.team_member.object_type import TEAM_MEMBER_TYPE
from treepos.kinds.member_source.list.spec import ListSpec
from treepos.kinds.organization.people import org_registry
from treepos.kinds.organization.suspended import suspended
from treepos.kinds.people.resolve import in_order, kept
from treepos.kinds.team.spec import TeamSpec

MEMBERS = FieldPath(("github", "members"))


def desired(team: Built, ctx: TreeContext) -> Iterator[Wanted[Any]]:
    spec: TeamSpec = team.placed.spec
    github = spec.github
    parent = slug(github.parent) if github.parent is not None else None
    has_child = any(
        other.placed.spec.github.parent is not None
        and slug(other.placed.spec.github.parent) == slug(github.name)
        for other in ctx.of_kind("team")
    )
    privacy = github.privacy or ("closed" if parent is not None or has_child else "secret")
    provider = {name: getattr(github, name) for name in PROVIDER}
    model = Team(name=github.name, privacy=privacy, parent=parent, **provider)
    yield Wanted(TEAM_TYPE, model, team.node, former=tuple(slug(name) for name in spec.previously))
    yield from _members(team, model.slug, ctx)


def _members(team: Built, at: str, ctx: TreeContext) -> Iterator[Wanted[Any]]:
    source, org = team.child(MEMBERS), next(ctx.of_kind("organization"), None)
    names = None if org is None else org_registry(org)
    if source is None or org is None or names is None:
        return
    listed: ListSpec = source.placed.spec
    keep = kept(names, listed.members, listed.exclude) - suspended(org)
    for account in in_order(names, listed.members, keep):
        yield Wanted(TEAM_MEMBER_TYPE, TeamMember(at, account), team.node)

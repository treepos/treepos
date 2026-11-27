"""What a team wants of GitHub: its GitHub team, with GitHub's defaults made explicit.

GitHub makes a team with a parent or a child closed, and any other secret, unless it's told; its
parent is named by slug, and its former names are the slugs a live team may still be under.
Members are planned once the people registry resolves handles to accounts. The tree is one org
for now, so its children are looked for across the tree; with several orgs, within the team's own.
"""

from collections.abc import Iterator
from typing import Any

from treepos.framework.built import Built
from treepos.framework.tree import TreeContext, Wanted
from treepos.github.team.model import Team
from treepos.github.team.object_type import TEAM_TYPE
from treepos.github.team.slug import slug
from treepos.kinds.team.spec import TeamSpec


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
    model = Team(name=github.name, privacy=privacy, parent=parent)
    yield Wanted(TEAM_TYPE, model, team.node, former=tuple(slug(name) for name in spec.previously))

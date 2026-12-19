"""A team's access's rule that needs the whole tree: the team it names.

It names a team its own node or a node above declares, never a sibling's or a descendant's: the
direction rule. One that isn't there is the same error as one that's another's, since whoever
writes the access can't tell which. The tree is one org for now, so teams are looked for across it.
"""

from collections.abc import Iterator

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.problem import Problem
from treepos.framework.tree import TreeContext
from treepos.github.team.slug import slug
from treepos.kinds.team.spec import TeamSpec
from treepos.kinds.team_access.spec import TeamAccessSpec


def tree_check(access: Built, ctx: TreeContext) -> Iterator[Problem]:
    spec: TeamAccessSpec = access.placed.spec
    named = slug(spec.github.team)
    if not any(slug(_name(team)) == named for team in ctx.of_kind("team") if _usable(team, access)):
        problem = (
            f"the team {spec.github.team} isn't one this repo can give access to: its node or a"
            " node above has to declare it"
        )
        yield Problem(
            Code.TEAM_DIRECTION, {"problem": problem}, FieldPath(("spec", "github", "team"))
        )


def _usable(team: Built, access: Built) -> bool:
    """Whether `team` is declared in `access`'s node or a node above it."""
    return team.node == access.node or team.node.is_above(access.node)


def _name(team: Built) -> str:
    spec: TeamSpec = team.placed.spec
    return spec.github.name

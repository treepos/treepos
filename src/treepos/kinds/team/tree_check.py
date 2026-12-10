"""A team's rule that needs the whole tree: the team its parent names.

Its parent is a team its own node or a node above declares, never a sibling's or a descendant's: the
direction rule. Nor is it secret, by what it writes or by GitHub's default
(`github/team/privacy.py`), as GitHub nests no secret team. A secret one is the same error as one
that isn't there, on the team naming it: whoever writes that team can't tell which, and never holds
the node above by naming its team as a parent. The tree is one org for now,
so teams are looked for across it.
"""

from collections.abc import Iterator

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.problem import Problem
from treepos.framework.tree import TreeContext
from treepos.github.team.privacy import privacy
from treepos.github.team.slug import slug
from treepos.kinds.team.spec import TeamSpec


def tree_check(team: Built, ctx: TreeContext) -> Iterator[Problem]:
    parent = _spec(team).github.parent
    if parent is None:
        return
    above = [_spec(other).github for other in ctx.of_kind("team") if _at_or_above(other, team)]
    closed = {
        slug(each.name) for each in above if privacy(each.privacy, parent=each.parent) != "secret"
    }
    if slug(parent) not in closed:
        problem = (
            f"the parent {parent} isn't a team this one can be under: its node or a node above has"
            " to declare it, with privacy: closed unless it has a parent of its own"
        )
        yield Problem(
            Code.TEAM_DIRECTION, {"problem": problem}, FieldPath(("spec", "github", "parent"))
        )


def _at_or_above(other: Built, team: Built) -> bool:
    """Whether `other` is declared in `team`'s node or a node above it."""
    return other.node == team.node or other.node.is_above(team.node)


def _spec(team: Built) -> TeamSpec:
    return team.placed.spec

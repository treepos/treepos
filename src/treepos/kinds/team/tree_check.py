"""A team's rules that need the whole tree.

Its parent is a team its own node or a node above declares, never a sibling's or a descendant's:
the direction rule. A team with a child is closed, since GitHub nests no secret team. The tree is
one org for now, so teams are looked for across it.
"""

from collections.abc import Iterator

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.problem import Problem
from treepos.framework.tree import TreeContext
from treepos.github.team.slug import slug
from treepos.kinds.team.spec_0_1 import TeamSpec0_1


def tree_check(team: Built, ctx: TreeContext) -> Iterator[Problem]:
    github = _spec(team).github
    teams = [_spec(other).github for other in ctx.of_kind("team")]
    above = {slug(_spec(o).github.name) for o in ctx.of_kind("team") if _at_or_above(o, team)}
    if github.parent is not None and slug(github.parent) not in above:
        problem = {
            "problem": f"the parent {github.parent} isn't a team its node or a node above declares"
        }
        yield Problem(Code.TEAM_DIRECTION, problem, FieldPath(("spec", "github", "parent")))
    children = [t for t in teams if t.parent is not None and slug(t.parent) == slug(github.name)]
    if children and github.privacy == "secret":
        problem = {"problem": "a team with a child is closed: GitHub nests no secret team"}
        yield Problem(Code.SCHEMA_INVALID, problem, FieldPath(("spec", "github", "privacy")))


def _at_or_above(other: Built, team: Built) -> bool:
    """Whether `other` is declared in `team`'s node or a node above it."""
    return team.node.handles[: len(other.node.handles)] == other.node.handles


def _spec(team: Built) -> TeamSpec0_1:
    return team.placed.spec

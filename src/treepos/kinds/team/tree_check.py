"""A team's rules that need the whole tree.

Its parent is a team the tree declares (the direction rule's first half: that it's declared by the
team's owner or above waits for the owner chain), and a team with a child is closed, since GitHub
nests no secret team. The tree is one org for now, so teams are looked for across it.
"""

from collections.abc import Iterator

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.built import Built
from treepos.framework.problem import Problem
from treepos.framework.tree import TreeContext
from treepos.github.team.slug import slug
from treepos.kinds.team.spec import TeamSpec


def tree_check(team: Built, ctx: TreeContext) -> Iterator[Problem]:
    github = _spec(team).github
    teams = [_spec(other).github for other in ctx.of_kind("team")]
    if github.parent is not None and slug(github.parent) not in {slug(t.name) for t in teams}:
        problem = {"problem": f"the parent {github.parent} isn't a team the tree declares"}
        yield Problem(Code.TEAM_DIRECTION, problem, FieldPath(("spec", "github", "parent")))
    children = [t for t in teams if t.parent is not None and slug(t.parent) == slug(github.name)]
    if children and github.privacy == "secret":
        problem = {"problem": "a team with a child is closed: GitHub nests no secret team"}
        yield Problem(Code.SCHEMA_INVALID, problem, FieldPath(("spec", "github", "privacy")))


def _spec(team: Built) -> TeamSpec:
    return team.placed.spec

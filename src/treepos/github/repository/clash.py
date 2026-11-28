"""Whether a declared repo can have the name it wants: not where another repo has it, as GitHub
compares names.

The repo it's paired with may: that's its own, or a claim. Any other repo with the name, one this
tree marks for another node, another tree's, or one the rename or the replacement would land on,
is an error in the node that declares it, which holds it. Swapping two repos' names takes two
builds. Moving a repo between nodes, a claim where the node that marks it no longer declares it,
isn't built yet, so that's an error too for now: the node is held, and nothing moves or is
archived until it is.
"""

from collections.abc import Mapping

from treepos.github.repository.model import Repo


def clash(desired: Repo, live: Mapping[str, Repo], paired: str | None) -> str | None:
    name = desired.name.lower()
    for address, repo in live.items():
        if address != paired and repo.name.lower() == name:
            return f"{desired.name} is taken: GitHub has the repo {repo.name}, {_whose(repo)}"
    return None


def _whose(repo: Repo) -> str:
    marks, placing = repo.marks, repo.placing
    if marks is None:
        return "which no tree marks"
    if placing is not None and marks.tree == placing.tree:
        return f"which this tree marks for node {marks.node}, as {marks.handle}"
    return f"which tree {marks.tree} marks"

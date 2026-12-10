"""What a run knows that no object in the tree says: the ID the tree's marks name it by, which its
runner object declares; the node it plans, the org's; the runner repo, which no plan removes, where
the run is told it; and the account it reads and applies as, where it's one. A part or a type's hook
that needs a fact of the run is given this one value, so a new fact is a field here."""

from dataclasses import dataclass

from treepos.core.paths import NodePath


@dataclass(frozen=True)
class Run:
    tree_id: str
    root: NodePath  # the org's node: everything planned is in it
    runner_repo: int | None = None  # the runner repo's ID, as `--runner-repo-id` gives it
    account: int | None = None  # the account live state is read as: a token's; none for an App

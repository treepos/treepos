"""Where a repo is in a tree: where its marks put it, if they're the tree's and it's managed, or
else by its name, as GitHub compares names.

A declared repo is at its node's ID and its handle, as its marks will say. A live one there is the
repo its marks make it, whatever its name: a rename or a replacement. A live one with none of the
tree's marks, or marked `removed`, is under its name, which a declaration of that name, or of a
former one, claims. So is one the tree manages whose object nobody declares now (`unowned`), which
is how a repo moves to another node or handle.
"""

from collections.abc import Iterable

from treepos.github.repository.model import Repo


def address(repo: Repo) -> str:
    marks, placing = repo.marks, repo.placing
    ours = marks is not None and placing is not None and marks.tree == placing.tree
    if ours and marks is not None and marks.status == "managed":
        return f"{marks.node}/{marks.handle}"
    return by_name(repo.name)


def unowned(repo: Repo) -> str:
    return by_name(repo.name)


def by_name(name: str) -> str:
    return f"name:{name.lower()}"


def former(names: Iterable[str]) -> tuple[str, ...]:
    """The addresses a declared repo may claim a live one under: its names, now and former."""
    return tuple(by_name(name) for name in names)

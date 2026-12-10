"""Whose each live repo is: the declared repo a node already owns it as, by the owner and the handle
in its marks, whatever its name is now.

A node is the org's own config, or a repo's config that declares repos. It owns the repos whose
marks name it: by the ID of its own repo, or as the org. Each is the own repo of the object its
handle names, or, where none of the node's is live for an object, of the one that declares its
name: that's a handle that changed. Which repo a node is comes from the node above, so nodes are
read from the top down, and what a node owns is sure only where its own repo is sure too.
A repo is marked with its owner (`owner.py`): pending where the plan has yet to make it.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace

from treepos.core.paths import NodePath
from treepos.framework.run import Run
from treepos.framework.tree import Own, Wanted
from treepos.github.repository.address import address
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo, managed
from treepos.github.repository.owner import ORG, Owner, PendingOwner, RepoOwner


@dataclass(frozen=True)
class _Owner:
    """A node as marks name it, and whether that's sure."""

    owner: Owner
    sure: bool


def with_owners(
    wanted: Sequence[Wanted[Repo]], live: Mapping[str, Repo], run: Run
) -> tuple[Wanted[Repo], ...]:
    """The repos `wanted`, each with the node that declares it as its marks' owner, and its own
    live repo if it has one; the run's root is the org's node, and its tree's marks say whose a
    repo is. A repo comes before those its config declares."""
    owners = {run.root: _Owner(ORG, sure=True)}
    done = list(wanted)
    owned: dict[Owner, list[Repo]] = {}
    for repo in live.values():
        if managed(repo, run) and repo.marks is not None and repo.marks.owner is not None:
            owned.setdefault(repo.marks.owner, []).append(repo)
    by_node: dict[NodePath, list[int]] = {}
    for index, each in enumerate(wanted):
        by_node.setdefault(each.node, []).append(index)
    for node, indexes in by_node.items():
        owner = owners[node]
        own = _own([wanted[index] for index in indexes], owned.get(owner.owner, ()))
        for index, its in zip(indexes, own, strict=True):
            each = wanted[index]
            marks = replace(_marks(each.model), owner=owner.owner)
            found = None if its is None else Own(address(its), owner.sure)
            done[index] = replace(each, model=replace(each.model, marks=marks), own=found)
            if each.declares is not None:
                means = its or _named(each, live)
                name = each.model.name
                owners[each.declares] = _Owner(
                    PendingOwner(name) if means is None else RepoOwner(_id(means), name),
                    sure=its is not None and owner.sure,
                )
    return tuple(done)


def _marks(declared: Repo) -> Marks:
    """`declared`'s marks, which every declared repo has."""
    if declared.marks is None:
        raise ValueError(f"declared repo {declared.name} has no marks, which it's declared with")
    return declared.marks


def _id(live: Repo) -> int:
    """`live`'s ID, which GitHub gives every repo it has."""
    if live.id is None:
        raise ValueError(f"live repo {live.name} has no ID, which GitHub gives every repo")
    return live.id


def _own(declared: Sequence[Wanted[Repo]], theirs: Iterable[Repo]) -> list[Repo | None]:
    """Each declared repo's own, of `theirs`, the live ones its node owns. Where an apply that
    stopped left two with one handle, it's the one under the declared name, or a former one."""
    left = {address(repo): repo for repo in theirs}
    own: list[Repo | None] = []
    for each in declared:
        marked = {a: r for a, r in left.items() if _handle(r) == _handle(each.model)}
        found = _named(each, marked) or next(iter(marked.values()), None)
        own.append(None if found is None else left.pop(address(found)))
    for index, each in enumerate(declared):
        if own[index] is None and (found := _named(each, left)) is not None:
            own[index] = left.pop(address(found))
    return own


def _handle(repo: Repo) -> str | None:
    return None if repo.marks is None else repo.marks.handle


def _named(declared: Wanted[Repo], live: Mapping[str, Repo]) -> Repo | None:
    """The live repo with `declared`'s name, or else with a former one."""
    addresses = (address(declared.model), *declared.former)
    return next((live[each] for each in addresses if each in live), None)

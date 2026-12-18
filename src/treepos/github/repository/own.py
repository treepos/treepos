"""Whose each live repo is: the declared repo its owner already owns it as, by the owner and the
handle in its marks, whatever its name is now.

The org owns the repos its config declares, and a repo owns those its own config declares;
`with_owners` is given which repo declares which. An owner owns the live repos whose marks name it:
by the ID of its own repo, or as the org. Each live repo it owns is the own repo of the declared
one its handle names, or, where none it owns is live for that one, of the one declaring its name:
that's a handle that changed. A repo comes before those it declares, so owners are worked out from
the org down, and what a repo owns is sure only where its own repo is sure too. A repo is marked
with its owner (`owner.py`): pending where the plan has yet to make it.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace

from treepos.framework.run import Run
from treepos.framework.tree import Own, Wanted
from treepos.github.repository.address import address
from treepos.github.repository.as_read import managed
from treepos.github.repository.marks import Marks
from treepos.github.repository.model import Repo
from treepos.github.repository.owner import ORG, Owner, PendingOwner, RepoOwner


@dataclass(frozen=True)
class _Owner:
    """What owns repos, as marks name it, and whether that's sure."""

    owner: Owner
    sure: bool


def with_owners(
    wanted: Sequence[Wanted[Repo]],
    declared_by: Sequence[int | None],
    live: Mapping[str, Repo],
    run: Run,
) -> tuple[Wanted[Repo], ...]:
    """The repos `wanted`, each with what declares it as its marks' owner, and its own live repo
    if it has one: `declared_by` is, for each, the place among `wanted` of the repo whose config
    declares it, or none where the org's does. A repo comes before those its config declares, and
    its marks say whose a repo is."""
    owners: dict[int | None, _Owner] = {None: _Owner(ORG, sure=True)}
    declaring = set(declared_by)
    done = list(wanted)
    owned: dict[Owner, list[Repo]] = {}
    for repo in live.values():
        if managed(repo, run) and repo.marks is not None and repo.marks.owner is not None:
            owned.setdefault(repo.marks.owner, []).append(repo)
    by_declarer: dict[int | None, list[int]] = {}
    for index, declarer in enumerate(declared_by):
        by_declarer.setdefault(declarer, []).append(index)
    for declarer, indexes in by_declarer.items():
        owner = owners[declarer]
        own = _own([wanted[index] for index in indexes], owned.get(owner.owner, ()))
        for index, its in zip(indexes, own, strict=True):
            each = wanted[index]
            marks = replace(_marks(each.model), owner=owner.owner)
            found = None if its is None else Own(address(its), owner.sure)
            done[index] = replace(each, model=replace(each.model, marks=marks), own=found)
            if index in declaring:
                means = its or _named(each, live)
                name = each.model.name
                owners[index] = _Owner(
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
    """Each declared repo's own, of `theirs`, the live ones its owner owns. Where a write that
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

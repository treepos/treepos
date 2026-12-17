"""Walk a file's object and every object written inside it, into the built tree.

Each object is validated against its own kind, and each held object against the kinds the field
it's written in holds. Every finding is about the node whose file
holds the object, since that node's writers are the ones who can fix it. A ref is resolved where
it stands, and what its file holds is checked as if it had been written there. A pass-through,
such as a policy, is checked as itself, then its child as if written in its place, which keeps
the position, wrapped; one standing as a file's object is unwrapped the same way, so whatever
holds the file takes its child. Each object, a pass-through or a ref among them, is put to every
pass-through above it once it's validated as written, and is what they give back, filled where
its file writes nothing; a ref one refuses brings nothing in.
"""

from collections.abc import Callable, Generator, Iterator
from contextlib import contextmanager
from dataclasses import replace
from typing import Any, cast

from pydantic import ValidationError

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.outcome import Outcome
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.bounded import Holding, Written
from treepos.framework.built import Built, Child
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Held, Holds, held_in
from treepos.framework.kind import KindDef, Role
from treepos.framework.pass_through import CHILD, Above, child_of, wrappings
from treepos.framework.placed import Placed
from treepos.framework.sets import READ_ONCE
from treepos.phases.compile.entry import entry_node
from treepos.phases.compile.validate import validate

type Resolve = Callable[[Built, Holds, NodePath, FieldPath, Above], Outcome[Built | None]]
"""What a ref brings in: given the ref as built, what its field holds, the node it stands in,
where it's written and the pass-throughs above it, the object its file holds, built, or the
findings that say why there's none."""


def build(
    document: object,
    *,
    catalogue: Catalogue,
    within: NodePath,
    file_node: NodePath,
    resolve: Resolve | None = None,
    above: Above = (),
    entry: bool = False,
    holds: Holds | None = None,
) -> Outcome[Built | None]:
    """The object a file holds, built, with the findings of everything written in it.

    `within` is the node the file's object sits in, and `file_node` the node the file is the input
    of: for a node kind, `within` and the object's handle. A ref is resolved through `resolve`.
    `above` are the pass-throughs above the file's object, in the files that bring it in; `entry`
    says the file is a child node's entry, so its object is that node whatever it holds; `holds`
    is what the field the file stands in holds, if one does.
    """
    walk = _Walk(catalogue, file_node, resolve, above, holds)
    built = walk.unwrapped(document, within=within, at=FieldPath(), entry=entry)
    return Outcome(built, tuple(walk.findings))


class _Walk:
    def __init__(
        self,
        catalogue: Catalogue,
        file_node: NodePath,
        resolve: Resolve | None,
        above: Above,
        holds: Holds | None,
    ) -> None:
        self.catalogue = catalogue
        self.file_node = file_node
        self.resolve = resolve
        self.above = above  # the pass-throughs above where the walk is
        self.holds = holds  # what the field the file stands in holds, if one does
        self.in_ref = False  # walking a ref's own fields, none of which may be a ref
        self.findings: list[Finding] = []

    def object(
        self,
        document: object,
        *,
        within: NodePath,
        at: FieldPath,
        entry: bool = False,
        holders: tuple[Holding, ...] = (),
    ) -> Built | None:
        outcome = validate(document, catalogue=self.catalogue, node=self.file_node)
        self.findings.extend(_under(at, outcome.findings))
        placed = outcome.value
        if placed is None:
            return None
        # A node kind needs a handle, which the catalogue checks, so a node always has one.
        is_node = _is_node(placed.definition, placed.spec, entry)
        node = within.child(cast(str, placed.handle)) if is_node else within
        if not self.in_ref:  # what's written in a ref is the ref's, put to them as one
            placed = self._bounded(placed, cast(Held, document), node, at, holders)
        children: list[Child] = []
        above = tuple(wrapper for wrapper, _ in self.above)
        outer = holders if placed.definition.kind.key is not None else ()
        for inner, field, holds, held in held_in(placed.spec):
            holding = (*outer, Holding(placed, tuple(field.split(".")), above))
            child = self.held(
                holding, held, holds, within=node, at=at / FieldPath(("spec",)) / inner
            )
            if child is not None:
                children.append(Child(inner, child))
        return Built(placed, node, tuple(children), at=at, file_node=self.file_node)

    def unwrapped(
        self, document: object, *, within: NodePath, at: FieldPath, entry: bool = False
    ) -> Built | None:
        """A file's object, built, or the child it passes through if it's a pass-through, wrapped:
        whoever holds the file takes the child as its position takes it."""
        declared = isinstance(document, dict)
        definition = _declared(self.catalogue, cast(Held, document)) if declared else None
        if definition is not None and definition.kind.role is Role.REF and self.holds is not None:
            return self.ref(cast(Held, document), self.holds, within=within, at=at)
        if definition is None or definition.kind.role is not Role.PASS_THROUGH:
            return self.object(document, within=within, at=at, entry=entry)
        wrapper = self.object(document, within=within, at=at)
        child = None if wrapper is None else self._child(wrapper, at)
        if wrapper is None or child is None:
            return None
        with self._inside(wrapper, child, within, self.holds, entry):
            child_at = at / FieldPath(("spec", CHILD))
            inner = self.unwrapped(child, within=within, at=child_at, entry=entry)
        return None if inner is None else replace(inner, wrapped_by=(wrapper, *inner.wrapped_by))

    @contextmanager
    def _inside(
        self, wrapper: Built, child: Held, within: NodePath, holds: Holds | None, entry: bool
    ) -> Generator[None]:
        """Walking `wrapper`'s child, with `wrapper` above it and its child's node: the node it
        is, as `object` will decide, or for a ref in a field `holds` says, the node its file is
        the entry of; for a pass-through, its own child's. A child that isn't valid is in
        `within`, as its findings will say."""
        node = _node_of(self.catalogue, child, within, holds, entry)
        outer = self.above
        self.above = (*outer, (wrapper, len(node.handles)))
        try:
            yield
        finally:
            self.above = outer

    def _child(self, wrapper: Built, at: FieldPath) -> Held | None:
        """What a pass-through passes through, if it's an object written as a mapping."""
        child = child_of(wrapper.placed)
        if isinstance(child, dict):
            return cast(Held, child)
        problem = "a pass-through's child is an object, written as a mapping"
        where = at / FieldPath(("spec", CHILD))
        self.findings.append(
            Finding(Code.SCHEMA_INVALID, self.file_node, {"problem": problem}, where)
        )
        return None

    def held(
        self,
        holders: tuple[Holding, ...],
        document: Held,
        holds: Holds,
        *,
        within: NodePath,
        at: FieldPath,
    ) -> Built | None:
        """A held object, once it's a kind its holder takes in its field, the last of `holders`."""
        definition = _declared(self.catalogue, document)
        if definition is not None and definition.kind.role is Role.REF:
            return self.ref(document, holds, within=within, at=at)
        if definition is not None and definition.kind.role is Role.PASS_THROUGH:
            return self.pass_through(holders, document, holds, within=within, at=at)
        if definition is not None and not self._takes(holds, definition, at, self.file_node):
            return None
        return self.object(document, within=within, at=at, holders=holders)

    def pass_through(
        self,
        holders: tuple[Holding, ...],
        document: Held,
        holds: Holds,
        *,
        within: NodePath,
        at: FieldPath,
    ) -> Built | None:
        """The child a pass-through stands in place of, held as `holds` takes it, and wrapped."""
        wrapper = self.object(document, within=within, at=at)
        child = None if wrapper is None else self._child(wrapper, at)
        if wrapper is None or child is None:
            return None
        inner_at = at / FieldPath(("spec", CHILD))
        with self._inside(wrapper, child, within, holds, False):
            inner = self.held(holders, child, holds, within=within, at=inner_at)
        return None if inner is None else replace(inner, wrapped_by=(wrapper, *inner.wrapped_by))

    def ref(self, document: Held, holds: Holds, *, within: NodePath, at: FieldPath) -> Built | None:
        """What a ref brings in, which may stand anywhere, checked as if written in its place."""
        if self.in_ref:
            problem = "a ref's own fields are never refs"
            self.findings.append(
                Finding(Code.SCHEMA_INVALID, self.file_node, {"problem": problem}, at)
            )
            return None
        before = len(self.findings)
        self.in_ref = True
        try:
            ref = self.object(document, within=within, at=at)
        finally:
            self.in_ref = False
        if ref is not None:
            self._bounded(ref.placed, document, ref.node, at)
        if ref is None or len(self.findings) > before:
            return None  # a ref written wrongly, or refused, points nowhere, as its findings say
        if self.resolve is None:
            raise ValueError("a ref was met in a walk given no way to resolve one")
        outcome = self.resolve(ref, holds, within, at, self.above)
        target = outcome.value
        if target is not None and not self._refs(ref, target, holds, within, at):
            return None
        self.findings.extend(outcome.findings)
        return target

    def _refs(
        self, ref: Built, target: Built, holds: Holds, within: NodePath, at: FieldPath
    ) -> bool:
        """Whether `ref` brings in `target`, the object its file holds. If not, that's the one
        finding about the file: what's inside was placed by a handle or a kind that's wrong, so its
        own findings could name a node beside this one. It's the mistake of whoever writes the
        file: a child node's, if the file is its entry, so a child never holds the node above it.
        That's the node the ref names, even where its file passes its place on to another.
        """
        handle = str(ref.placed.handle)
        node = entry_node(self.catalogue, holds, handle, within=within, otherwise=self.file_node)
        if target.placed.handle != ref.placed.handle:
            problem = f"the ref's file holds {target.placed.handle}, not {ref.placed.handle}"
            self.findings.append(Finding(Code.SCHEMA_INVALID, node, {"problem": problem}, at))
            return False
        return self._takes(holds, target.placed.definition, at, node)

    def _bounded(
        self,
        placed: Placed[Any],
        document: Held,
        node: NodePath,
        at: FieldPath,
        holders: tuple[Holding, ...] = (),
    ) -> Placed[Any]:
        """`placed`, validated from `document`, in `node` and written at `at`, put to every
        pass-through above it, each kind with its own, each given it as its file writes it; as it
        ends up, filled by the kind that fills it, a policy, the only one that does; each problem a
        finding."""
        spec = document.get("spec")
        written = cast(Held, spec) if isinstance(spec, dict) else {}

        def revalidate(filled: Held) -> Outcome[Placed[Any] | None]:
            return validate(
                document | {"spec": filled}, catalogue=self.catalogue, node=self.file_node
            )

        kinds = {w.placed.definition.kind.name: w.placed.definition.kind for w, _ in self.above}
        ends = placed
        for kind in kinds.values():
            if kind.bounds is None:
                continue
            own = wrappings(self.above, kind, len(node.handles))
            bounded = kind.bounds(own, Written(placed, written, revalidate, holders))
            for problem in bounded.problems:
                self.findings.append(
                    Finding(problem.code, self.file_node, problem.params, at / problem.at)
                )
            if bounded.placed is not placed:
                ends = bounded.placed
        return ends

    def _takes(self, holds: Holds, definition: KindDef[Any], at: FieldPath, node: NodePath) -> bool:
        """Whether a field that `holds` says takes the kind; if not, it's an error of `node`'s."""
        problem = not_held(holds, definition)
        if problem is not None:
            self.findings.append(Finding(Code.SCHEMA_INVALID, node, {"problem": problem}, at))
        return problem is None


def not_held(holds: Holds, definition: KindDef[Any]) -> str | None:
    """Why a field that `holds` says doesn't take the kind, if it doesn't."""
    if definition.kind.role is Role.CONTRACT:
        return None  # never written as an object, which validating it reports
    contract = definition.kind.implements
    held_as = contract if contract in holds.kinds else definition.name  # held by its contract
    if held_as not in holds.kinds:
        return f"this field holds {' or '.join(holds.kinds)}, not {definition.name}"
    return None


def object_node(document: object, catalogue: Catalogue, within: NodePath) -> NodePath:
    """The node a file's object is, read from the file's document before it's walked, as the walk
    will decide it: its handle's, under `within`, past any pass-throughs around it, if it's a
    node; else `within`."""
    if not isinstance(document, dict):
        return within
    return _node_of(catalogue, cast(Held, document), within, None, entry=False)


def _node_of(
    catalogue: Catalogue, document: Held, within: NodePath, holds: Holds | None, entry: bool
) -> NodePath:
    """The node `document` is, past any pass-throughs around it, before it's walked: the node it
    is, as `_Walk.object` will decide, or for a ref in a field `holds` says, the node its file is
    the entry of. One that isn't valid is in `within`, as its findings will say."""
    while (passed := _passed(catalogue, document)) is not None:
        document = passed
    definition, handle = _declared(catalogue, document), document.get("handle")
    if definition is None or not isinstance(handle, str):
        return within
    if definition.kind.role is Role.REF and holds is not None:
        return entry_node(catalogue, holds, handle, within=within, otherwise=within)
    return (
        within.child(handle) if _is_node(definition, _spec(definition, document), entry) else within
    )


def _passed(catalogue: Catalogue, document: Held) -> Held | None:
    """What `document` passes through, if it's a pass-through with a child written as one."""
    definition, spec = _declared(catalogue, document), document.get("spec")
    if definition is None or definition.kind.role is not Role.PASS_THROUGH:
        return None
    child = cast(dict[str, object], spec).get(CHILD) if isinstance(spec, dict) else None
    return cast(Held, child) if isinstance(child, dict) else None


def _declared(catalogue: Catalogue, document: Held) -> KindDef[Any] | None:
    """The definition `document` names, if it names one; validating it says why not."""
    kind = document.get("kind")
    if not isinstance(kind, str) or kind not in catalogue:
        return None
    return catalogue.definition(kind)


def _is_node(definition: KindDef[Any], spec: object, entry: bool) -> bool:
    """Whether an object is a node: its kind always is, or is when its spec says so, or when it's
    a child node's entry file's object. A spec that isn't valid is none."""
    kind = definition.kind
    if kind.node:
        return True
    if kind.node_when is None:
        return False
    return entry or (spec is not None and kind.node_when(spec))


def _spec(definition: KindDef[Any], document: Held) -> object:
    """`document`'s spec, or none if it isn't one: the walk reports why."""
    try:
        return definition.spec.model_validate(document.get("spec", {}), context=READ_ONCE)
    except ValidationError:
        return None


def _under(at: FieldPath, findings: tuple[Finding, ...]) -> Iterator[Finding]:
    for finding in findings:
        inner = finding.at or FieldPath()
        yield replace(finding, at=at / inner) if at.parts else finding

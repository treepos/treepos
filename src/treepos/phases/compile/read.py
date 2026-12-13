"""Reading one file into the tree: fetched through the source, rendered, then walked.

A file that can't be read or rendered is a finding about the node it's an input of, which holds
that node; every finding in a file says the file and the line it was written on. A line is the
files read from the top down, each with its renderer: a ref back to one already on its line is a
cycle, and a line has at most `MAX_HOPS` files, the top one counting as the first. Each file is
read inside the one that refs it, so the cap is treepos's own guard against a line deep enough to
crash the read, not a rule on how a tree is laid out; a line that would crash short of it is
refused at the ref that went too deep, the same way. A file is read knowing what the field it
stands in holds, so a ref that is its object is resolved as one written in its place would be; the
top file, which no field holds, holds its object itself.
"""

from dataclasses import replace

from treepos.core.codes import Code
from treepos.core.files import FileAt
from treepos.core.findings import Finding
from treepos.core.outcome import Outcome
from treepos.core.paths import FieldPath, NodePath
from treepos.framework.built import Built
from treepos.framework.holds import Holds
from treepos.framework.kind import Role
from treepos.framework.parts import LocateError
from treepos.framework.pass_through import Above
from treepos.phases.compile.entry import entry_node
from treepos.phases.compile.lines import line_of
from treepos.phases.compile.reading import Reading
from treepos.phases.compile.walk import Resolve, build
from treepos.ports.renderer import Failure, Rendered, RenderFailure, Scope
from treepos.ports.source import NoRepo, NotAFile, SourceError

MAX_HOPS = 32  # well short of a crash, unless each file nests its refs very deeply

type Line = tuple[tuple[FileAt, str], ...]  # each file read on the way here, and its renderer


def read_file(
    at: FileAt,
    reading: Reading,
    *,
    renderer: str,
    within: NodePath,
    file_node: NodePath,
    line: Line = (),
    above: Above = (),
    entry: bool = False,
    holds: Holds | None = None,
) -> Outcome[Built | None]:
    """The object `at` holds, built, with every finding in it located; `above` are the
    pass-throughs above it, in the files that bring it in, and `holds` what the field it stands in
    holds, none for the top file."""
    line = (*line, (at, renderer))
    scope = Scope(entry=at.path, read=lambda path: reading.source.read(replace(at, path=path)))
    if renderer not in reading.renderers:
        params = {"renderer": renderer}
        return Outcome(None, (Finding(Code.RENDERER_NOT_ALLOWED, file_node, params, file=at),))
    try:
        rendered = reading.renderers[renderer].render(scope)
    except SourceError as error:
        return Outcome(None, (_unreadable(error, at, file_node, reading),))
    except RenderFailure as failure:
        return Outcome(None, (_render_finding(failure, at, file_node),))
    walked = build(
        rendered.value,
        catalogue=reading.catalogue,
        within=within,
        file_node=file_node,
        resolve=_resolver(at, reading, file_node, line),
        above=above,
        entry=entry,
        holds=holds,
    )
    findings = tuple(_located(f, at, rendered) for f in walked.findings)
    top = None if walked.value is None else _written(walked.value, at, rendered)
    if top is not None and top.placed.definition.kind.role is Role.REF:
        why = "the runner file, the tree's top, holds its object itself, never a ref to one"
        problem = {"problem": why}
        stands = Finding(Code.SCHEMA_INVALID, file_node, problem, FieldPath(), at, 1)
        return Outcome(None, (*findings, stands))
    return Outcome(top, findings)


def _resolver(file: FileAt, reading: Reading, file_node: NodePath, line: Line) -> Resolve:
    """How a ref in `file` is resolved: located from where it's written, then read in turn."""

    def resolve(
        ref: Built, holds: Holds, within: NodePath, at: FieldPath, above: Above
    ) -> Outcome[Built | None]:
        locate = ref.placed.definition.kind.locate
        assert locate is not None  # every ref's kind locates, which the catalogue checks
        try:
            located = locate(ref, file, reading.in_full)
        except LocateError as error:
            params = {"problem": f"the ref points nowhere: {error}"}
            where = at / FieldPath(("spec",))
            return Outcome(None, (Finding(Code.SCHEMA_INVALID, file_node, params, where),))
        target, renderer = located.file, located.renderer or reading.default_renderer
        if (target, renderer) in line:
            steps = " → ".join(str(each) for each, _ in (*line, (target, renderer)))
            params = {"file": str(file), "target": str(target), "steps": steps}
            return Outcome(None, (Finding(Code.REF_CYCLE, file_node, params, at),))
        if len(line) >= MAX_HOPS:
            return _too_deep(line, file_node, at)
        # A child node's entry file is that node's input; any other file is its referrer's.
        node = entry_node(
            reading.catalogue,
            holds,
            str(ref.placed.handle),
            within=within,
            otherwise=file_node,
        )
        if renderer not in reading.renderers:
            params = {"renderer": renderer}
            return Outcome(None, (Finding(Code.RENDERER_NOT_ALLOWED, file_node, params, at),))
        try:
            read = read_file(
                target,
                reading,
                renderer=renderer,
                within=within,
                file_node=node,
                line=line,
                above=above,
                entry=node == within.child(str(ref.placed.handle)),
                holds=holds,
            )
        except RecursionError:  # the line nests too deeply to read, short of the cap; a runaway
            # recursion in what reads the file would be refused here too, as too deep
            return _too_deep(line, file_node, at)
        return Outcome(read.value, tuple(_at_the_ref(f, target, at) for f in read.findings))

    return resolve


def _too_deep(line: Line, file_node: NodePath, at: FieldPath) -> Outcome[Built | None]:
    params = {"hop": str(len(line) + 1), "cap": str(MAX_HOPS)}
    return Outcome(None, (Finding(Code.REF_DEPTH_EXCEEDED, file_node, params, at),))


def _written(built: Built, at: FileAt, rendered: Rendered) -> Built:
    """`built`, and each object in it from this file, marked with the file and its lines: the
    pass-throughs around it too, which may be in this file though it was brought in by a ref."""
    wrapped = tuple(
        w if w.file is not None else _written(w, at, rendered) for w in built.wrapped_by
    )
    if built.file is not None:
        return replace(built, wrapped_by=wrapped)  # brought in by a ref, and marked by its file
    children = tuple(replace(c, built=_written(c.built, at, rendered)) for c in built.children)
    return replace(built, children=children, file=at, lines=rendered.lines, wrapped_by=wrapped)


def _unreadable(error: SourceError, at: FileAt, node: NodePath, reading: Reading) -> Finding:
    """Why `at` can't be read: its repo isn't there, and is one the tree may make; it isn't a file,
    which a ref/file shares; or some other reason, which the source says."""
    params = {"file": str(at), "problem": str(error)}
    match error:
        case NoRepo(repo=repo) if reading.may_make(repo):
            return Finding(Code.REF_REPO_MISSING, node, params | {"file_path": at.path}, file=at)
        case NotAFile():
            return Finding(Code.REF_NOT_A_FILE, node, params, file=at)
        case _:
            return Finding(Code.REF_UNREADABLE, node, params, file=at)


_UNREADABLE = frozenset({Code.REF_UNREADABLE, Code.REF_REPO_MISSING, Code.REF_NOT_A_FILE})


def _at_the_ref(finding: Finding, target: FileAt, at: FieldPath) -> Finding:
    """A file that couldn't be read is reported at the ref, in the file holding it."""
    if finding.code in _UNREADABLE and finding.file == target and finding.at is None:
        return replace(finding, file=None, line=None, at=at)
    return finding


def _render_finding(failure: RenderFailure, at: FileAt, node: NodePath) -> Finding:
    code = Code.YAML_NOT_STRICT if failure.failure is Failure.NOT_STRICT else Code.RENDER_ERROR
    return Finding(code, node, {"problem": failure.message}, file=at, line=failure.line)


def _located(finding: Finding, at: FileAt, rendered: Rendered) -> Finding:
    if finding.file is not None:
        return finding  # found in a file a ref brought in, and located there
    line = line_of(finding.at or FieldPath(), rendered.lines)
    return replace(finding, file=at, line=line)

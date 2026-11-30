"""The result header: what every command's result starts with, in the result format's subset.

Findings are ordered by node, file and line. Each keeps its code's default level until the
runner's `checks` can change it, and says where it was written once a file was read: its repo,
revision, file and line, with the field's path among its params. The tree is named by its
`tree_id`, the ID its runner object declares, where the run read it, and the account it read or
applied as is its `identity`, or none. The treepos that ran is its `engine`: its version, and the
ref of the action it ran as, where one did. The format's `scope`, `overrides` and
`not_checked`, and a finding's link, column, commit, `via`, `related` and `lowered_by`, come with
what makes them.
"""

from collections.abc import Iterable, Sequence
from importlib.metadata import version

from treepos.adapters.github_api.api import Account
from treepos.core.codes import Severity
from treepos.core.files import Commit, FileAt
from treepos.core.findings import Finding
from treepos.core.json import JSON

RESULT = "0.1.0"  # the result format's version


def header(
    command: str,
    findings: Sequence[Finding],
    *,
    sources: Sequence[tuple[str, str]],
    preview: Sequence[str],
    tree_id: str | None = None,
    identity: Account | None = None,
    engine_ref: str | None = None,
) -> dict[str, JSON]:
    """The header; `sources` are the source overrides read, each a repo and its local folder."""
    levels = [finding.code.info.severity.value for finding in findings]
    counts: dict[str, JSON] = {level: levels.count(level) for level in ("error", "warning", "info")}
    return {
        "result": RESULT,
        "command": command,
        "engine": {"version": version("treepos"), "ref": engine_ref},
        "ok": Severity.ERROR.value not in levels,
        "counts": counts,
        "tree_id": tree_id,
        "identity": None if identity is None else {"login": identity.login, "id": identity.id},
        "sources": [{"key": key, "path": path} for key, path in sources],
        "preview": list(preview),
        "findings": [_finding(each) for each in ordered(findings)],
    }


def ordered(findings: Iterable[Finding]) -> list[Finding]:
    """Findings in the order a result lists them: by node, file and line."""
    return sorted(findings, key=_place)


def _place(finding: Finding) -> tuple[str, str, int]:
    file = "" if finding.file is None else str(finding.file)
    return (str(finding.node), file, finding.line or 0)


def _finding(finding: Finding) -> JSON:
    params: dict[str, JSON] = {} if finding.at is None else {"path": str(finding.at)}
    return {
        "code": finding.code.value,
        "level": finding.code.info.severity.value,
        "node": str(finding.node),
        "summary": finding.summary,
        "location": None if finding.file is None else _location(finding.file, finding.line),
        "params": params | dict(finding.params),
    }


def _location(file: FileAt, line: int | None) -> JSON:
    revision = file.revision.sha if isinstance(file.revision, Commit) else file.revision.name
    return {"repo": file.repo, "revision": revision, "file": file.path, "line": line}

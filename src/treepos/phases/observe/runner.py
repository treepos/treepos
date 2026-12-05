"""The observe phase: each object type's live objects, read once for the org.

A read that fails is unknown, never empty: nothing is planned from it. A type's collection is the
org's, so its read failing is a `live_unreadable` finding about the org, which holds it. A reader
fails only with a `ReadError`, as its port says; anything else it raises is a bug in it, and stops
the run.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.live import Unknown
from treepos.core.outcome import Outcome
from treepos.core.paths import NodePath
from treepos.ports.github import Reader, ReadError


@dataclass(frozen=True)
class Snapshot:
    org: str  # read from, so a snapshot is never planned against another org's tree
    live: Mapping[str, Mapping[str, Any] | Unknown]  # by object type, then by address


def observe(org: str, readers: Mapping[str, Reader[Any]], *, root: NodePath) -> Outcome[Snapshot]:
    """What GitHub has of each object type in `org`; `root` is the node a failed read holds."""
    live: dict[str, Mapping[str, Any] | Unknown] = {}
    findings: list[Finding] = []
    for name, reader in readers.items():
        try:
            live[name] = reader.read(org)
        except ReadError as error:
            unknown = live[name] = Unknown(str(error))
            params = {"type": name, "reason": unknown.reason}
            findings.append(Finding(Code.LIVE_UNREADABLE, root, params))
    return Outcome(Snapshot(org, live), tuple(findings))

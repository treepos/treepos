"""A phase's result: its value, and the findings it made on the way."""

from dataclasses import dataclass

from treepos.core.findings import Finding


@dataclass(frozen=True)
class Outcome[T]:
    value: T
    findings: tuple[Finding, ...] = ()

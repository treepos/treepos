"""A repo's ruleset as GitHub keeps it: its repo, its name, the refs it covers (its
`conditions.ref_name.include`) and those it leaves out (`exclude`), its rules by type, each with its
parameters as GitHub names them, its bypass actors as GitHub lists them, its enforcement, what it
targets, and its ID once it exists; only branch rulesets are read, until tag and push rules arrive.
Whether the repo is public is the desired one's, for what the org's plan offers (`limits.py`), and
is never compared.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field

from treepos.core.json import JSON

ACTIVE = "active"
BRANCH = "branch"

type Rules = Mapping[str, Mapping[str, JSON]]  # by type, its parameters


@dataclass(frozen=True)
class Ruleset:
    repo: str  # the repo's name
    name: str
    include: tuple[str, ...] = ()
    rules: Rules = field(default_factory=dict[str, Mapping[str, JSON]])
    bypass: tuple[JSON, ...] = ()
    enforcement: str = ACTIVE
    id: int | None = None
    exclude: tuple[str, ...] = ()
    target: str = BRANCH
    public: bool = field(default=True, compare=False)

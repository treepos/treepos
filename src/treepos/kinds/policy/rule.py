"""One rule of a policy: what it matches, and any of `writable`, `validate`, `distinct`, `required`
and `deny`. Every rule applies, and none changes anything.

`writable` is default deny: `*` is every field, a field path that field and what's under it, and
`!path` takes it out of what every rule of the policy makes writable on the kind. `deny` fails
every match, whatever else the rule says.
"""

from typing import Annotated

from pydantic import AfterValidator, Field

from treepos.framework.handle import Handle
from treepos.framework.many import Many
from treepos.framework.sets import Set
from treepos.framework.spec import Spec
from treepos.kinds.policy.check import Check
from treepos.kinds.policy.match import Exclude, Match
from treepos.kinds.policy.patterns.field_path import CheckPathText, allowed

DENIED = "!"  # before a path in `writable`, which it takes out


def _writable(entry: str) -> str:
    allowed(entry.removeprefix(DENIED), elements=False, opened=True)  # a list is written whole
    return entry


type Writable = Annotated[str, AfterValidator(_writable)]  # a field path, or one taken out


class Distinct(Spec):
    path: CheckPathText
    max: Annotated[int, Field(ge=0)]


class Rule(Spec):
    handle: Handle  # its name in errors and plans: a label, written as a handle is
    match: Match
    exclude: Exclude | None = None
    writable: Set[Writable] = ()
    validate_: Many[Check] = Field(default=(), alias="validate")
    distinct: Distinct | None = None
    required: bool = False
    deny: bool = False

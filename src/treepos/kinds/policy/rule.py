"""One rule of a policy: what it matches, and any of `writable`, `validate`, `defaults`, `distinct`,
`required` and `deny`. Every rule applies, and only `defaults` fill anything: a path the matched
object's own file leaves unwritten.

`match` is a rule's scope, and everything else in it applies there. `writable` is default deny: `*`
is every field, a field path that field and what's under it, `[]` each element of a list, and
`!path` takes it out of every object the rule matches, whatever another rule grants. `deny` fails
every match, whatever else the rule says.
"""

from typing import Annotated, Any

from pydantic import AfterValidator, Field

from treepos.framework.handle import Handle
from treepos.framework.many import Many
from treepos.framework.sets import Set
from treepos.framework.spec import Spec
from treepos.kinds.policy.check import Check, Condition
from treepos.kinds.policy.match import Exclude, Match
from treepos.kinds.policy.patterns.field_path import DefaultPathText, PathText, allowed

DENIED = "!"  # before a path in `writable`, which it takes out


def _writable(entry: str) -> str:
    allowed(entry.removeprefix(DENIED), opened=True)
    return entry


type Writable = Annotated[str, AfterValidator(_writable)]  # a field path, or one taken out


class Distinct(Spec):
    path: PathText
    max: Annotated[int, Field(ge=0)]


class Default(Spec):
    """A value filled at `path` where the matched object's own file has no key there."""

    path: DefaultPathText
    value: Any  # whatever the field takes: the kind's validation says whether it fits
    when: Many[Condition] = ()  # every one must hold on the object as written for it to apply


class Rule(Spec):
    handle: Handle  # its name in errors and plans: a label, written as a handle is
    match: Match
    exclude: Exclude | None = None
    writable: Set[Writable] = ()
    validate_: Many[Check] = Field(default=(), alias="validate")
    defaults: Many[Default] = ()
    distinct: Distinct | None = None
    required: bool = False
    deny: bool = False

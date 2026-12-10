"""One rule of a policy: what it matches, and any of `writable`, `validate`, `distinct`, `required`
and `deny`. Every rule applies, and none changes anything.

`writable` is default deny: `*` is every field, a field path that field and what's under it, and
`!path` takes it out of what every rule of the policy makes writable on the kind. `deny` fails
every match, so it's an error with `validate` or `required`.
"""

from typing import Annotated, Self

from pydantic import AfterValidator, Field, model_validator

from treepos.framework.handle import Handle
from treepos.framework.many import Many
from treepos.framework.spec import Spec
from treepos.kinds.policy.check import Check
from treepos.kinds.policy.match import Exclude, Match
from treepos.kinds.policy.patterns.field_path import FieldPathText, field_path

DENIED = "!"  # before a path in `writable`, which it takes out


def _writable(entry: str) -> str:
    field_path(entry.removeprefix(DENIED))
    return entry


type Writable = Annotated[str, AfterValidator(_writable)]  # a field path, or one taken out


class Distinct(Spec):
    path: FieldPathText
    max: Annotated[int, Field(ge=0)]


class Rule(Spec):
    handle: Handle  # its name in errors and plans: a label, written as a handle is
    match: Match
    exclude: Exclude | None = None
    writable: Many[Writable] = ()
    validate_: Many[Check] = Field(default=(), alias="validate")
    distinct: Distinct | None = None
    required: bool = False
    deny: bool = False

    @model_validator(mode="after")
    def _deny_alone(self) -> Self:
        if self.deny and self.validate_:
            raise ValueError(f"rule {self.handle} denies what it matches, so validates nothing")
        if self.deny and self.required:
            raise ValueError(f"rule {self.handle} denies what it matches, so can't require it")
        return self

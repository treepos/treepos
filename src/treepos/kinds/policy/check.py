"""One check of a rule's `validate`: a path into the matched object's `spec`, and the keywords its
value must satisfy as it ends up, each of which must hold.

A check has at least one keyword; `const` with `in` is an error, and so is a `min` above the
`max`. `when` holds checks of the same object, without `when` of their own, that must hold for the
check to apply.
"""

from collections.abc import Mapping
from typing import Annotated, Self

from pydantic import Field, model_validator

from treepos.framework.many import Many
from treepos.framework.one_of import one_of
from treepos.framework.spec import Spec
from treepos.framework.written import NUMBER, TEXT, TRUE_OR_FALSE
from treepos.kinds.policy.patterns.field_path import FieldPathText
from treepos.kinds.policy.patterns.name import NamePatternText

# what `const` and `in` compare: a value, or an element
type Scalar = Annotated[str | int | float | bool, one_of(TEXT, NUMBER, TRUE_OR_FALSE)]
type Number = Annotated[int | float, one_of(NUMBER)]

KEYWORDS: Mapping[str, str] = {  # each keyword's field, and its name as config writes it
    "const": "const",
    "in_": "in",
    "glob": "glob",
    "min": "min",
    "max": "max",
    "includes": "includes",
}


class Condition(Spec):
    """A check that holds or doesn't, with no condition of its own: what `when` is made of."""

    path: FieldPathText
    const: Scalar | None = None
    in_: Annotated[Many[Scalar], Field(min_length=1)] | None = Field(default=None, alias="in")
    glob: Annotated[Many[NamePatternText], Field(min_length=1)] | None = None
    min: Number | None = None
    max: Number | None = None
    includes: Annotated[Many[Scalar], Field(min_length=1)] | None = None

    @model_validator(mode="after")
    def _keywords(self) -> Self:
        if all(getattr(self, field) is None for field in KEYWORDS):
            written = ", ".join(KEYWORDS.values())
            raise ValueError(f"a check on {self.path} has no keyword, one of {written}")
        if self.const is not None and self.in_ is not None:
            raise ValueError(f"a check on {self.path} has const and in: one value, or a list")
        if self.min is not None and self.max is not None and self.min > self.max:
            raise ValueError(f"a check on {self.path} has a min above its max")
        return self


class Check(Condition):
    when: Many[Condition] = ()  # every one must hold on the object for this check to apply

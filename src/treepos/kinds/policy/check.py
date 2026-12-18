"""One check, of a rule's `validate` or of a `when`: a path into the matched object's `spec`, and
the keywords its value must satisfy, each of which must hold.

A check has at least one keyword, and every keyword it has must hold, so a `min` above its `max`
holds for no value. `some` holds checks, each with no `some` of its own, that one element of a
list must meet together, each path read from the element.
"""

from collections.abc import Mapping
from typing import Annotated, Self

from pydantic import Field, model_validator

from treepos.framework.many import Many
from treepos.framework.one_of import one_of
from treepos.framework.sets import Set
from treepos.framework.spec import Spec
from treepos.framework.written import NUMBER, TEXT, TRUE_OR_FALSE
from treepos.kinds.policy.patterns.field_path import PathText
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
    "some": "some",
}


class Element(Spec):
    """A check on one element of a list: what `some` is made of."""

    path: PathText
    const: Scalar | None = None
    in_: Annotated[Set[Scalar], Field(min_length=1)] | None = Field(default=None, alias="in")
    glob: Annotated[Set[NamePatternText], Field(min_length=1)] | None = None
    min: Number | None = None
    max: Number | None = None
    includes: Annotated[Set[Scalar], Field(min_length=1)] | None = None

    @model_validator(mode="after")
    def _keywords(self) -> Self:
        if all(getattr(self, field, None) is None for field in KEYWORDS):
            written = ", ".join(KEYWORDS.values())
            raise ValueError(f"a check on {self.path} has no keyword, one of {written}")
        return self


class Check(Element):
    some: Annotated[Many[Element], Field(min_length=1)] | None = None

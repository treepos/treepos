"""A name pattern: an exact value, a prefix and one `*`, or `*` alone, as a check's `glob` takes.

`*` is one or more characters and stands only as the last; `\\*` is a literal star and `\\\\` a
literal backslash, and a `\\` before anything else, or at the end, is an error. A pattern is
matched against the value as written, folding ASCII case only, and a value that isn't a string
never matches. One lies inside another as research's name pattern says: anything inside `*`, a
prefix inside a prefix its own starts with, and an exact value inside a prefix it's longer than.
"""

from dataclasses import dataclass
from typing import Annotated

from pydantic import AfterValidator


@dataclass(frozen=True)
class NamePattern:
    text: str  # as written
    fixed: str  # the value, or the prefix before `*`, unescaped and folded
    open: bool  # whether it ends in `*`, so matches what's longer

    def matches(self, value: object) -> bool:
        if not isinstance(value, str):
            return False
        folded = _fold(value)
        if not self.open:
            return folded == self.fixed
        return folded.startswith(self.fixed) and len(folded) > len(self.fixed)

    def inside(self, other: NamePattern) -> bool:
        """Whether everything this matches, `other` matches too."""
        if not other.open:
            return not self.open and self.fixed == other.fixed
        if self.open:
            return self.fixed.startswith(other.fixed)
        return other.matches(self.fixed)


def name_pattern(text: str) -> NamePattern:
    """`text` read as a name pattern; a `ValueError` saying what's wrong if it isn't one."""
    fixed: list[str] = []
    index, length = 0, len(text)
    while index < length:
        char = text[index]
        if char == "\\":
            following = text[index + 1] if index + 1 < length else None
            if following not in ("*", "\\"):
                raise ValueError(f"{text!r} isn't a name pattern: a \\ escapes only * or \\")
            fixed.append(following)
            index += 2
        elif char == "*":
            if index != length - 1:
                raise ValueError(f"{text!r} isn't a name pattern: * stands only once, as the last")
            return NamePattern(text, _fold("".join(fixed)), open=True)
        else:
            fixed.append(char)
            index += 1
    if not fixed:
        raise ValueError("'' isn't a name pattern: a value, a prefix and *, or *")
    return NamePattern(text, _fold("".join(fixed)), open=False)


def _fold(value: str) -> str:
    """ASCII letters lowered, and nothing else: GitHub's comparison, the same in every language."""
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in value)


def _parsed(text: str) -> str:
    name_pattern(text)
    return text


type NamePatternText = Annotated[str, AfterValidator(_parsed)]  # a name pattern, as written

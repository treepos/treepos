"""A team's slug as treepos knows it, derived from its name as GitHub derives its own.

GitHub's docs say it "replaces special characters in the name string, changes all words to
lowercase, and replaces spaces with a `-` separator", so `My TEam Näme` becomes `my-team-name`.
The rest is read as Rails' `parameterize`, which the sandbox org's tests bear out for `Søren`,
which becomes `soren`, and `!!!` and `チーム`, which become `team`; the rest is unverified. A Latin
letter with no accent to drop is written as Rails' table writes it, then each accent is dropped;
anything but an ASCII letter, a digit or `_` is a separator; and a name with nothing left is given
`team`. GitHub's own slug isn't always the name's (a team named `Engineering` was given
`engineering-1`), so the GitHub adapter reads it, and names each team to GitHub's API by it.
"""

import re
import unicodedata

_SEPARATORS = re.compile(r"[^a-z0-9_]+")
# Rails' table for the characters with no accent to drop, lowercased: Latin letters, and the
# multiplication sign.
_LATIN = {
    "æ": "ae", "ð": "d", "ø": "o", "þ": "th", "ß": "ss", "đ": "d", "ħ": "h", "ĳ": "ij", "ĸ": "k",
    "ŀ": "l", "ł": "l", "ŉ": "'n", "ŋ": "ng", "œ": "oe", "ŧ": "t",
    "\N{LATIN SMALL LETTER DOTLESS I}": "i", "\N{MULTIPLICATION SIGN}": "x",
}  # fmt: skip
NOTHING_LEFT = "team"  # the slug GitHub gives a name with no letter, digit or `_` to keep


def slug(name: str) -> str:
    latin = "".join(_LATIN.get(c, c) for c in name.lower())
    unaccented = "".join(
        c for c in unicodedata.normalize("NFD", latin) if not unicodedata.combining(c)
    )
    return _SEPARATORS.sub("-", unaccented).strip("-") or NOTHING_LEFT

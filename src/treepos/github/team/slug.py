"""A team's slug as treepos knows it, derived from its name as GitHub derives its own.

GitHub's docs say it "replaces special characters in the name string, changes all words to
lowercase, and replaces spaces with a `-` separator", so `My TEam Näme` becomes `my-team-name`.
The rest is Rails' `parameterize`, as the sandbox org's tests show: the name composed (NFC), each
character outside ASCII written as Rails' table writes it, any other a separator, so `Søren`
becomes `soren` and `Việt` `vi-t`; then lowercased, with anything but an ASCII letter, a digit or
`_` a separator; and a name with nothing left, such as `!!!` or `チーム`, given `team`. GitHub's own
slug isn't always the name's (a team named `Engineering` was given `engineering-1`), so a team's
slug is read from GitHub, and each team is named to GitHub's API by it.
"""

import re
import unicodedata

_SEPARATORS = re.compile(r"[^a-z0-9_]+")
# ruby-i18n's DEFAULT_APPROXIMATIONS, unchanged: the table Rails' `parameterize` writes a character
# outside ASCII with.
_RAILS = {
    "À": "A", "Á": "A", "Â": "A", "Ã": "A", "Ä": "A", "Å": "A", "Æ": "AE", "Ç": "C", "È": "E",
    "É": "E", "Ê": "E", "Ë": "E", "Ì": "I", "Í": "I", "Î": "I", "Ï": "I", "Ð": "D", "Ñ": "N",
    "Ò": "O", "Ó": "O", "Ô": "O", "Õ": "O", "Ö": "O", "\N{MULTIPLICATION SIGN}": "x", "Ø": "O",
    "Ù": "U", "Ú": "U", "Û": "U", "Ü": "U", "Ý": "Y", "Þ": "Th", "ß": "ss", "ẞ": "SS", "à": "a",
    "á": "a", "â": "a", "ã": "a", "ä": "a", "å": "a", "æ": "ae", "ç": "c", "è": "e", "é": "e",
    "ê": "e", "ë": "e", "ì": "i", "í": "i", "î": "i", "ï": "i", "ð": "d", "ñ": "n", "ò": "o",
    "ó": "o", "ô": "o", "õ": "o", "ö": "o", "ø": "o", "ù": "u", "ú": "u", "û": "u", "ü": "u",
    "ý": "y", "þ": "th", "ÿ": "y", "Ā": "A", "ā": "a", "Ă": "A", "ă": "a", "Ą": "A", "ą": "a",
    "Ć": "C", "ć": "c", "Ĉ": "C", "ĉ": "c", "Ċ": "C", "ċ": "c", "Č": "C", "č": "c", "Ď": "D",
    "ď": "d", "Đ": "D", "đ": "d", "Ē": "E", "ē": "e", "Ĕ": "E", "ĕ": "e", "Ė": "E", "ė": "e",
    "Ę": "E", "ę": "e", "Ě": "E", "ě": "e", "Ĝ": "G", "ĝ": "g", "Ğ": "G", "ğ": "g", "Ġ": "G",
    "ġ": "g", "Ģ": "G", "ģ": "g", "Ĥ": "H", "ĥ": "h", "Ħ": "H", "ħ": "h", "Ĩ": "I", "ĩ": "i",
    "Ī": "I", "ī": "i", "Ĭ": "I", "ĭ": "i", "Į": "I", "į": "i", "İ": "I",
    "\N{LATIN SMALL LETTER DOTLESS I}": "i", "Ĳ": "IJ", "ĳ": "ij", "Ĵ": "J", "ĵ": "j", "Ķ": "K",
    "ķ": "k", "ĸ": "k", "Ĺ": "L", "ĺ": "l", "Ļ": "L", "ļ": "l", "Ľ": "L", "ľ": "l", "Ŀ": "L",
    "ŀ": "l", "Ł": "L", "ł": "l", "Ń": "N", "ń": "n", "Ņ": "N", "ņ": "n", "Ň": "N", "ň": "n",
    "ŉ": "'n", "Ŋ": "NG", "ŋ": "ng", "Ō": "O", "ō": "o", "Ŏ": "O", "ŏ": "o", "Ő": "O", "ő": "o",
    "Œ": "OE", "œ": "oe", "Ŕ": "R", "ŕ": "r", "Ŗ": "R", "ŗ": "r", "Ř": "R", "ř": "r", "Ś": "S",
    "ś": "s", "Ŝ": "S", "ŝ": "s", "Ş": "S", "ş": "s", "Š": "S", "š": "s", "Ţ": "T", "ţ": "t",
    "Ť": "T", "ť": "t", "Ŧ": "T", "ŧ": "t", "Ũ": "U", "ũ": "u", "Ū": "U", "ū": "u", "Ŭ": "U",
    "ŭ": "u", "Ů": "U", "ů": "u", "Ű": "U", "ű": "u", "Ų": "U", "ų": "u", "Ŵ": "W", "ŵ": "w",
    "Ŷ": "Y", "ŷ": "y", "Ÿ": "Y", "Ź": "Z", "ź": "z", "Ż": "Z", "ż": "z", "Ž": "Z", "ž": "z",
    "Ǫ": "O", "ǫ": "o", "Ǭ": "O", "ǭ": "o",
}  # fmt: skip
NOTHING_LEFT = "team"  # the slug GitHub gives a name with no letter, digit or `_` to keep


def slug(name: str) -> str:
    composed = unicodedata.normalize("NFC", name)
    latin = "".join(c if c.isascii() else _RAILS.get(c, "-") for c in composed)
    return _SEPARATORS.sub("-", latin.lower()).strip("-") or NOTHING_LEFT

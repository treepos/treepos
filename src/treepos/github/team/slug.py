"""A team's slug as treepos knows it, derived from its name as GitHub derives its own.

GitHub's docs say it "replaces special characters in the name string, changes all words to
lowercase, and replaces spaces with a `-` separator", so `My TEam Näme` becomes `my-team-name`.
Which characters count as special is unpublished. This reading drops accents, then treats anything
but an ASCII letter, a digit or `_` as a separator; it's unverified until the sandbox org's
contract tests confirm it against GitHub. GitHub's own slug isn't always the name's (a team named
`Engineering` was given `engineering-1`), so the GitHub adapter reads it, and names each team to
GitHub's API by it.
"""

import re
import unicodedata

_SEPARATORS = re.compile(r"[^a-z0-9_]+")


def slug(name: str) -> str:
    unaccented = "".join(
        c for c in unicodedata.normalize("NFKD", name) if not unicodedata.combining(c)
    )
    return _SEPARATORS.sub("-", unaccented.lower()).strip("-")

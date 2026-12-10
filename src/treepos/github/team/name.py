"""A team's name, as GitHub takes one: some text that has a slug (`slug.py`), no longer than the
community reports, since GitHub doesn't document it."""

from typing import Annotated

from pydantic import AfterValidator

from treepos.github.team.slug import slug

LONGEST = 255  # characters


def _team_name(name: str) -> str:
    if not slug(name) or len(name) > LONGEST:
        raise ValueError(
            f"{name!r} isn't a team's name: some text with a letter or digit, at most {LONGEST}"
            " long"
        )
    return name


type TeamName = Annotated[str, AfterValidator(_team_name)]

"""A team's name, as GitHub takes one: some text that isn't blank, no longer than the sandbox tests
show GitHub takes (`tests/adapters/github_api/test_teams_sandbox.py`), since GitHub doesn't
document it. Any such name has a slug (`slug.py`)."""

from typing import Annotated

from pydantic import AfterValidator

LONGEST = 255  # characters


def _team_name(name: str) -> str:
    if not name.strip() or len(name) > LONGEST:
        raise ValueError(
            f"{name!r} isn't a team's name: some text that isn't blank, at most {LONGEST} long"
        )
    return name


type TeamName = Annotated[str, AfterValidator(_team_name)]

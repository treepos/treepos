"""`team`: a GitHub team's name, parent, privacy and members, and its provider settings, each left
as GitHub has it unless written.

Teams are told apart by slug, as GitHub tells them apart, so names are compared by slug too. A
setting that's neither the team's own nor a provider setting is refused as unknown.
"""

from typing import Annotated, Literal, Self

from pydantic import AfterValidator, model_validator

from treepos.framework.former_names import check_former_names
from treepos.framework.holds import Held, Holds
from treepos.framework.many import Many
from treepos.framework.spec import Spec
from treepos.github.team.nesting import NESTS, nests
from treepos.github.team.provider import TeamProviderSettings
from treepos.github.team.slug import slug


def _team_name(name: str) -> str:
    # At most 255 characters is reported by the community, not documented by GitHub.
    if not slug(name) or len(name) > 255:
        raise ValueError(
            f"{name!r} isn't a team's name: some text with a letter or digit, at most 255 long"
        )
    return name


type TeamName = Annotated[str, AfterValidator(_team_name)]


def _no_members() -> Held:
    """An empty list, which writes nothing: a default is never what a team's writers wrote."""
    return {"kind": "member_source/list", "spec": {}}


class TeamGitHub(TeamProviderSettings):
    name: TeamName
    parent: TeamName | None = None
    privacy: Literal["secret", "closed"] | None = None  # GitHub's default when left out
    members: Annotated[Held, Holds("member_source")] = _no_members()

    @model_validator(mode="after")
    def _nesting(self) -> Self:
        if self.parent is not None and slug(self.parent) == slug(self.name):
            raise ValueError("a team is never its own parent")
        if self.parent is not None and self.privacy is not None and not nests(self.privacy):
            raise ValueError(
                f"a team with a parent is {NESTS}: GitHub nests no {self.privacy} team"
            )
        return self


class TeamSpec(Spec):
    github: TeamGitHub
    previously: Many[TeamName] = ()  # former GitHub names, under which a live team is renamed

    @model_validator(mode="after")
    def _former_names(self) -> Self:
        check_former_names(self.github.name, self.previously, slug)
        return self

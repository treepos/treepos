"""`repository` 0.1: a repo's GitHub name, its former names, and its config."""

from typing import Any

import pytest
from pydantic import ValidationError
from tests.support.walk import built, written

from treepos.kinds.repository.spec_0_1 import RepositorySpec0_1


def spec(**fields: Any) -> RepositorySpec0_1:
    return RepositorySpec0_1.model_validate({"github": {"name": "platform-api"}} | fields)


def test_a_repo_is_its_name_and_by_default_has_no_former_names_nor_config() -> None:
    repo = spec()
    assert (repo.github.name, repo.previously, repo.config) == ("platform-api", (), None)


@pytest.mark.parametrize(
    ("previously", "says"),
    [(["Platform-API"], "its name now"), (["old", "OLD"], "written twice")],
    ids=["its own name, by case", "one name twice, by case"],
)
def test_former_names_are_compared_as_github_compares_names(
    previously: list[str], says: str
) -> None:
    with pytest.raises(ValidationError, match=says):
        spec(previously=previously)


def test_where_a_repo_starts_isnt_built_yet_so_is_refused_never_ignored() -> None:
    _, findings = built(written("repository", "api", github={"name": "api"}, origin={}))
    assert findings == ["spec.origin: isn't a field of repository 0.1"]

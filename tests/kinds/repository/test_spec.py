"""`repository`: a repo's GitHub name, its former names, and its config."""

from typing import Any

import pytest
from pydantic import ValidationError
from tests.support.walk import built_codes, written

from treepos.core.codes import Code
from treepos.kinds.repository.spec import RepositorySpec


def spec(**fields: Any) -> RepositorySpec:
    return RepositorySpec.model_validate({"github": {"name": "platform-api"}} | fields)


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
    origin = written("repository", "api", github={"name": "api"}, origin={})
    assert built_codes(origin) == [("spec.origin", Code.UNKNOWN_FIELD)]

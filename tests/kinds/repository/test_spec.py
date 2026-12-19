"""`repository`: a repo's GitHub name, its former names, and its config."""

from typing import Any

from tests.support.stub_kinds import kinds
from tests.support.walk import built_codes, written

from treepos.core.codes import Code
from treepos.kinds.repository import REPOSITORY
from treepos.kinds.repository.spec import RepositorySpec

KINDS = kinds(REPOSITORY)


def spec(**fields: Any) -> RepositorySpec:
    return RepositorySpec.model_validate({"github": {"name": "platform-api"}} | fields)


def test_a_repo_is_its_name_and_by_default_has_no_former_names_nor_config() -> None:
    repo = spec()
    assert (repo.github.name, repo.previously, repo.config) == ("platform-api", (), None)


def test_former_names_are_read_as_written_whatever_they_repeat() -> None:
    assert spec(previously=["old", "OLD", "platform-api"]).previously == (
        "old",
        "OLD",
        "platform-api",
    )


def test_where_a_repo_starts_isnt_built_yet_so_is_refused_never_ignored() -> None:
    origin = written("repository", "api", github={"name": "api"}, origin={})
    assert built_codes(origin, KINDS) == [("spec.origin", Code.UNKNOWN_FIELD)]

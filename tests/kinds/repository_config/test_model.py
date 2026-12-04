"""`repository_config`'s model: a repo's visibility, topics and provider settings, and the teams
and repos it declares."""

import pytest
from pydantic import ValidationError
from tests.support.walk import built, written

from treepos.kinds.repository_config.model import RepositoryConfig, declares


def test_by_default_a_repo_is_private_with_no_topics_and_declares_nothing() -> None:
    config = RepositoryConfig.model_validate({})
    assert (config.github.visibility, config.github.topics, declares(config)) == (
        "private",
        (),
        False,
    )


def test_a_config_declaring_teams_or_repos_declares() -> None:
    team: dict[str, object] = {"kind": "team", "version": "0.1.0", "handle": "t", "spec": {}}
    assert declares(RepositoryConfig.model_validate({"teams": [team]}))


@pytest.mark.parametrize(
    "fields", [{"github": {"visibility": "secret"}}, {"github": {"topics": ["A"]}}]
)
def test_a_value_github_doesnt_take_is_refused(fields: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        RepositoryConfig.model_validate(fields)


@pytest.mark.parametrize("field", ["access", "branches", "environments", "deploy_keys"])
def test_a_setting_not_built_yet_is_refused_never_ignored(field: str) -> None:
    _, findings = built(written("repository_config", "api", github={field: []}))
    assert findings == [f"spec.github.{field}: isn't a field of repository_config 0.1"]


def test_a_repo_has_at_most_twenty_topics() -> None:
    topics = [f"t{n}" for n in range(21)]
    with pytest.raises(ValidationError, match="at most 20"):
        RepositoryConfig.model_validate({"github": {"topics": topics}})

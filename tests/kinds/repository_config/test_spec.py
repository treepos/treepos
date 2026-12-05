"""`repository_config`: a repo's visibility, topics and provider settings, and the teams and repos
it declares."""

import pytest
from pydantic import ValidationError
from tests.support.walk import built, written

from treepos.kinds.repository_config.spec import RepositoryConfigSpec, declares


def test_by_default_a_repo_is_private_with_no_topics_and_declares_nothing() -> None:
    config = RepositoryConfigSpec.model_validate({})
    assert (config.github.visibility, config.github.topics, declares(config)) == (
        "private",
        (),
        False,
    )


def test_a_config_declaring_teams_or_repos_declares() -> None:
    team: dict[str, object] = {"kind": "team", "handle": "t", "spec": {}}
    assert declares(RepositoryConfigSpec.model_validate({"teams": [team]}))


@pytest.mark.parametrize(
    "fields", [{"github": {"visibility": "secret"}}, {"github": {"topics": ["A"]}}]
)
def test_a_value_github_doesnt_take_is_refused(fields: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        RepositoryConfigSpec.model_validate(fields)


@pytest.mark.parametrize("field", ["access", "branches", "environments", "deploy_keys"])
def test_a_setting_not_built_yet_is_refused_never_ignored(field: str) -> None:
    _, findings = built(written("repository_config", "api", github={field: []}))
    assert findings == [f"spec.github.{field}: isn't a field of repository_config"]


def test_a_repo_has_at_most_twenty_topics() -> None:
    topics = [f"t{n}" for n in range(21)]
    with pytest.raises(ValidationError, match="at most 20"):
        RepositoryConfigSpec.model_validate({"github": {"topics": topics}})


def test_a_config_sets_provider_settings_under_githubs_names_leaving_the_rest_alone() -> None:
    read, findings = built(
        written("repository_config", "api", github={"has_wiki": False, "allow_squash_merge": True})
    )
    assert findings == []
    assert read is not None
    github = read.placed.spec.github
    assert (github.has_wiki, github.allow_squash_merge) == (False, True)
    assert github.has_issues is None  # left out, so left as GitHub has it


def test_a_commit_message_without_its_title_is_refused() -> None:
    _, findings = built(
        written("repository_config", "api", github={"merge_commit_message": "PR_BODY"})
    )
    assert len(findings) == 1
    assert "merge_commit_message needs merge_commit_title" in findings[0]

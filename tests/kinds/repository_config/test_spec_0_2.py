"""`repository_config` 0.2: a repo's provider settings under GitHub's names, beside its visibility
and topics."""

from typing import Any

from tests.support.walk import built

from treepos.kinds.repository_config.spec import RepositoryConfigSpec


def config(version: str, **github: Any) -> dict[str, Any]:
    return {
        "kind": "repository_config",
        "version": version,
        "handle": "api",
        "spec": {"github": github},
    }


def model(version: str, **github: Any) -> RepositoryConfigSpec:
    read, findings = built(config(version, **github))
    assert findings == []
    assert read is not None
    return read.placed.spec


def test_a_0_2_config_sets_provider_settings_under_githubs_names() -> None:
    github = model("0.2.0", has_wiki=False, allow_squash_merge=True, description="The API").github
    assert (github.has_wiki, github.allow_squash_merge, github.description) == (
        False,
        True,
        "The API",
    )
    assert github.has_issues is None  # left out, so left as GitHub has it


def test_a_commit_message_without_its_title_is_refused() -> None:
    _, findings = built(config("0.2.0", merge_commit_message="PR_BODY"))
    assert len(findings) == 1
    assert "merge_commit_message needs merge_commit_title" in findings[0]

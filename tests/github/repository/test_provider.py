"""A repo's provider settings: GitHub's own, under its names, each left as GitHub has it unless
set."""

import pytest
from pydantic import ValidationError

from treepos.github.repository.provider import LISTED, PROVIDER, ProviderSettings


def test_a_setting_left_out_is_none_which_leaves_it_as_github_has_it() -> None:
    assert all(getattr(ProviderSettings(), name) is None for name in PROVIDER)
    assert ProviderSettings(has_wiki=False).has_wiki is False


@pytest.mark.parametrize("kind", ["squash_merge_commit", "merge_commit"])
def test_a_commit_message_needs_its_title_as_github_does(kind: str) -> None:
    message = "PR_BODY"
    with pytest.raises(ValidationError, match=f"{kind}_message needs {kind}_title"):
        ProviderSettings.model_validate({f"{kind}_message": message})
    title = "PR_TITLE"
    assert ProviderSettings.model_validate({f"{kind}_message": message, f"{kind}_title": title})


def test_a_setting_github_doesnt_have_is_refused() -> None:
    with pytest.raises(ValidationError, match="has_downloads"):
        ProviderSettings.model_validate({"has_downloads": True})


def test_the_orgs_listing_reads_some_and_the_rest_need_the_repo_read_alone() -> None:
    assert set(LISTED) < set(PROVIDER)
    assert set(PROVIDER) - set(LISTED) == {
        "allow_squash_merge",
        "allow_merge_commit",
        "allow_rebase_merge",
        "allow_auto_merge",
        "allow_update_branch",
        "delete_branch_on_merge",
        "squash_merge_commit_title",
        "squash_merge_commit_message",
        "merge_commit_title",
        "merge_commit_message",
        "pull_request_creation_policy",
    }

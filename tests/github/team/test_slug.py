"""A team's slug, derived from its name as GitHub's docs say: lowercase, hyphen-separated."""

import pytest

from treepos.github.team.slug import slug


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("devs", "devs"),
        ("Platform Security", "platform-security"),
        ("My TEam Näme", "my-team-name"),  # GitHub's own example
    ],
    ids=["already a slug", "spaces and capitals", "github's example"],
)
def test_a_slug_is_the_name_lowercased_with_spaces_and_special_characters_replaced(
    name: str, expected: str
) -> None:
    assert slug(name) == expected


# GitHub documents only the rule and its example above. These follow our reading of it, and are
# unverified until the sandbox org's contract tests confirm them against GitHub.
@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("  ops  ", "ops"),
        ("a & b", "a-b"),
        ("a\N{EN DASH}b", "a-b"),
        ("release_managers", "release_managers"),
        ("v1.2", "v1-2"),
        ("Søren", "s-ren"),
        ("チーム", ""),
    ],
    ids=[
        "edges",
        "an ampersand",
        "an en dash",
        "an underscore",
        "a dot",
        "a letter with no accent to drop",
        "no latin letters",
    ],
)
def test_undocumented_cases_follow_our_reading_of_the_rule_unverified(
    name: str, expected: str
) -> None:
    assert slug(name) == expected


def test_names_that_differ_only_in_case_or_spacing_share_a_slug() -> None:
    assert slug("Platform Security") == slug("platform  security")

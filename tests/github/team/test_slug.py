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


# GitHub documents only the rule and its example above. These follow what the sandbox org's tests
# show GitHub doing, or treepos's reading of it, and are marked so until GitHub documents them.
@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("  ops  ", "ops"),
        ("a & b", "a-b"),
        ("a\N{EN DASH}b", "a-b"),
        ("release_managers", "release_managers"),
        ("v1.2", "v1-2"),
        ("Søren", "soren"),
        ("Æsir Straße", "aesir-strasse"),
        ("Łódź Œuvre Þór Đorđe", "lodz-oeuvre-thor-dorde"),
        (
            "aĸb aŉb aŋb aŧb aħb aŀb aĳb a\N{LATIN SMALL LETTER DOTLESS I}b",
            "akb-a-nb-angb-atb-ahb-alb-aijb-aib",
        ),
        ("a ﬁ", "a"),
        ("Việt", "vi-t"),
        ("ẞig", "ssig"),
        ("a€b", "a-b"),
        ("Né", "ne"),
        ("a\N{MULTIPLICATION SIGN}b", "axb"),
        ("!!!", "team"),
        ("チーム", "team"),
    ],
    ids=[
        "edges",
        "an ampersand",
        "an en dash",
        "an underscore",
        "a dot",
        "a letter with no accent to drop",
        "more such letters",
        "and more",
        "the rest",
        "a compatibility letter, a separator as in Rails",
        "an accent outside the table",
        "a capital sharp s",
        "a character outside ascii with no entry",
        "an accent written apart, composed first",
        "a multiplication sign",
        "only punctuation",
        "no latin letters",
    ],
)
def test_undocumented_cases_follow_our_reading_of_the_rule_unverified(
    name: str, expected: str
) -> None:
    assert slug(name) == expected


def test_names_that_differ_only_in_case_or_spacing_share_a_slug() -> None:
    assert slug("Platform Security") == slug("platform  security")

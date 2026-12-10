"""What a repo's marks name its owner by: the org, a repo by its ID, or one the plan is making."""

import pytest

from treepos.github.repository.owner import (
    ORG,
    PendingOwner,
    RepoOwner,
    made,
    name_of,
    parse,
    value_of,
)


@pytest.mark.parametrize(
    ("written", "owner"), [("org", ORG), ("812", RepoOwner(812))], ids=["the org", "a repo"]
)
def test_an_owner_is_read_from_and_written_as_githubs_value(written: str, owner: object) -> None:
    assert parse(written) == owner
    assert value_of(parse(written)) == written


@pytest.mark.parametrize("written", ["", "Org", "repo-9", "-1", "9a", "007", "0"])
def test_a_value_neither_org_nor_an_id_is_unreadable(written: str) -> None:
    with pytest.raises(ValueError, match="neither a repo's ID nor 'org'"):
        parse(written)


def test_an_owner_the_plan_makes_has_no_value_until_it_is_made() -> None:
    with pytest.raises(ValueError, match="repo api, has no ID until it"):
        value_of(PendingOwner("api"))
    assert made(PendingOwner("api"), 9) == RepoOwner(9, "api")


def test_a_repo_owner_is_told_apart_by_its_id_alone_its_name_being_for_readers() -> None:
    assert RepoOwner(9, "api") == RepoOwner(9) == RepoOwner(9, "platform-api")
    assert len({RepoOwner(9, "api"), RepoOwner(9)}) == 1
    assert RepoOwner(9, "api") != PendingOwner("api")


def test_an_owner_is_named_where_it_is_a_repo() -> None:
    assert (name_of(ORG), name_of(RepoOwner(9, "api")), name_of(PendingOwner("web"))) == (
        None,
        "api",
        "web",
    )

"""`member_source/list`: the team's members, by handle, and handles excluded."""

import pytest
from pydantic import ValidationError
from tests.support.org import organization
from tests.support.people import people
from tests.support.trees import member_list, team
from tests.support.walk import built_ok

from treepos.framework.sets import READ_ONCE
from treepos.framework.tree import TreeContext
from treepos.kinds.member_source.list.spec import ListSpec
from treepos.kinds.organization.people import tree_org


def test_members_and_exclusions_default_empty() -> None:
    assert ListSpec.model_validate({}) == ListSpec(members=(), exclude=())
    assert ListSpec.model_validate({"exclude": ["bob"]}).exclude == ("bob",)


def test_members_are_read_by_handle() -> None:
    assert ListSpec.model_validate({"members": ["alice", "bob"]}).members == ("alice", "bob")


def test_a_member_written_again_is_read_once_as_config() -> None:
    written = {"members": ["alice", "bob", "alice"]}
    assert ListSpec.model_validate(written, context=READ_ONCE).members == ("alice", "bob")


@pytest.mark.parametrize(
    ("spec", "problem"),
    [
        ({"exclude": ["Alice"]}, "isn't a handle"),
        ({"members": ["alice@example.com"]}, "isn't a handle"),
    ],
)
def test_members_are_a_set_of_handles(spec: dict[str, list[str]], problem: str) -> None:
    with pytest.raises(ValidationError, match=problem):
        ListSpec.model_validate(spec)


def test_its_accounts_are_those_its_org_keeps_of_what_it_names_and_excludes() -> None:
    tree = built_ok(
        organization(
            github={"members": ["will", "alice", "bob"]},
            teams=[team("devs", members=member_list(["bob", "will", "alice", "ally"], ["alice"]))],
            suspended=[3],
            people=people(),
        )
    )
    context = TreeContext(tree=tree)
    found = tree_org(context)
    assert found is not None
    [source] = context.of_kind("member_source/list")
    assert source.placed.spec.accounts(*found) == (1,)

"""Who a member list's members are: those its org keeps of what it names and excludes. Which
those are is tested with `list_members`."""

from tests.support.org import organization
from tests.support.people import people
from tests.support.trees import member_list, team
from tests.support.walk import built_ok

from treepos.framework.tree import TreeContext
from treepos.kinds.member_source.list.members import members_of
from treepos.kinds.organization.people import org_registry


def members(
    handles: list[str], exclude: list[str] | None = None, *, out: tuple[int, ...] = ()
) -> tuple[int, ...]:
    org = built_ok(
        organization(
            github={"members": ["will", "alice", "bob"]},
            teams=[team("devs", members=member_list(handles, exclude))],
            suspended=list(out),
            people=people(),
        )
    )
    names = org_registry(org)
    assert names is not None
    [source] = TreeContext(tree=org).of_kind("member_source/list")
    return members_of(source, org, names)


def test_a_lists_members_are_those_its_org_keeps_of_what_it_names_and_excludes() -> None:
    assert members(["bob", "will", "alice", "ally"], ["alice"], out=(3,)) == (1,)

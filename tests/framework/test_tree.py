"""What a desired part may read: the objects of a kind anywhere in the tree."""

from tests.support.walk import built, written


def test_of_kind_finds_every_object_of_a_kind_in_tree_order_the_root_included() -> None:
    from treepos.framework.tree import TreeContext

    teams = [written("team", h, github={"name": h}) for h in ("a", "b")]
    org = written(
        "organization",
        "acme",
        github={"login": "acme", "owners": ["will"]},
        break_glass=["will"],
        teams=teams,
    )
    tree, findings = built(org)
    assert (findings, tree is not None) == ([], True)
    assert tree is not None
    ctx = TreeContext(tree=tree)
    assert [t.placed.handle for t in ctx.of_kind("team")] == ["a", "b"]
    assert [o.placed.handle for o in ctx.of_kind("organization")] == ["acme"]


def test_of_kind_finds_a_pass_through_before_the_object_it_stands_around() -> None:
    from treepos.framework.tree import TreeContext

    wrapped = written(
        "policy",
        "outer",
        child=written("policy", "inner", child=written("team", "a", github={"name": "a"})),
    )
    org = written(
        "organization",
        "acme",
        github={"login": "acme", "owners": ["will"]},
        break_glass=["will"],
        teams=[wrapped],
    )
    tree, _ = built(org)
    assert tree is not None
    ctx = TreeContext(tree=tree)
    assert [p.placed.handle for p in ctx.of_kind("policy")] == ["outer", "inner"]
    assert [t.placed.handle for t in ctx.of_kind("team")] == ["a"]

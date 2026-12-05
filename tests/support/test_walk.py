"""Building one object as the walk does, and writing a document of a kind."""

from tests.support.walk import built, written


def test_a_document_that_builds_gives_its_tree_and_no_findings() -> None:
    tree, findings = built(written("team", "devs", github={"name": "devs"}))
    assert (tree is not None, findings) == (True, [])


def test_a_document_that_doesnt_build_gives_each_finding_as_where_and_what() -> None:
    _, findings = built(written("team", "devs", github={"name": "devs"}, colour="red"))
    assert any("isn't a field of team" in found for found in findings)


def test_a_document_is_its_kind_and_spec_and_its_handle_if_it_has_one() -> None:
    assert written("team", "devs", github={}) == {
        "kind": "team",
        "handle": "devs",
        "spec": {"github": {}},
    }
    assert written("revision/branch", name="main") == {
        "kind": "revision/branch",
        "spec": {"name": "main"},
    }

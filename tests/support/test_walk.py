"""Writing a document of a kind, building one object as the walk does, and compiling a tree, as a
test does."""

import json
from collections.abc import Mapping

import pytest

from tests.support.org import organization
from tests.support.people import people
from tests.support.walk import built, built_codes, built_ok, compiled, read_files, written
from treepos.core.codes import Code
from treepos.core.files import Branch, FileAt, Revision
from treepos.kinds.organization.top import TOP as TOP_HOLDS

ORG = organization(github={"members": ["will"]}, people=people())
TOP = FileAt("tree", Branch("main"), "org.yaml")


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


def test_a_document_that_builds_gives_its_tree_and_no_findings() -> None:
    tree, findings = built(written("team", "devs", github={"name": "devs"}))
    assert (tree is not None, findings) == (True, [])


def test_a_document_that_doesnt_build_gives_each_finding_as_where_and_what() -> None:
    _, findings = built(written("team", "devs", github={"name": "devs"}, colour="red"))
    assert any("isn't a field of team" in found for found in findings)


def test_a_document_that_doesnt_build_gives_each_finding_as_where_and_its_code() -> None:
    unknown = written("team", "devs", github={"name": "devs"}, colour="red")
    assert built_codes(unknown) == [("spec.colour", Code.UNKNOWN_FIELD)]


def test_an_object_that_builds_is_returned() -> None:
    assert built_ok(ORG).placed.handle == "acme"


def test_an_object_that_doesnt_build_fails_the_test() -> None:
    with pytest.raises(AssertionError):
        built_ok(written("organization", "acme"))


def test_a_tree_is_compiled_from_the_files_it_is_given() -> None:
    files: Mapping[str, Mapping[Revision, Mapping[str, str]]] = {
        "tree": {Branch("main"): {TOP.path: json.dumps(ORG)}}
    }
    outcome = compiled(files, TOP)
    assert (outcome.findings, outcome.value is not None) == ((), True)


def test_a_top_file_holding_a_ref_is_read_through_it_given_what_the_top_file_holds() -> None:
    files: Mapping[str, Mapping[Revision, Mapping[str, str]]] = {
        "tree": {
            Branch("main"): {
                TOP.path: json.dumps(written("ref/file", "acme", file="acme.yaml")),
                "acme.yaml": json.dumps(ORG),
            }
        }
    }
    tree = compiled(files, TOP, holds=TOP_HOLDS).value
    assert tree is not None
    assert (tree.placed.definition.name, tree.placed.handle) == ("organization", "acme")


def test_a_file_that_cant_be_read_is_a_finding_of_the_compile() -> None:
    outcome = compiled({"tree": {Branch("main"): {}}}, TOP)
    assert (outcome.value, [f.code for f in outcome.findings]) == (None, [Code.REF_UNREADABLE])


def test_a_file_is_read_with_its_refs_from_the_files_given() -> None:
    org = FileAt("tree", Branch("main"), "org.yaml")
    outcome = read_files({org: json.dumps(ORG)}, org)
    assert (outcome.findings, outcome.value is not None) == ((), True)

"""Building and compiling as a test does."""

import json
from collections.abc import Mapping

import pytest

from tests.support.org import organization
from tests.support.people import people
from tests.support.walk import built_ok, compiled, written
from treepos.core.codes import Code
from treepos.core.files import Branch, FileAt, Revision

ORG = organization(github={"members": ["will"]}, people=people())
TOP = FileAt("tree", Branch("main"), "org.yaml")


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


def test_a_file_that_cant_be_read_is_a_finding_of_the_compile() -> None:
    outcome = compiled({"tree": {Branch("main"): {}}}, TOP)
    assert (outcome.value, [f.code for f in outcome.findings]) == (None, [Code.REF_UNREADABLE])

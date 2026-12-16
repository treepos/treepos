"""How a run reads live objects, and which of them its tree manages: as each object type says."""

from collections.abc import Mapping
from dataclasses import replace
from typing import Any

import pytest
from tests.support.repo import MARKS, RUN, VALUES, repo

from treepos.github.mark_properties.definitions import DEFINITIONS
from treepos.github.mark_properties.model import ADDRESS, MarkProperties
from treepos.github.repository.model import Repo
from treepos.github.type_names import MARK_PROPERTIES, REPOSITORY
from treepos.pipeline.managed import as_read, managed_by
from treepos.ports.github import Reader, ReadError

SOME_ONLY = {"treepos_owner": "1"}  # a repo's marks, but not all of them


class Listing:
    """A reader of one org's repos, as an adapter reads them, with no marks."""

    def __init__(self, *repos: Repo) -> None:
        self._repos = repos

    def read(self, org: str) -> Mapping[str, Repo]:
        return {each.name: each for each in self._repos}


class Defining:
    """A reader of one org's mark properties, as an adapter reads them."""

    def __init__(self, defined: MarkProperties) -> None:
        self._defined = defined

    def read(self, org: str) -> Mapping[str, MarkProperties]:
        return {ADDRESS: self._defined}


def reading(*repos: Repo) -> Mapping[str, Reader[Any]]:
    return as_read({REPOSITORY: Listing(*repos)})


def test_a_live_object_is_managed_where_its_type_says_the_runs_tree_manages_it() -> None:
    managed = managed_by(RUN)
    assert managed(REPOSITORY, repo("api", properties=VALUES))
    assert not managed(REPOSITORY, repo("web"))


def test_a_live_object_that_cant_be_read_is_managed_by_no_tree() -> None:
    assert not managed_by(RUN)(REPOSITORY, repo("api", properties=SOME_ONLY))


def test_each_live_object_is_read_as_its_type_says() -> None:
    read = reading(repo("api", properties=VALUES), repo("web"))[REPOSITORY].read("acme")
    assert (read["api"].marks, read["web"].marks) == (MARKS, None)


def test_mark_properties_an_org_defines_by_hand_are_a_read_error_naming_the_org() -> None:
    odd = (replace(DEFINITIONS[0], required=True), *DEFINITIONS[1:])
    reader = as_read({MARK_PROPERTIES: Defining(MarkProperties(odd))})[MARK_PROPERTIES]
    with pytest.raises(ReadError, match=rf"^acme's mark properties {DEFINITIONS[0].name} are "):
        reader.read("acme")


def test_a_live_object_that_cant_be_read_is_a_read_error_naming_the_org_and_why() -> None:
    reader = reading(repo("api", properties=SOME_ONLY))[REPOSITORY]
    with pytest.raises(ReadError, match=r"^acme's repo api's marks can't be read: "):
        reader.read("acme")

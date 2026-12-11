"""The GitHub adapter's table: a reader and a writer for each object type the catalogue holds, and
no other, since a type with no reader would be no part of a snapshot, and nothing planned for it.
Its repos reader reads in full only the repos it's told the tree manages."""

import httpx
import respx
from tests.support.github_answers import API, repository
from tests.support.githubkit_client import ORG_REPOS, quick_transport
from tests.support.repo import MARKS

from treepos.adapters.github_api.repos import AloneReads
from treepos.adapters.github_api.tables import readers, writers
from treepos.catalogue import OBJECT_TYPES
from treepos.github.repository.model import Repo
from treepos.github.repository.type_name import TYPE_NAME as REPOSITORY


def managed(type_name: str, live: object) -> bool:
    """Whether a live object is the repo `api`, the one the tree manages here."""
    return type_name == REPOSITORY and isinstance(live, Repo) and live.name == "api"


def test_it_reads_and_writes_each_object_type_the_catalogue_holds_and_no_other() -> None:
    transport, alone = quick_transport(), AloneReads()
    read = readers(transport, managed=managed, alone=alone)
    assert set(read) == set(OBJECT_TYPES) == set(writers(transport, alone=alone))


@respx.mock
def test_only_a_repo_the_tree_manages_is_read_alone_for_its_every_setting() -> None:
    respx.get(ORG_REPOS).mock(
        return_value=httpx.Response(
            200, json=[repository(9, "api", topics=[]), repository(10, "web", topics=[])]
        )
    )
    marked = [{"property_name": name, "value": value} for name, value in MARKS.values().items()]
    respx.get(f"{API}/orgs/acme/properties/values").mock(
        return_value=httpx.Response(
            200,
            json=[
                {
                    "repository_id": 9,
                    "repository_name": "api",
                    "repository_full_name": "acme/api",
                    "properties": marked,
                }
            ],
        )
    )
    alone = repository(9, "api", topics=[], custom_properties={}, delete_branch_on_merge=True)
    api = respx.get(f"{API}/repos/acme/api").mock(return_value=httpx.Response(200, json=alone))
    read = readers(quick_transport(), managed=managed, alone=AloneReads())[REPOSITORY].read("acme")
    assert api.called  # and web, which nothing answers, isn't read alone, or the read would fail
    assert read["api"].provider.delete_branch_on_merge is True

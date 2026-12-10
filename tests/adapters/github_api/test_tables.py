"""The GitHub adapter's table: a reader and a writer for each object type the catalogue holds, and
no other, since a type with no reader would be no part of a snapshot, and nothing planned for it."""

from tests.support.githubkit_client import quick_transport

from treepos.adapters.github_api.repos import AloneReads
from treepos.adapters.github_api.tables import readers, writers
from treepos.catalogue import OBJECT_TYPES


def test_it_reads_and_writes_each_object_type_the_catalogue_holds_and_no_other() -> None:
    transport, alone = quick_transport(), AloneReads()
    read = readers(transport, full=lambda _: True, alone=alone)
    assert set(read) == set(OBJECT_TYPES) == set(writers(transport, alone=alone))

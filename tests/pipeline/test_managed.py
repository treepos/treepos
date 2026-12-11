"""Which live objects a run's tree manages: those its object type says."""

from tests.support.repo import MARKS, RUN, repo

from treepos.github.repository.type_name import TYPE_NAME as REPOSITORY
from treepos.pipeline.managed import managed_by


def test_a_live_object_is_managed_where_its_type_says_the_runs_tree_manages_it() -> None:
    managed = managed_by(RUN)
    assert managed(REPOSITORY, repo("api", marks=MARKS))
    assert not managed(REPOSITORY, repo("web"))

"""The in-memory GitHub's org plan, against the plan contract."""

from tests.contracts.plan import ORG, PlanContract

from treepos.adapters.memory_github.plan import PlanReader
from treepos.adapters.memory_github.store import MemoryGitHub


class TestMemoryPlan(PlanContract):
    def reader(self) -> PlanReader:
        return PlanReader(MemoryGitHub(orgs=[ORG]))

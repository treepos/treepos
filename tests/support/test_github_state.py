"""GitHub as a test starts from it: each org settled, as treepos keeps one, its mark properties
defined."""

from tests.support.github_state import OWNER, live_state, settled, settled_github
from tests.support.org import organization
from tests.support.repo import RUN
from tests.support.walk import built
from treepos.adapters.memory_github.live_state import load
from treepos.adapters.renderer_none.parse import parse
from treepos.catalogue import OBJECT_TYPES
from treepos.framework.tree import DesiredContext, Wanted
from treepos.github.mark_properties.definitions import DEFINITIONS
from treepos.github.type_names import ORGANIZATION
from treepos.kinds.organization.desired import desired
from treepos.phases.observe.runner import observe
from treepos.phases.reconcile.runner import reconcile
from treepos.pipeline.memory_github import readers


def test_a_settled_org_plans_nothing_for_an_org_that_writes_no_settings() -> None:
    tree, _ = built(organization())
    assert tree is not None
    wanted = [
        w
        for w in desired(tree, DesiredContext(tree=tree, run=RUN))
        if isinstance(w, Wanted) and w.type.name == ORGANIZATION
    ]
    github = settled_github("acme")
    snapshot = observe("acme", readers(github, RUN), run=RUN)
    plan = reconcile(wanted, snapshot.value, OBJECT_TYPES, run=RUN).value
    assert [p for p in plan.operations if p.type == ORGANIZATION] == []


def test_a_live_state_holds_each_org_settled_with_what_the_test_gives_it() -> None:
    github = load(live_state(acme={"members": [OWNER]}, other={}), file="github.yaml", parse=parse)
    held = {org: {k: github.settings(org)[k] for k in settled()} for org in ("acme", "other")}
    assert held == {"acme": settled(), "other": settled()}
    assert list(github.members("acme")) == [1]


def test_each_org_has_the_mark_properties_defined_unless_the_test_leaves_them_out() -> None:
    github = load(
        live_state(acme={}, other={"custom_properties": {}}), file="github.yaml", parse=parse
    )
    defined = {d.name: d for d in DEFINITIONS}
    assert github.properties("acme") == defined
    assert github.properties("other") == {}
    assert settled_github("acme").properties("acme") == defined

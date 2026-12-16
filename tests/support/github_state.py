"""GitHub as a test starts from it: each org settled, its settings as treepos keeps them unless a
tree writes otherwise, and the custom properties treepos marks repos with defined, so a test that
isn't about an org's settings or its properties plans none of them, and says only what it is
about. What's settled is read from the `organization` kind itself, so a setting treepos comes to
keep is settled here too, with no test changed."""

import json
from collections.abc import Mapping
from dataclasses import asdict
from functools import cache
from typing import Any

from tests.support.org import organization
from tests.support.people import WILL
from tests.support.repo import RUN
from tests.support.walk import built
from treepos.adapters.memory_github.store import MemoryGitHub
from treepos.framework.tree import DesiredContext, Wanted
from treepos.github.mark_properties.definitions import DEFINITIONS
from treepos.github.organization.model import Org
from treepos.github.organization.object_type import ORG_TYPE
from treepos.github.organization.settings import SETTINGS
from treepos.github.organization.value import value
from treepos.kinds.organization.desired import desired

OWNER: dict[str, Any] = {"id": WILL, "role": "owner"}  # `will`, as a live org's owner


@cache
def settled() -> dict[str, object]:
    """The settings a tree that writes none of them wants of its org."""
    tree, _ = built(organization())
    assert tree is not None, "the org a test writes builds"
    [wanted] = [
        w.model
        for w in desired(tree, DesiredContext(tree=tree, run=RUN))
        if isinstance(w, Wanted) and w.type is ORG_TYPE
    ]
    assert isinstance(wanted, Org)
    return {name: v for name in SETTINGS if (v := value(wanted, name)) is not None}


def _definitions() -> dict[str, dict[str, Any]]:
    """treepos's mark properties as a live-state file defines them, by name."""
    return {d.name: {k: v for k, v in asdict(d).items() if k != "name"} for d in DEFINITIONS}


def live_state(**orgs: Mapping[str, Any]) -> str:
    """A live-state file's text: each org named, settled, holding what the test gives it, such as
    its `members` or `teams`, which may also unsettle a setting or leave the properties undefined
    (`custom_properties={}`)."""
    settled_org = settled() | {"custom_properties": _definitions()}
    state = {"orgs": {name: settled_org | dict(held) for name, held in orgs.items()}}
    return json.dumps(state, indent=2) + "\n"  # JSON, which a live-state file reads as YAML


def settled_github(*orgs: str) -> MemoryGitHub:
    """The in-memory GitHub with these orgs, each settled and with its properties defined."""
    github = MemoryGitHub(orgs=orgs)
    for each in orgs:
        github.settings(each).update(settled())
        github.properties(each).update({d.name: d for d in DEFINITIONS})
    return github

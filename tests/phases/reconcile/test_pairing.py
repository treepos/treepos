"""Pairing: a wanted object is the live one under its name, or else under a former one."""

from typing import Any

import pytest
from tests.support.toy_type import toy_type

from treepos.core.paths import NodePath
from treepos.framework.object_type import ObjectType
from treepos.framework.tree import Own, Wanted
from treepos.phases.reconcile.pairing import paired

NAMES: ObjectType[str, Any] = toy_type("name", str, lambda desired, live: ())
OLD = Own("oldest", sure=True)


@pytest.mark.parametrize(
    ("own", "live", "at"),
    [
        (None, ["old", "web"], "web"),
        (None, ["oldest", "old"], "old"),
        (OLD, ["oldest", "old"], "oldest"),
        (OLD, ["oldest", "web"], "web"),
        (Own("elsewhere", sure=True), ["elsewhere"], None),
        (None, [], None),
    ],
    ids=[
        "its name first",
        "then the first former one",
        "its own among the former ones",
        "its name, even where its own has another",
        "never one it doesn't list",
        "none live",
    ],
)
def test_a_wanted_object_is_one_live_one_at_most(
    own: Own | None, live: list[str], at: str | None
) -> None:
    web = Wanted(NAMES, "web", NodePath(("acme",)), ("old", "oldest"), own=own)
    assert paired(web, {name: name for name in live}) == at

"""A ruleset's operation read back from the plan format: anything but what `describe` writes is a
`PlanError`."""

from dataclasses import replace

import pytest

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.ruleset.read_back import read_back

TARGET = {"kind": "ruleset", "org": "acme", "repo": "api", "name": "treepos branch: main"}
CHANGES: dict[str, JSON] = {"include": ["refs/heads/main"], "rules": {"deletion": {}}}
UPDATE = Described("update", TARGET | {"ruleset_id": 7}, {}, CHANGES)
WRONG = {
    "another op": replace(UPDATE, op="rename"),
    "another kind": replace(UPDATE, target={**UPDATE.target, "kind": "repo"}),
    "another org": replace(UPDATE, target={**UPDATE.target, "org": "other"}),
    "more in the target": replace(UPDATE, target={**UPDATE.target, "id": 1}),
    "no ID": replace(UPDATE, target=TARGET),
    "no name": replace(UPDATE, target={**UPDATE.target, "name": ""}),
    "a create expecting one there": Described("create", TARGET, {}, CHANGES),
    "a create naming an ID": Described("create", UPDATE.target, {"absent": True}, CHANGES),
    "a change expecting more": replace(UPDATE, preconditions={"absent": True}),
    "an ID that's no number": replace(UPDATE, target={**TARGET, "ruleset_id": "7"}),
    "an ID that's a bool": replace(UPDATE, target={**TARGET, "ruleset_id": True}),
    "an ID below one": replace(UPDATE, target={**TARGET, "ruleset_id": 0}),
    "no rules": replace(UPDATE, changes={"include": ["refs/heads/main"]}),
    "refs that aren't text": replace(UPDATE, changes={**CHANGES, "include": [1]}),
    "a rule that isn't a mapping": replace(UPDATE, changes={**CHANGES, "rules": {"deletion": 1}}),
    "a delete changing something": Described("delete", UPDATE.target, {}, CHANGES),
}


@pytest.mark.parametrize("described", WRONG.values(), ids=WRONG)
def test_anything_describe_doesnt_write_is_a_plan_error(described: Described) -> None:
    with pytest.raises(PlanError):
        read_back(described, "acme")

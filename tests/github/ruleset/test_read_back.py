"""A ruleset's operation read back from the plan format: anything but what `describe` writes is a
`PlanError`."""

from dataclasses import replace

import pytest

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.ruleset.read_back import read_back

TARGET = {"kind": "ruleset", "org": "acme", "repo": "api", "name": "treepos branch: main"}
CHANGES: dict[str, JSON] = {
    "target": "branch",
    "include": ["refs/heads/main"],
    "exclude": [],
    "enforcement": "active",
    "bypass_actors": [],
    "rules": {"deletion": {}},
}
UPDATE = Described("update", TARGET | {"ruleset_id": 7}, CHANGES, CHANGES)
DELETE = Described("delete", UPDATE.target, CHANGES, {})
WRONG = {
    "another op": replace(UPDATE, op="rename"),
    "another kind": replace(UPDATE, target={**UPDATE.target, "kind": "repo"}),
    "another org": replace(UPDATE, target={**UPDATE.target, "org": "other"}),
    "more in the target": replace(UPDATE, target={**UPDATE.target, "id": 1}),
    "no ID": replace(UPDATE, target=TARGET),
    "no name": replace(UPDATE, target={**UPDATE.target, "name": ""}),
    "a create expecting one there": Described("create", TARGET, {}, CHANGES),
    "a create naming an ID": Described("create", UPDATE.target, {"absent": True}, CHANGES),
    "a change expecting it absent": replace(UPDATE, preconditions={"absent": True}),
    "a change expecting nothing": replace(UPDATE, preconditions={}),
    "a change expecting no rules": replace(
        UPDATE, preconditions={k: v for k, v in CHANGES.items() if k != "rules"}
    ),
    "a change expecting more than a ruleset sets": replace(
        UPDATE, preconditions={**CHANGES, "id": 7}
    ),
    "a delete expecting nothing": replace(DELETE, preconditions={}),
    "an ID that's no number": replace(UPDATE, target={**TARGET, "ruleset_id": "7"}),
    "an ID that's a bool": replace(UPDATE, target={**TARGET, "ruleset_id": True}),
    "an ID below one": replace(UPDATE, target={**TARGET, "ruleset_id": 0}),
    "no rules": replace(UPDATE, changes={k: v for k, v in CHANGES.items() if k != "rules"}),
    "more than a ruleset sets": replace(UPDATE, changes={**CHANGES, "id": 1}),
    "refs that aren't text": replace(UPDATE, changes={**CHANGES, "include": [1]}),
    "refs that aren't a list": replace(UPDATE, changes={**CHANGES, "include": "refs/heads/main"}),
    "refs that are a mapping": replace(UPDATE, changes={**CHANGES, "include": {}}),
    "refs left out that aren't text": replace(UPDATE, changes={**CHANGES, "exclude": [1]}),
    "a target that's no name": replace(UPDATE, changes={**CHANGES, "target": 1}),
    "an enforcement that's no name": replace(UPDATE, changes={**CHANGES, "enforcement": None}),
    "bypass actors that aren't a list": replace(UPDATE, changes={**CHANGES, "bypass_actors": {}}),
    "a bypass actor that isn't a mapping": replace(
        UPDATE, changes={**CHANGES, "bypass_actors": [1]}
    ),
    "a rule that isn't a mapping": replace(UPDATE, changes={**CHANGES, "rules": {"deletion": 1}}),
    "a delete changing something": replace(DELETE, changes=CHANGES),
}


@pytest.mark.parametrize("described", WRONG.values(), ids=WRONG)
def test_anything_describe_doesnt_write_is_a_plan_error(described: Described) -> None:
    with pytest.raises(PlanError):
        read_back(described, "acme")


@pytest.mark.parametrize("described", [UPDATE, DELETE], ids=["a change", "a deletion"])
def test_what_describe_writes_reads_back(described: Described) -> None:
    read_back(described, "acme")

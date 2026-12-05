"""The org's change read back from a plan file, exactly as `describe` writes it; anything else a
`PlanError`."""

import pytest

from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.organization.describe import describe
from treepos.github.organization.operations import UpdateOrg
from treepos.github.organization.read_back import read_back

TARGET = {"kind": "organization", "org": "acme"}


def test_a_change_reads_back_as_it_was_described() -> None:
    update = UpdateOrg({"default_repository_permission": "none", "blog": ""}, {"blog": "x"})
    assert read_back(describe(update, "acme"), "acme") == update


@pytest.mark.parametrize(
    ("described", "says"),
    [
        (Described("delete", TARGET, {}, {"blog": ""}), "delete isn't an operation on the org"),
        (Described("update", {**TARGET, "org": "other"}, {}, {"blog": ""}), "targets the org acme"),
        (Described("update", TARGET, {}, {}), "changes nothing"),
        (Described("update", TARGET, {}, {"visibility": "x"}), "visibility isn't a setting"),
        (Described("update", TARGET, {}, {"blog": 3}), "blog can't be 3"),
        (Described("update", TARGET, {}, {"blog": None}), "only with a value"),
        (
            Described("update", TARGET, {}, {"default_repository_permission": "maintain"}),
            "can't be 'maintain'",
        ),
        (Described("update", TARGET, {"email": "a"}, {"blog": ""}), "expects email"),
    ],
)
def test_whatever_describe_doesnt_write_is_a_plan_error(described: Described, says: str) -> None:
    with pytest.raises(PlanError, match=says):
        read_back(described, "acme")


def test_a_base_permission_a_tree_never_sets_is_refused_though_it_may_be_expected() -> None:
    raised = Described("update", TARGET, {}, {"default_repository_permission": "admin"})
    with pytest.raises(PlanError, match="only to none or read"):
        read_back(raised, "acme")
    lowered = UpdateOrg(
        {"default_repository_permission": "none"}, {"default_repository_permission": "admin"}
    )
    assert read_back(describe(lowered, "acme"), "acme") == lowered

"""An org operation read back from a plan file: there are none, so one named is a `PlanError`."""

import pytest

from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.github.organization.read_back import read_back


def test_an_operation_a_plan_file_names_on_the_org_is_a_plan_error() -> None:
    described = Described("update", {"kind": "organization", "org": "acme"}, {}, {"x": 1})
    with pytest.raises(PlanError, match="update isn't an operation on the org"):
        read_back(described, "acme")

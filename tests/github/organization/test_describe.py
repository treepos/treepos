"""The org's change as the plan format writes it: in the org, expecting what its plan read."""

import pytest

from treepos.framework.described import Described
from treepos.github.organization.describe import describe
from treepos.github.organization.operations import UpdateOrg


def test_a_change_is_written_in_the_org_expecting_what_was_read() -> None:
    update = UpdateOrg({"blog": "https://acme.test"}, {"blog": ""})
    assert describe(update, "acme") == Described(
        "update",
        {"kind": "organization", "org": "acme"},
        {"blog": ""},
        {"blog": "https://acme.test"},
    )


def test_a_value_the_plan_format_cant_write_is_a_bug_that_stops_the_run() -> None:
    with pytest.raises(TypeError, match="blog is 3"):
        describe(UpdateOrg({"blog": 3}, {}), "acme")

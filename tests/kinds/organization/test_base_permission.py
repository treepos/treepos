"""An org's base permission reaching the runner repo: a warning where it gives every member Write or
Admin on every repo, the runner repo among them."""

import pytest
from tests.support.org import organization
from tests.support.stub_kinds import kinds
from tests.support.walk import built_ok

from treepos.core.codes import Code, Severity
from treepos.kinds.organization import ORGANIZATION
from treepos.kinds.organization.base_permission import grants_runner_repo_write

KINDS = kinds(ORGANIZATION)


def warned(permission: str) -> list[tuple[Code, str, dict[str, str]]]:
    org = built_ok(organization(github={"base_permission": permission}), KINDS)
    return [(p.code, str(p.at), dict(p.params)) for p in grants_runner_repo_write(org.placed.spec)]


@pytest.mark.parametrize("permission", ["write", "admin"])
def test_a_base_permission_letting_every_member_write_is_warned_of_where_its_written(
    permission: str,
) -> None:
    assert warned(permission) == [
        (
            Code.BASE_PERMISSION_GRANTS_RUNNER_REPO_WRITE,
            "spec.github.base_permission",
            {"permission": permission},
        )
    ]


@pytest.mark.parametrize("permission", ["none", "read"])
def test_one_that_doesnt_is_no_warning(permission: str) -> None:
    assert warned(permission) == []


def test_its_a_warning_by_default_since_the_base_permission_is_the_orgs_choice() -> None:
    assert Code.BASE_PERMISSION_GRANTS_RUNNER_REPO_WRITE.info.severity is Severity.WARNING

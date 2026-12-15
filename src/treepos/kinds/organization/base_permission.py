"""An org's base permission reaching the runner repo: one of Write or Admin is warned of, at the
setting, since it's the org's to choose, so never refused."""

from collections.abc import Iterator

from treepos.core.codes import Code
from treepos.core.paths import FieldPath
from treepos.framework.problem import Problem
from treepos.github.organization.model import Permission
from treepos.kinds.organization.spec import OrganizationSpec

_WRITES: frozenset[Permission] = frozenset({"write", "admin"})
_AT = FieldPath(("spec", "github", "base_permission"))


def grants_runner_repo_write(spec: OrganizationSpec) -> Iterator[Problem]:
    permission = spec.github.base_permission
    if permission in _WRITES:
        yield Problem(
            Code.BASE_PERMISSION_GRANTS_RUNNER_REPO_WRITE, {"permission": permission}, _AT
        )

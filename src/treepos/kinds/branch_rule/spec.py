"""`branch_rule`: the branches it covers, its pattern, and what merging and pushing to them need.

A pull request rule, required status checks, signed commits and linear history are each on where
written, and force pushes and deletion are each refused unless allowed. Its other rules, required
reviewers, who may push or create, a merge queue, required deployments, code scanning and required
workflows, arrive with what they need, and until then each is refused as an unknown field, never
ignored.
"""

from typing import Annotated, Literal

from pydantic import Field

from treepos.framework.many import Many
from treepos.framework.sets import Set
from treepos.framework.spec import Spec

type MergeMethod = Literal["merge", "squash", "rebase"]
MERGE_METHODS: tuple[MergeMethod, ...] = ("merge", "squash", "rebase")


class PullRequest(Spec):
    approvals: Annotated[int, Field(ge=0, le=10)] = 0
    dismiss_stale: bool = False
    approve_last_push: bool = False
    resolve_threads: bool = False
    merge_methods: Set[MergeMethod] = MERGE_METHODS


class StatusCheck(Spec):
    context: Annotated[str, Field(min_length=1)]
    app_id: Annotated[int, Field(ge=1)] | None = None


class StatusChecks(Spec):
    strict: bool = False
    checks: Many[StatusCheck]


class BranchRuleGitHub(Spec):
    pattern: Annotated[str, Field(min_length=1)]  # GitHub's branch pattern: `main`, `release/*`
    pull_request: PullRequest | None = None
    status_checks: StatusChecks | None = None
    signed_commits: bool = False
    allow_force_push: bool = False
    allow_deletion: bool = False
    linear_history: bool = False


class BranchRuleSpec(Spec):
    github: BranchRuleGitHub

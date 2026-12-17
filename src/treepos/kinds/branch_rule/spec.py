"""`branch_rule`: its name, the branches it covers and leaves out, by pattern, and what merging and
pushing to them need.

A pull request rule, required status checks, signed commits and linear history are each on where
written, and force pushes and deletion are each refused unless allowed. The rest of what GitHub's
rulesets offer arrives as fields of its own: its enforcement and bypass actors, code-owner review,
whether status checks bind a branch's creation, required reviewers, who may update or create, the
commit message, author and committer email, and branch name patterns, a merge queue, required
deployments, code scanning, required workflows and GitHub's newer gates. Until each does, it's
refused as an unknown field, never ignored. Meanwhile its ruleset has code-owner review off and
status checks binding creation, the defaults those fields will take.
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
    name: Annotated[str, Field(min_length=1)]  # the key, and its ruleset's name after the prefix
    patterns: Many[str]  # GitHub's branch patterns it covers: `main`, `release/*`, `~ALL`
    exclude: Many[str] = ()  # and those it leaves out
    pull_request: PullRequest | None = None
    status_checks: StatusChecks | None = None
    signed_commits: bool = False
    allow_force_push: bool = False
    allow_deletion: bool = False
    linear_history: bool = False


class BranchRuleSpec(Spec):
    github: BranchRuleGitHub

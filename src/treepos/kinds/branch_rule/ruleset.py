"""A branch rule as the ruleset GitHub keeps it: named `treepos branch: ` and its name, covering the
branches its patterns match but those it leaves out, `~DEFAULT_BRANCH` and `~ALL` being GitHub's
own, with a rule for each requirement, by GitHub's names. Nothing is checked of what's written:
what the rule requires is the config's to say, and what GitHub refuses, it refuses."""

from treepos.core.json import JSON
from treepos.github.ruleset.model import Ruleset
from treepos.kinds.branch_rule.spec import MERGE_METHODS, BranchRuleSpec

PREFIX = "treepos branch: "  # each branch rule's ruleset is named its name after this


def as_ruleset(rule: BranchRuleSpec, repo: str, *, public: bool) -> Ruleset:
    """`rule` as the ruleset of the repo `repo`, public or not."""
    github = rule.github
    rules: dict[str, dict[str, JSON]] = {}
    if (pull := github.pull_request) is not None:
        rules["pull_request"] = {
            "required_approving_review_count": pull.approvals,
            "dismiss_stale_reviews_on_push": pull.dismiss_stale,
            "require_last_push_approval": pull.approve_last_push,
            "required_review_thread_resolution": pull.resolve_threads,
            "require_code_owner_review": False,
            "allowed_merge_methods": [m for m in MERGE_METHODS if m in pull.merge_methods],
        }
    if (checks := github.status_checks) is not None:
        rules["required_status_checks"] = {
            "strict_required_status_checks_policy": checks.strict,
            "do_not_enforce_on_create": False,
            "required_status_checks": [_check(c.context, c.app_id) for c in checks.checks],
        }
    if github.signed_commits:
        rules["required_signatures"] = {}
    if not github.allow_force_push:
        rules["non_fast_forward"] = {}
    if not github.allow_deletion:
        rules["deletion"] = {}
    if github.linear_history:
        rules["required_linear_history"] = {}
    include, exclude = tuple(map(_ref, github.patterns)), tuple(map(_ref, github.exclude))
    return Ruleset(repo, PREFIX + github.name, include, rules, exclude=exclude, public=public)


def _check(context: str, app_id: int | None) -> JSON:
    check: dict[str, JSON] = {"context": context}
    if app_id is not None:
        check["integration_id"] = app_id
    return check


def _ref(pattern: str) -> str:
    return pattern if pattern.startswith("~") else f"refs/heads/{pattern}"

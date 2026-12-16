"""What of a ruleset treepos compares: what it writes, read as GitHub may give it back. GitHub
gives a rule's parameters treepos never sends, such as newer ones or those a rule made by hand
has, so only those treepos writes are compared, and a pull request rule with no
`allowed_merge_methods` allows all three; required status checks are a set. A ruleset with bypass
actors, refs it leaves out, or not enforced, is never the one declared, which has none of them."""

from collections.abc import Mapping

from treepos.core.json import JSON
from treepos.github.ruleset.model import ACTIVE, Rules, Ruleset

MERGE_METHODS = ["merge", "squash", "rebase"]
PULL_REQUEST = (
    "required_approving_review_count",
    "dismiss_stale_reviews_on_push",
    "require_last_push_approval",
    "required_review_thread_resolution",
    "require_code_owner_review",
)
STATUS_CHECKS = ("strict_required_status_checks_policy", "do_not_enforce_on_create")


def same(desired: Ruleset, live: Ruleset) -> bool:
    """Whether `live` is the ruleset `desired` declares."""
    return (
        live.bypass == ()
        and live.exclude == ()
        and live.enforcement == ACTIVE
        and set(live.include) == set(desired.include)
        and compared(live.rules) == compared(desired.rules)
    )


def compared(rules: Rules) -> dict[str, object]:
    """`rules` as compared: each type, with the parameters treepos writes."""
    return {kind: _parameters(kind, parameters) for kind, parameters in rules.items()}


def _parameters(kind: str, parameters: Mapping[str, JSON]) -> object:
    match kind:
        case "pull_request":
            methods = _texts(parameters.get("allowed_merge_methods")) or MERGE_METHODS
            kept = {name: parameters.get(name) for name in PULL_REQUEST}
            return kept | {"allowed_merge_methods": frozenset(methods)}
        case "required_status_checks":
            checks = parameters.get("required_status_checks")
            listed = checks if isinstance(checks, list) else []
            each = frozenset(_check(c) for c in listed)
            return {name: parameters.get(name) for name in STATUS_CHECKS} | {"checks": each}
        case _:
            return {}


def _texts(values: JSON | None) -> list[str]:
    return [v for v in values if isinstance(v, str)] if isinstance(values, list) else []


def _check(check: JSON) -> tuple[object, object]:
    if not isinstance(check, dict):
        return (None, None)
    return (check.get("context"), check.get("integration_id"))

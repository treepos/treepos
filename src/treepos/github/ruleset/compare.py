"""What of a ruleset treepos compares: what it writes, read as GitHub may give it back. GitHub
gives a rule's parameters treepos never sends, such as newer ones or those a rule made by hand
has, so only those treepos writes are compared, and a pull request rule with no
`allowed_merge_methods` allows all three; required status checks and refs are each a set, and
bypass actors are compared in any order, each by its ID, type and mode, `always` where it names
none, as GitHub's default; one GitHub gives back with no ID, as it does an org admin's, matches by
its type and mode alone.
Its target and enforcement are compared exactly."""

from collections.abc import Mapping

from treepos.core.json import JSON
from treepos.github.ruleset.model import Rules, Ruleset

ALWAYS = "always"  # GitHub's bypass mode where an actor names none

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
        live.target == desired.target
        and live.enforcement == desired.enforcement
        and set(live.include) == set(desired.include)
        and set(live.exclude) == set(desired.exclude)
        and _alike([_actor(a) for a in live.bypass], [_actor(a) for a in desired.bypass])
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


def _alike(live: list[tuple[object, ...]], desired: list[tuple[object, ...]]) -> bool:
    """Whether the `live` actors are the `desired` ones, in any order, as many times each: those
    equal first, then each live one with no ID taking a desired one of its type and mode."""
    rest, unmatched = list(desired), list[tuple[object, ...]]()
    for actor in live:
        if actor in rest:
            rest.remove(actor)
        else:
            unmatched.append(actor)
    for actor in unmatched:
        like = next((d for d in rest if _idless(actor) and actor[1:] == d[1:]), None)
        if like is None:
            return False
        rest.remove(like)
    return not rest


def _idless(actor: tuple[object, ...]) -> bool:
    return len(actor) == 3 and actor[0] is None


def _actor(actor: JSON) -> tuple[object, ...]:
    if not isinstance(actor, dict):
        return (actor,)
    mode = actor.get("bypass_mode") or ALWAYS
    return (actor.get("actor_id"), actor.get("actor_type"), mode)

"""Teams and policies a test writes into an org's tree."""

from typing import Any

from tests.support.walk import written

DELEGATION: dict[str, Any] = {
    "handle": "delegation",
    "match": {"kind": "policy"},
    "writable": ["*"],
}  # the rule that lets a policy be written below another


def member_list(members: list[str], exclude: list[str] | None = None) -> dict[str, Any]:
    """A written `member_source/list` of `members`, less those `exclude` names."""
    return {"kind": "member_source/list", "spec": {"members": members, "exclude": exclude or []}}


def team(
    name: str, *members: str, previously: list[str] | None = None, **github: Any
) -> dict[str, Any]:
    """A written `team` named `name`, its handle that name lowercased with hyphens for spaces,
    with `github` over its settings, a list of `members` if it has any, and the names it had
    `previously`."""
    spec: dict[str, Any] = {"github": {"name": name} | github}
    if members:
        spec["github"]["members"] = member_list(list(members))
    if previously is not None:
        spec["previously"] = previously
    return written("team", name.lower().replace(" ", "-"), **spec)


def policy(handle: str, child: dict[str, Any], *rules: dict[str, Any]) -> dict[str, Any]:
    """A written `policy` of `rules` around `child`."""
    return written("policy", handle, rules=list(rules), child=child)

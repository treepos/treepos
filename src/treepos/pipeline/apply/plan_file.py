"""A plan file read back for apply, or refused when it can't be applied to the state it's given.

Applying to a live-state file touches nothing on GitHub, so a plan may be applied to one when it's
a preview only because it read local sources, and always only to the file whose snapshot it names:
that's how a test case plans, applies and plans again. A plan applied to live GitHub is no preview
at all, and was planned against live GitHub, which a snapshot doesn't name. Either way it names
the tree applying it, and the account it's applied as, as the plan format's rules say: none, for
a GitHub App, which signs in as no account. It's read back with its ID, a UUID, which apply's
result names it by. One an error stopped never applies. Each operation is read back by its object
type, and needs only ones before it. Whatever isn't in the plan format's shape is refused, saying
why, never applied in part.
"""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import cast
from uuid import UUID

from treepos.catalogue import OBJECT_TYPES
from treepos.core.codes import Code, Effect, Severity
from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.framework.plan_error import PlanError
from treepos.phases.reconcile.plan import Plan, Planned, operation_id
from treepos.pipeline.errors import BootstrapError
from treepos.pipeline.preview import SOURCES
from treepos.pipeline.result.header import RESULT


@dataclass(frozen=True)
class PlanFile:
    plan_id: str
    plan: Plan


def read_plan(
    path: Path,
    *,
    org: str,
    snapshot: str | None,
    tree_id: str | None = None,
    identity: int | None = None,
) -> PlanFile:
    """The plan at `path`, to apply to `org` whose live state has `snapshot`: a live-state file's
    digest, or none for live GitHub; by the tree `tree_id` names, as the account `identity`."""
    result = _object(_json(path), "the plan", path)
    _check(result, path, snapshot)
    if result.get("tree_id") != tree_id:
        raise BootstrapError(
            f"{path} was planned for tree {result.get('tree_id')}, not this one, {tree_id}"
        )
    planned_as = result.get("identity")
    as_id = planned_as.get("id") if isinstance(planned_as, dict) else None
    if as_id != identity:
        raise BootstrapError(
            f"{path} was planned as {_account(as_id)}, but the runner signs in as"
            f" {_account(identity)}"
        )
    operations = _list(result, "operations", path)
    plan = Plan(
        org,
        tuple(
            _planned(_object(op, f"operation {operation_id(i)}", path), i, org)
            for i, op in enumerate(operations)
        ),
    )
    return PlanFile(_plan_id(result, path), plan)


def _plan_id(result: dict[str, JSON], path: Path) -> str:
    """The plan's ID, a UUID as `plan` writes it."""
    plan_id = result.get("plan_id")
    try:
        if isinstance(plan_id, str) and str(UUID(plan_id)) == plan_id:
            return plan_id
    except ValueError:
        pass
    raise BootstrapError(f"{path} isn't named by a plan_id, a UUID: {plan_id!r}")


def _json(path: Path) -> JSON:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError) as error:
        raise BootstrapError(f"the plan {path} can't be read: {error}") from error
    except json.JSONDecodeError as error:
        raise BootstrapError(f"the plan {path} isn't JSON: {error}") from error


def _check(result: dict[str, JSON], path: Path, snapshot: str | None) -> None:
    if result.get("command") != "plan":
        raise BootstrapError(f"{path} isn't a plan in result format {RESULT}")
    if result.get("result") != RESULT:
        raise BootstrapError(
            f"{path} is a plan in result format {result.get('result')}, not {RESULT}: "
            "plan again with this treepos"
        )
    findings = [_object(each, "a finding", path) for each in _list(result, "findings", path)]
    stopping = [f.get("code") for f in findings if _stops(f)]
    if stopping:
        raise BootstrapError(f"{path} can't be applied: an error stopped its run: {stopping[0]}")
    preview = result.get("preview")
    allowed = {SOURCES} if snapshot is not None else set[JSON]()
    if not isinstance(preview, list) or not set(cast(list[JSON], preview)) <= allowed:
        reasons = preview if isinstance(preview, list) else "none listed"
        where = "a live-state file" if snapshot is not None else "GitHub"
        raise BootstrapError(f"{path} is a preview, so it can't be applied to {where}: {reasons}")
    if result.get("snapshot") != snapshot:
        raise BootstrapError(
            f"{path} was planned against another live state, so it can't be applied to this one"
        )


def _account(account: object) -> str:
    return "no account" if account is None else f"account {account}"


def _stops(finding: dict[str, JSON]) -> bool:
    try:
        code, level = Code(finding.get("code")), Severity(finding.get("level"))
    except ValueError:
        return False  # a code or level this engine doesn't know stops nothing it applies
    return code.effect_at(level) is Effect.RUN


def _planned(operation: dict[str, JSON], position: int, org: str) -> Planned:
    where = f"operation {operation_id(position)}"
    if operation.get("id") != operation_id(position):
        raise BootstrapError(f"{where}: a plan's ids count up from 1, in order")
    needs = operation.get("needs", [])
    if not isinstance(needs, list) or not all(_earlier(n, position) for n in needs):
        raise BootstrapError(f"{where}: needs only the ids of operations before it")
    target, preconditions, changes = (
        _field(operation, field) for field in ("target", "preconditions", "changes")
    )
    kind = target.get("kind")
    if not isinstance(kind, str) or kind not in OBJECT_TYPES:
        raise BootstrapError(f"{where}: {kind} isn't an object type this engine applies")
    op = operation.get("op")
    described = Described(op if isinstance(op, str) else "", target, preconditions, changes)
    try:
        read = OBJECT_TYPES[kind].read_back(described, org)
    except PlanError as error:
        raise BootstrapError(f"{where}: {error}") from error
    return Planned(kind, read, None, needs=tuple(cast(int, n) - 1 for n in needs))


def _earlier(need: JSON, position: int) -> bool:
    return isinstance(need, int) and not isinstance(need, bool) and 1 <= need <= position


def _field(operation: dict[str, JSON], field: str) -> dict[str, JSON]:
    """An operation's JSON object at `field`, or an empty one where it has none."""
    value = operation.get(field, {})
    return cast(dict[str, JSON], value) if isinstance(value, dict) else {}


def _object(value: JSON, what: str, path: Path) -> dict[str, JSON]:
    if not isinstance(value, dict):
        raise BootstrapError(f"{path}: {what} isn't a JSON object")
    return value


def _list(result: dict[str, JSON], field: str, path: Path) -> list[JSON]:
    value = result.get(field, [])
    if not isinstance(value, list):
        raise BootstrapError(f"{path}: the plan's {field} isn't a list")
    return value

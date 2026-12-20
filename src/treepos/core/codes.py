"""The catalogue of finding codes: what each reports, its default severity and its effect.

A code's severity is a default the run's `checks` may change later; its effect on the run is
fixed.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class Effect(StrEnum):
    """What a finding at error level does to the run, fixed per code."""

    NODE = "node"  # holds the node it's about, and everything below it
    CHANGE = "change"  # keeps one change, and those that need it, from applying
    REPORT = "report"  # only reported


@dataclass(frozen=True)
class CodeInfo:
    summary: str  # a template, filled from the finding's params
    severity: Severity
    effect: Effect


class Code(StrEnum):
    """Every finding code. A code is an interface: never renamed, never reused."""

    SCHEMA_INVALID = "schema_invalid"
    UNKNOWN_FIELD = "unknown_field"
    DUPLICATE_ENTRY = "duplicate_entry"
    TEAM_DIRECTION = "team_direction"
    REF_UNREADABLE = "ref_unreadable"
    REF_REPO_MISSING = "ref_repo_missing"
    REF_NOT_A_FILE = "ref_not_a_file"
    RENDER_ERROR = "render_error"
    YAML_NOT_STRICT = "yaml_not_strict"
    REF_CYCLE = "ref_cycle"
    REF_DEPTH_EXCEEDED = "ref_depth_exceeded"
    RENDERER_NOT_ALLOWED = "renderer_not_allowed"
    LIVE_UNREADABLE = "live_unreadable"
    NAME_CLAIMED_TWICE = "name_claimed_twice"
    NAME_CHANGED = "name_changed"
    OWNER_CHANGE_WAITING = "owner_change_waiting"
    PLAN_LIMITATION = "plan_limitation"
    REPO_CLAIMED = "repo_claimed"
    REPO_REPLACED = "repo_replaced"
    RUNNER_REPO_UNNAMED = "runner_repo_unnamed"
    RUNNER_REPO_UNDECLARED = "runner_repo_undeclared"
    RULESET_UNDECLARED = "ruleset_undeclared"
    SETTING_UNREAD = "setting_unread"
    NODE_HELD = "node_held"
    PRECONDITION_FAILED = "precondition_failed"
    APPLY_ERROR = "apply_error"
    PEOPLE_BINDING_INVALID = "people_binding_invalid"
    RETIRED_HANDLE_USED = "retired_handle_used"
    NOT_A_MEMBER = "not_a_member"
    MEMBER_EXCLUDED = "member_excluded"
    MEMBER_SUSPENDED = "member_suspended"
    VALUE_REPEATED = "value_repeated"
    POLICY_VIOLATION = "policy_violation"
    BREAK_GLASS_SUSPENDED = "break_glass_suspended"
    BASE_PERMISSION_GRANTS_RUNNER_REPO_WRITE = "base_permission_grants_runner_repo_write"
    CREDENTIAL_KEY_SIGNED_IN = "credential_key_signed_in"
    CREDENTIAL_KEY_UNAUTHENTICATED = "credential_key_unauthenticated"

    @property
    def info(self) -> CodeInfo:
        return _CATALOGUE[self]

    def effect_at(self, level: Severity) -> Effect | None:
        """What a finding of this code at `level` does to the run: its effect, only at error."""
        return self.info.effect if level is Severity.ERROR else None


_CATALOGUE: Mapping[Code, CodeInfo] = {
    Code.SCHEMA_INVALID: CodeInfo("{problem}", Severity.ERROR, Effect.NODE),
    Code.DUPLICATE_ENTRY: CodeInfo("{problem}", Severity.ERROR, Effect.NODE),
    Code.UNKNOWN_FIELD: CodeInfo("isn't a field of {kind}", Severity.ERROR, Effect.NODE),
    Code.TEAM_DIRECTION: CodeInfo("{problem}", Severity.ERROR, Effect.NODE),
    Code.REF_UNREADABLE: CodeInfo("{file} can't be read: {problem}", Severity.ERROR, Effect.NODE),
    Code.REF_REPO_MISSING: CodeInfo(
        "{file} can't be read: {problem}. If this tree is to make the repo, first apply its entry"
        " without this ref, then add {file_path} to the new repo, then put the ref back",
        Severity.ERROR,
        Effect.NODE,
    ),
    Code.REF_NOT_A_FILE: CodeInfo(
        "{file} can't be read: {problem}. A ref reads one file: share a file with a ref/file",
        Severity.ERROR,
        Effect.NODE,
    ),
    Code.RENDER_ERROR: CodeInfo("{problem}", Severity.ERROR, Effect.NODE),
    Code.YAML_NOT_STRICT: CodeInfo("{problem}", Severity.ERROR, Effect.NODE),
    Code.REF_CYCLE: CodeInfo(
        "{file} refs {target}, already read on this line: {steps}", Severity.ERROR, Effect.NODE
    ),
    Code.RENDERER_NOT_ALLOWED: CodeInfo(
        "{renderer} isn't a renderer this runner runs", Severity.ERROR, Effect.NODE
    ),
    Code.LIVE_UNREADABLE: CodeInfo(
        "type {type} couldn't be read, so nothing of it is planned: {reason}",
        Severity.ERROR,
        Effect.NODE,
    ),
    Code.NAME_CLAIMED_TWICE: CodeInfo("{type} {address} {problem}", Severity.ERROR, Effect.NODE),
    Code.NAME_CHANGED: CodeInfo(
        "{type} {live} is named {declared} here, so nothing about it is changed: {problem}",
        Severity.ERROR,
        Effect.CHANGE,
    ),
    Code.OWNER_CHANGE_WAITING: CodeInfo(
        "{type} {address} gets its new owner once nothing is held: until then, a held node could"
        " still declare it",
        Severity.ERROR,
        Effect.CHANGE,
    ),
    Code.PLAN_LIMITATION: CodeInfo(
        "{type} {name} isn't planned: {problem}", Severity.ERROR, Effect.CHANGE
    ),
    Code.REPO_CLAIMED: CodeInfo(
        "repo {name}, which isn't marked managed, is claimed: the plan sets every setting",
        Severity.WARNING,
        Effect.REPORT,
    ),
    Code.REPO_REPLACED: CodeInfo(
        "repo {new} is new, and {old}, which no file read declares now, isn't renamed to it: list"
        " its name in previously if {new} is the same repo",
        Severity.WARNING,
        Effect.REPORT,
    ),
    Code.RUNNER_REPO_UNNAMED: CodeInfo(
        "no runner repo was named, so none of the org's repos is spared as the runner's",
        Severity.WARNING,
        Effect.REPORT,
    ),
    Code.RUNNER_REPO_UNDECLARED: CodeInfo(
        "repo {name} is kept as the runner repo though no node declares it, so treepos neither"
        " manages nor checks its settings: declare it",
        Severity.WARNING,
        Effect.REPORT,
    ),
    Code.RULESET_UNDECLARED: CodeInfo(
        "repo {repo}'s ruleset {name} isn't a branch rule any node declares, so it's deleted, and"
        " the protection it gives with it: declare it as a branch rule to keep it",
        Severity.WARNING,
        Effect.REPORT,
    ),
    Code.NODE_HELD: CodeInfo(
        "held with everything below it: nothing is planned for them, and nothing is removed but"
        " people the org keeps out, such as a suspended account, and people leaving the org while"
        " the org itself isn't held, until this is fixed: {codes}",
        Severity.WARNING,
        Effect.REPORT,
    ),
    Code.SETTING_UNREAD: CodeInfo(
        "the {type}'s {settings} can't be read by the account reading it, so they aren't planned",
        Severity.ERROR,
        Effect.CHANGE,
    ),
    Code.PRECONDITION_FAILED: CodeInfo(
        "operation {operation} was skipped: {reason}", Severity.WARNING, Effect.REPORT
    ),
    Code.APPLY_ERROR: CodeInfo(
        "GitHub refused operation {operation}: {reason}", Severity.ERROR, Effect.CHANGE
    ),
    Code.PEOPLE_BINDING_INVALID: CodeInfo("{problem}", Severity.ERROR, Effect.NODE),
    Code.RETIRED_HANDLE_USED: CodeInfo(
        "{handle} is retired, so it's dropped from this list", Severity.WARNING, Effect.REPORT
    ),
    Code.NOT_A_MEMBER: CodeInfo(
        "{handle} isn't one of the org's members", Severity.ERROR, Effect.NODE
    ),
    Code.MEMBER_EXCLUDED: CodeInfo(
        "{handle} is excluded, so it's dropped from these members", Severity.WARNING, Effect.REPORT
    ),
    Code.MEMBER_SUSPENDED: CodeInfo(
        "{handle} is suspended, so it's dropped from these members", Severity.WARNING, Effect.REPORT
    ),
    Code.VALUE_REPEATED: CodeInfo(
        "{values} written again in this list, so each is read once", Severity.WARNING, Effect.REPORT
    ),
    Code.POLICY_VIOLATION: CodeInfo("{problem}", Severity.ERROR, Effect.NODE),
    Code.BREAK_GLASS_SUSPENDED: CodeInfo(
        "{handle} is break-glass, so treepos never removes them, and suspended, so it must: say"
        " which",
        Severity.ERROR,
        Effect.NODE,
    ),
    Code.BASE_PERMISSION_GRANTS_RUNNER_REPO_WRITE: CodeInfo(
        "the base permission {permission} gives every member {permission} on the runner repo, so"
        " every member can change its workflows and the run's settings",
        Severity.WARNING,
        Effect.REPORT,
    ),
    Code.REF_DEPTH_EXCEEDED: CodeInfo(
        "this ref would be file {hop} on its line of refs, deeper than treepos reads: at most"
        " {cap} files, fewer where each nests its refs deeply",
        Severity.ERROR,
        Effect.NODE,
    ),
    Code.CREDENTIAL_KEY_SIGNED_IN: CodeInfo(
        "the run signed in with {key}", Severity.INFO, Effect.REPORT
    ),
    Code.CREDENTIAL_KEY_UNAUTHENTICATED: CodeInfo(
        "the run signed in with {key}, as the keys before it didn't authenticate",
        Severity.WARNING,
        Effect.REPORT,
    ),
}

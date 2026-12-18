"""A policy chain's verdict on what's below it: writable fields, the policies' defaults, and checks,
on each object as it's read, and on a ref before it's fetched.

Each case wraps what's read in policies and reads it.
"""

import json
from functools import partial
from typing import Annotated, Any

import pytest
from tests.support.org import organization
from tests.support.trees import DELEGATION, policy, team
from tests.support.walk import read_files, written

from treepos.catalogue import CATALOGUE
from treepos.core.codes import Code
from treepos.core.files import Branch, FileAt
from treepos.core.findings import Finding
from treepos.core.paths import NodePath
from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.spec import Spec
from treepos.kinds.policy import POLICY
from treepos.kinds.ref import REF
from treepos.kinds.ref.file import REF_FILE
from treepos.kinds.renderer import RENDERER
from treepos.kinds.renderer.none import RENDERER_NONE
from treepos.phases.compile.walk import build

TEAMS = {"handle": "teams", "match": {"kind": "team"}}
RULES = "spec.teams[0].spec.child.spec.rules"


def verdict(*teams: dict[str, Any]) -> list[tuple[str, str]]:
    return verdict_in(organization(teams=list(teams)))


def verdict_in(org: dict[str, Any]) -> list[tuple[str, str]]:
    found = build(org, catalogue=CATALOGUE, within=NodePath(), file_node=NodePath()).findings
    assert all(f.code is Code.POLICY_VIOLATION for f in found)
    return [(str(f.at), f.summary) for f in found]


def with_a_team_one_node_below(team_depth: int) -> list[tuple[str, str]]:
    """What a policy around repo platform says of team devs, which its config, a node, declares
    one node below the policy's child, where the policy's grant for teams reaches `team_depth`."""
    config = written("repository_config", "platform", teams=[team("devs")])
    platform = written("repository", "platform", github={"name": "platform"}, config=config)
    rules = [
        {"handle": "repos", "match": {"kind": "repository"}, "writable": ["*"]},
        {
            "handle": "configs",
            "match": {"kind": "repository_config", "depth": 1},
            "writable": ["*"],
        },
        {"handle": "teams", "match": {"kind": "team", "depth": team_depth}, "writable": ["*"]},
    ]
    return verdict_in(organization(repositories=[policy("p", platform, *rules)]))


def said(found: list[tuple[str, str]], at: str, *parts: str) -> bool:
    """Whether a finding at `at` has each of `parts` in its summary."""
    return any(where == at and all(part in summary for part in parts) for where, summary in found)


def test_with_no_rules_nothing_below_may_be_written() -> None:
    assert verdict(policy("p", team("devs"))) == [
        (
            "spec.teams[0].spec.child.spec.github.name",
            "team devs's github.name isn't writable here: policy p doesn't allow it",
        )
    ]


def test_a_rule_makes_its_kinds_fields_writable_and_its_checks_run_on_the_values() -> None:
    names = TEAMS | {
        "writable": ["*"],
        "validate": [{"path": "github.name", "glob": ["platform-*"]}],
    }
    assert verdict(policy("p", team("platform-devs"), names)) == []
    assert verdict(policy("p", team("devs"), names)) == [
        (
            "spec.teams[0].spec.child.spec.github.name",
            "team devs's github.name fails rule teams of policy p, by acme",
        )
    ]


def test_a_check_failing_on_a_refused_write_is_left_to_the_refusal() -> None:
    rule = TEAMS | {
        "writable": ["*", "!github.privacy"],
        "validate": [
            {"path": "github.privacy", "in": ["closed"]},
            {"path": "github.description", "const": "Ours"},
        ],
    }
    found = verdict(policy("p", team("devs", privacy="secret"), rule))
    assert [summary for _, summary in found] == [
        "team devs's github.privacy isn't writable here: policy p doesn't allow it",
        "team devs's github.description fails rule teams of policy p, by acme",
    ]


def test_only_a_check_on_a_refused_path_or_under_it_is_left_to_the_refusal() -> None:
    rule = TEAMS | {
        "writable": ["github.*"],
        "validate": [
            {"path": "previously[]", "const": "z"},  # each refused element: left
            {"path": "previously", "includes": ["z"]},  # the list holding them: reported
            {"path": "github.*", "const": "z"},  # nothing under it refused: reported
        ],
    }
    found = verdict(policy("p", team("devs", previously=["a", "b"]), rule))
    assert [summary for _, summary in found] == [
        "team devs's previously[] isn't writable here: policy p doesn't allow it",
        "team devs's previously fails rule teams of policy p, by acme",
        "team devs's github.* fails rule teams of policy p, by acme",
    ]


def test_every_policy_above_applies_at_once_and_the_nearest_refusing_is_named() -> None:
    outer = TEAMS | {"writable": ["*"]}
    inner = TEAMS | {"writable": ["github.name"]}
    wrapped = policy(
        "outer", policy("inner", team("devs", privacy="closed"), inner), outer, DELEGATION
    )
    [(at, summary)] = verdict(wrapped)
    assert at == "spec.teams[0].spec.child.spec.child.spec.github.privacy"
    assert "policy inner doesn't allow it" in summary


def test_a_policy_below_another_is_written_only_where_a_rule_makes_policies_writable() -> None:
    outer = TEAMS | {"writable": ["*"]}
    found = verdict(
        policy("outer", policy("inner", team("devs"), TEAMS | {"writable": ["*"]}), outer)
    )
    assert said(found, f"{RULES}[0].handle", "policy inner's rules[].handle isn't writable")
    assert said(found, f"{RULES}[0].writable[0]", "policy inner's rules[].writable[] isn't")


def test_a_rule_that_denies_its_kind_fails_every_match() -> None:
    deny = TEAMS | {"deny": True}
    assert (
        "spec.teams[0].spec.child",
        "rule teams of policy p, by acme, denies team devs",
    ) in verdict(policy("p", team("devs"), deny))


def test_a_rule_that_denies_its_kind_and_checks_it_fails_every_match_and_each_check() -> None:
    checked = TEAMS | {"deny": True, "validate": [{"path": "github.privacy", "const": "secret"}]}
    found = verdict(policy("p", team("devs", privacy="closed"), checked | {"writable": ["*"]}))
    assert found == [
        ("spec.teams[0].spec.child", "rule teams of policy p, by acme, denies team devs"),
        (
            "spec.teams[0].spec.child.spec.github.privacy",
            "team devs's github.privacy fails rule teams of policy p, by acme",
        ),
    ]


def test_a_rules_handle_and_exclude_choose_what_it_applies_to() -> None:
    only_ops = {
        "handle": "ops",
        "match": {"kind": "team", "handle": "o*"},
        "writable": ["*"],
        "validate": [{"path": "github.privacy", "const": "secret"}],
    }
    assert verdict(policy("p", team("devs"), only_ops, TEAMS | {"writable": ["*"]})) == []
    excluded = only_ops | {"exclude": {"handle": "ops"}}
    assert (
        verdict(policy("p", team("ops", privacy="closed"), excluded, TEAMS | {"writable": ["*"]}))
        == []
    )


@pytest.mark.parametrize(
    "outer",
    [["github.name"], ["*", "!github.privacy"]],
    ids=["an ancestor not granting it", "an ancestor taking it out"],
)
@pytest.mark.parametrize("granted", ["github.privacy", "github"])
def test_a_grant_wider_than_an_ancestors_is_no_error_and_the_ancestor_still_refuses_the_write(
    outer: list[str], granted: str
) -> None:
    inner = TEAMS | {"writable": [granted]}
    below = policy("inner", team("devs", privacy="closed"), inner)
    found = verdict(policy("outer", below, TEAMS | {"writable": outer}, DELEGATION))
    assert (
        "spec.teams[0].spec.child.spec.child.spec.github.privacy",
        "team devs's github.privacy isn't writable here: policy outer doesn't allow it",
    ) in found
    assert not any(at.startswith(RULES) for at, _ in found)


def test_a_grant_at_depth_0_refuses_a_write_one_node_below() -> None:
    assert with_a_team_one_node_below(0) == [
        (
            "spec.repositories[0].spec.child.spec.config.spec.teams[0].spec.github.name",
            "team devs's github.name isn't writable here: policy p doesn't allow it",
        )
    ]


def test_a_grant_at_depth_1_allows_it() -> None:
    assert with_a_team_one_node_below(1) == []


BASE = FileAt("org-tree", Branch("main"), ".treepos/base.yaml")
DOCS = BASE.beside("widgets/docs.yaml")
SUB = BASE.beside("sub.yaml")


class Realm(Spec):
    realms: Annotated[Many[Held], Holds("realm")] = ()
    widgets: Annotated[Many[Held], Holds("widget")] = ()


class Widget(Spec):
    pass


REFS = Catalogue.build(
    [
        POLICY,
        REF,
        REF_FILE,
        RENDERER,
        RENDERER_NONE,
        Kind(name="realm", role=Role.OBJECT, spec=Realm, node=True),
        Kind(name="widget", role=Role.OBJECT, spec=Widget),
    ]
)
realm, widget, wrap = (partial(written, kind) for kind in ("realm", "widget", "policy"))


def file_ref(handle: str, file: str) -> dict[str, Any]:
    return written("ref/file", handle, file=file)


def read(files: dict[FileAt, dict[str, Any]]) -> list[Finding]:
    """The findings of reading `BASE`, with `files` for the refs to read."""
    texts = {at: json.dumps(content) for at, content in files.items()}
    return list(read_files(texts, BASE, catalogue=REFS).findings)


def refused(findings: list[Finding]) -> list[tuple[Code, FileAt | None, str]]:
    return [(f.code, f.file, str(f.at)) for f in findings]


DENY_REFS = {"handle": "no-refs", "match": {"kind": "ref/*"}, "deny": True}
VIOLATION = Code.POLICY_VIOLATION


def test_a_ref_a_rule_denies_is_refused_at_the_ref_and_never_fetched() -> None:
    wrapped = wrap("p", rules=[DENY_REFS], child=file_ref("docs", "widgets/docs.yaml"))
    findings = read({BASE: realm("acme", widgets=[wrapped])})  # docs.yaml isn't there to fetch
    assert refused(findings) == [(VIOLATION, BASE, "spec.widgets[0].spec.child")]
    assert "no-refs" in findings[0].summary  # which rule refused it


def test_a_rules_checks_run_on_a_refs_own_fields_before_its_fetched() -> None:
    only_widgets = {
        "handle": "widget-files",
        "match": {"kind": "ref/file"},
        "validate": [{"path": "file", "glob": ["widgets/*"]}],
    }
    inside = wrap("p", rules=[only_widgets], child=file_ref("docs", "widgets/docs.yaml"))
    assert read({BASE: realm("acme", widgets=[inside]), DOCS: widget("docs")}) == []
    outside = wrap("p", rules=[only_widgets], child=file_ref("docs", "docs.yaml"))
    findings = read({BASE: realm("acme", widgets=[outside])})  # nor is docs.yaml there to fetch
    assert refused(findings) == [(VIOLATION, BASE, "spec.widgets[0].spec.child.spec.file")]


def test_a_ref_written_in_the_node_a_policys_child_is_is_at_depth_0() -> None:
    at_the_child = DENY_REFS | {"match": {"kind": "ref/*", "handle": "inner", "depth": 0}}
    realms = {"handle": "realms", "match": {"kind": "realm"}, "writable": ["*"]}
    wrapped = wrap("p", rules=[at_the_child, realms], child=file_ref("sub", "sub.yaml"))
    findings = read(
        {
            BASE: realm("acme", realms=[wrapped]),
            SUB: realm("sub", widgets=[file_ref("inner", "widgets/docs.yaml")]),
        }
    )
    assert refused(findings) == [(VIOLATION, SUB, "spec.widgets[0]")]


def test_a_policy_outside_another_has_the_node_below_both_at_depth_0() -> None:
    at_the_child = {"handle": "here", "match": {"kind": "realm", "depth": 0}, "deny": True}
    policies = {"handle": "policies", "match": {"kind": "policy"}, "writable": ["*"]}
    inner = wrap("inner", child=realm("x"))
    outer = wrap("outer", rules=[at_the_child, policies], child=inner)
    findings = read({BASE: realm("acme", realms=[outer])})
    assert refused(findings) == [(VIOLATION, BASE, "spec.realms[0].spec.child.spec.child")]


def test_the_ref_a_policys_child_is_is_the_childs_own_at_depth_0() -> None:
    own = DENY_REFS | {"match": {"kind": "ref/*", "depth": 0}}
    wrapped = wrap("p", rules=[own], child=file_ref("sub", "sub.yaml"))
    findings = read({BASE: realm("acme", realms=[wrapped])})
    assert refused(findings) == [(VIOLATION, BASE, "spec.realms[0].spec.child")]


def test_a_ref_in_a_node_written_below_the_policys_child_is_at_that_nodes_depth() -> None:
    at_the_child = DENY_REFS | {"match": {"kind": "ref/*", "depth": 0}}
    realms = {"handle": "realms", "match": {"kind": "realm"}, "writable": ["*"]}
    deeper = realm("deeper", widgets=[file_ref("docs", "widgets/docs.yaml")])
    wrapped = wrap("p", rules=[at_the_child, realms], child=realm("sub", realms=[deeper]))
    assert read({BASE: realm("acme", realms=[wrapped]), DOCS: widget("docs")}) == []


def test_a_refs_own_fields_are_never_refused_as_not_writable_since_its_field_governs_it() -> None:
    wrapped = wrap("p", child=file_ref("docs", "widgets/docs.yaml"))  # no rules: nothing writable
    assert read({BASE: realm("acme", widgets=[wrapped]), DOCS: widget("docs")}) == []


def test_a_bang_reaches_only_what_its_own_rule_matches() -> None:
    rules = (
        TEAMS | {"writable": ["*"]},
        {
            "handle": "ops",
            "match": {"kind": "team", "handle": "ops"},
            "writable": ["!github.privacy"],
        },
    )
    assert verdict(policy("p", team("devs", privacy="closed"), *rules)) == []
    found = verdict(policy("p", team("ops", privacy="closed"), *rules))
    assert found == [
        (
            "spec.teams[0].spec.child.spec.github.privacy",
            "team ops's github.privacy isn't writable here: policy p doesn't allow it",
        )
    ]


def test_a_refused_list_of_values_is_refused_once_for_its_elements() -> None:
    found = verdict(
        policy("p", team("devs", previously=["a", "b"]), TEAMS | {"writable": ["github.*"]})
    )
    assert found == [
        (
            "spec.teams[0].spec.child.spec.previously[0]",
            "team devs's previously[] isn't writable here: policy p doesn't allow it",
        )
    ]


def test_each_element_may_be_writable_while_the_list_written_empty_isnt() -> None:
    elements = TEAMS | {"writable": ["github.*", "previously[]"]}
    assert verdict(policy("p", team("devs", previously=["a"]), elements)) == []
    found = verdict(policy("p", team("devs", previously=[]), elements))
    assert [summary for _, summary in found] == [
        "team devs's previously isn't writable here: policy p doesn't allow it"
    ]


def test_a_writable_path_reaching_into_a_field_holding_objects_is_refused() -> None:
    reaching = TEAMS | {"writable": ["*", "!github.members.spec"]}
    found = verdict(policy("p", team("devs"), reaching))
    assert [summary for _, summary in found] == [
        "rule teams of policy p, by acme, writes !github.members.spec, which reaches into"
        " github.members, a field holding objects: a rule on their own kind says what's writable"
        " on them"
    ]


def test_a_bang_rule_takes_out_nothing_from_what_it_excludes() -> None:
    rules = (
        TEAMS | {"writable": ["*"]},
        TEAMS | {"handle": "closed", "exclude": {"handle": "ops"}, "writable": ["!github.privacy"]},
    )
    assert verdict(policy("p", team("ops", privacy="closed"), *rules)) == []
    assert len(verdict(policy("p", team("devs", privacy="closed"), *rules))) == 1


def test_a_refused_field_of_every_element_is_refused_once_named_by_its_path() -> None:
    second = TEAMS | {"handle": "names", "writable": ["github.name"]}
    inner = policy("inner", team("devs"), TEAMS | {"writable": ["*"]}, second)
    policies = {
        "handle": "policies",
        "match": {"kind": "policy"},
        "writable": ["child", "rules[].handle", "rules[].match"],
    }
    found = verdict(policy("outer", inner, TEAMS | {"writable": ["*"]}, policies))
    assert [s for _, s in found] == [
        "policy inner's rules[].writable[] isn't writable here: policy outer doesn't allow it"
    ]


@pytest.mark.parametrize("entry", ["!github.members.*", "github.members.spec"])
def test_any_step_under_a_field_holding_objects_is_refused(entry: str) -> None:
    found = verdict(policy("p", team("devs"), TEAMS | {"writable": ["*", entry]}))
    assert [s for _, s in found if "reaches into github.members" in s] != []


def test_a_field_holding_objects_may_itself_be_writable() -> None:
    assert (
        verdict(policy("p", team("devs"), TEAMS | {"writable": ["github.*", "github.members"]}))
        == []
    )


CLOSED = [{"path": "github.privacy", "const": "closed"}]


def test_a_rule_whose_when_doesnt_hold_grants_and_checks_nothing() -> None:
    # Its grant covers the field its when reads, so the child may write that field only as closed.
    closed_teams = {
        "handle": "closed",
        "match": {"kind": "team", "when": CLOSED},
        "writable": ["*"],
        "validate": [{"path": "github.name", "glob": ["platform-*"]}],
    }
    assert verdict(policy("p", team("platform-devs", privacy="closed"), closed_teams)) == []
    found = verdict(policy("p", team("devs", privacy="secret"), closed_teams))
    assert [summary for _, summary in found] == [
        "team devs's github.name isn't writable here: policy p doesn't allow it",
        "team devs's github.privacy isn't writable here: policy p doesn't allow it",
    ]


def test_a_rule_matches_on_a_value_a_policys_default_fills() -> None:
    closing = TEAMS | {
        "writable": ["github.name"],
        "defaults": [{"path": "github.privacy", "value": "closed"}],
    }
    denied = {"handle": "no-closed", "match": {"kind": "team", "when": CLOSED}, "deny": True}
    assert verdict(policy("p", team("devs"), closing, denied)) == [
        ("spec.teams[0].spec.child", "rule no-closed of policy p, by acme, denies team devs")
    ]


def test_an_excludes_when_takes_out_each_object_it_holds_on() -> None:
    secret = {
        "handle": "secret",
        "match": {"kind": "team"},
        "validate": [{"path": "github.privacy", "const": "secret"}],
        "exclude": {"when": [{"path": "github.description", "glob": ["legacy*"]}]},
    }
    legacy = team("devs", privacy="closed", description="legacy team")
    assert verdict(policy("p", legacy, secret, TEAMS | {"writable": ["*"]})) == []
    assert said(
        verdict(policy("p", team("devs", privacy="closed"), secret, TEAMS | {"writable": ["*"]})),
        "spec.teams[0].spec.child.spec.github.privacy",
        "fails rule secret",
    )


def test_a_rules_when_reads_a_value_its_file_writes_even_where_that_write_is_refused() -> None:
    names = TEAMS | {"writable": ["github.name"]}
    denied = {"handle": "no-closed", "match": {"kind": "team", "when": CLOSED}, "deny": True}
    found = verdict(policy("p", team("devs", privacy="closed"), names, denied))
    assert [summary for _, summary in found] == [
        "team devs's github.privacy isn't writable here: policy p doesn't allow it",
        "rule no-closed of policy p, by acme, denies team devs",
    ]


def test_a_holders_when_decides_whether_its_grant_opens_its_entries() -> None:
    def config_of(visibility: str) -> dict[str, Any]:
        rule = {"kind": "branch_rule", "spec": {"github": {"name": "main", "patterns": ["main"]}}}
        config = written(
            "repository_config", "api", github={"visibility": visibility, "branches": [rule]}
        )
        private = {"path": "github.visibility", "const": "private"}
        configs = {
            "handle": "private",
            "match": {"kind": "repository_config", "when": [private]},
            "writable": ["*"],
        }
        repo = written(
            "repository", "api", github={"name": "api"}, config=policy("p", config, configs)
        )
        return organization(repositories=[repo])

    assert verdict_in(config_of("private")) == []
    refused = [summary for _, summary in verdict_in(config_of("public"))]
    assert (
        "repository_config api's github.branches isn't writable here: policy p doesn't allow it"
        in refused
    )
    assert not any("branch_rule main" in summary for summary in refused)


def test_a_when_met_only_by_a_policys_default_grants_what_the_file_writes() -> None:
    rule = {"kind": "branch_rule", "spec": {"github": {"name": "main", "patterns": ["main"]}}}
    config = written("repository_config", "api", github={"branches": [rule]})
    public = {
        "handle": "public",
        "match": {"kind": "repository_config"},
        "defaults": [{"path": "github.visibility", "value": "public"}],
    }
    opened = {
        "handle": "opened",
        "match": {
            "kind": "repository_config",
            "when": [{"path": "github.visibility", "const": "public"}],
        },
        "writable": ["*"],
    }
    repo = written(
        "repository", "api", github={"name": "api"}, config=policy("p", config, public, opened)
    )
    assert verdict_in(organization(repositories=[repo])) == []

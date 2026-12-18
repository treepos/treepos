"""A policy's defaults: what they fill on the objects below, as each is read, and what's wrong.

Each case wraps a team, or a repo's config, in policies, reads it, and looks at the object as it
ends up and at what's found.
"""

from typing import Any

from tests.support.org import organization
from tests.support.trees import DELEGATION, policy, team
from tests.support.walk import written

from treepos.catalogue import CATALOGUE
from treepos.core.outcome import Outcome
from treepos.core.paths import NodePath
from treepos.framework.bounded import Bounded, Written
from treepos.framework.built import Built
from treepos.framework.pass_through import Wrapping
from treepos.framework.placed import Placed
from treepos.kinds.policy.bounds import bounds
from treepos.phases.compile.validate import validate
from treepos.phases.compile.walk import build

TEAMS = {"handle": "teams", "match": {"kind": "team"}, "writable": ["*"]}
AT = "spec.teams[0].spec.child.spec.github"


def read(org: dict[str, Any]) -> tuple[Built, list[tuple[str, str]]]:
    outcome = build(org, catalogue=CATALOGUE, within=NodePath(), file_node=NodePath())
    assert outcome.value is not None
    return outcome.value, [(str(f.at), f.summary) for f in outcome.findings]


def defaulted(*defaults: dict[str, Any], rule: dict[str, Any] = TEAMS) -> dict[str, Any]:
    return rule | {"defaults": list(defaults)}


def a_team(wrapped: dict[str, Any]) -> tuple[dict[str, Any], list[tuple[str, str]]]:
    """Team devs's GitHub settings as it ends up, wrapped as `wrapped` says, and what's found."""
    org, found = read(organization(teams=[wrapped]))
    [devs] = [c.built for c in org.children if c.built.placed.definition.name == "team"]
    return devs.placed.spec.github.model_dump(), found


def test_a_default_fills_a_field_the_file_leaves_unwritten() -> None:
    rule = defaulted({"path": "github.description", "value": "Platform"})
    github, found = a_team(policy("p", team("devs"), rule))
    assert (github["description"], found) == ("Platform", [])


def test_a_written_value_stands_whatever_its_value_null_included() -> None:
    rule = defaulted({"path": "github.description", "value": "Platform"})
    assert a_team(policy("p", team("devs", description="Ours"), rule))[0]["description"] == "Ours"
    assert a_team(policy("p", team("devs", description=None), rule))[0]["description"] is None


def test_the_nearest_policy_fills_first_then_each_rule_in_file_order() -> None:
    outer = defaulted({"path": "github.description", "value": "outer"})
    inner_first = defaulted({"path": "github.description", "value": "first"})
    inner_second = defaulted(
        {"path": "github.description", "value": "second"},
        {"path": "github.privacy", "value": "secret"},
        rule=TEAMS | {"handle": "second"},
    )
    inner = policy("inner", team("devs"), inner_first, inner_second)
    github, found = a_team(policy("outer", inner, outer, DELEGATION))
    assert (github["description"], github["privacy"], found) == ("first", "secret", [])


def test_a_default_a_policy_above_doesnt_allow_is_an_error_and_fills_nothing() -> None:
    outer = TEAMS | {"writable": ["*", "!github.description"]}
    inner = policy("inner", team("devs"), defaulted({"path": "github.description", "value": "x"}))
    github, found = a_team(policy("outer", inner, outer, DELEGATION))
    assert github["description"] is None
    assert found == [
        (
            "spec.teams[0].spec.child.spec.child.spec.github.description",
            "team devs's github.description isn't filled with the default \"x\" from rule teams of"
            " policy inner, by acme: policy outer above it doesn't allow it",
        )
    ]


def test_a_default_on_a_path_its_own_policy_keeps_closed_is_a_fixed_value() -> None:
    fixed = defaulted(
        {"path": "github.privacy", "value": "closed"},
        rule=TEAMS | {"writable": ["*", "!github.privacy"]},
    )
    github, found = a_team(policy("p", team("devs"), fixed))
    assert (github["privacy"], found) == ("closed", [])
    github, found = a_team(policy("p", team("devs", privacy="secret"), fixed))
    assert github["privacy"] == "secret"  # as written: the finding holds its node
    assert found == [
        (
            f"{AT}.privacy",
            "team devs's github.privacy isn't writable here: policy p doesn't allow it",
        )
    ]


def test_a_default_never_fills_a_field_holding_objects() -> None:
    members: dict[str, Any] = {"kind": "member_source/list", "spec": {}}
    filled: list[tuple[str, Any]] = [("github.members", members), ("github.members.spec", {})]
    for path, value in filled:
        _, found = a_team(policy("p", team("devs"), defaulted({"path": path, "value": value})))
        [(at, summary)] = found
        assert at == f"{AT}.{path.removeprefix('github.')}"
        assert "a default never fills a field holding objects" in summary


def test_a_default_the_kind_refuses_is_the_defaults_error_and_fills_nothing() -> None:
    rule = defaulted(
        {"path": "github.privacy", "value": "secret"},
        {"path": "github.description", "value": "x"},
    )
    github, found = a_team(policy("p", team("devs", parent="Platform"), rule))
    assert (github["privacy"], github["description"]) == (None, None)
    [(_, summary)] = found
    assert summary.startswith("team devs isn't valid with the default")
    assert '"secret" from rule teams' in summary


def test_a_default_naming_a_field_the_kind_lacks_is_refused_naming_it() -> None:
    rule = defaulted({"path": "github.wiki", "value": False})
    _, [(at, summary)] = a_team(policy("p", team("devs"), rule))
    assert at == f"{AT}.wiki"
    assert "the default false from rule teams of policy p, by acme" in summary


def test_an_object_not_valid_as_written_is_filled_by_nothing() -> None:
    rule = defaulted({"path": "github.description", "value": "x"})
    org = organization(teams=[policy("p", team("devs", privacy="open"), rule)])
    found = build(org, catalogue=CATALOGUE, within=NodePath(), file_node=NodePath()).findings
    assert [f.code.value for f in found] == ["schema_invalid"]


def test_a_check_on_a_filled_value_runs_and_its_failure_names_the_default() -> None:
    rule = defaulted({"path": "github.privacy", "value": "secret"}) | {
        "validate": [{"path": "github.privacy", "const": "closed"}]
    }
    _, found = a_team(policy("p", team("devs"), rule))
    assert found == [
        (
            f"{AT}.privacy",
            "team devs's github.privacy fails rule teams of policy p, by acme; the value is the"
            ' default "secret" from rule teams of policy p, by acme',
        )
    ]


def test_a_default_creates_the_mappings_on_its_way() -> None:
    configs = {
        "handle": "configs",
        "match": {"kind": "repository_config"},
        "writable": ["*"],
        "defaults": [{"path": "github.topics", "value": ["platform"]}],
    }
    config = written("repository_config", "api")
    repo = written("repository", "api", github={"name": "api"}, config=policy("p", config, configs))
    org, found = read(organization(repositories=[repo]))
    [api] = [c.built for c in org.children]
    [built_config] = [c.built for c in api.children]
    assert (built_config.placed.spec.github.topics, found) == (("platform",), [])


def test_a_value_written_on_the_way_stops_a_default_under_it() -> None:
    rule = defaulted({"path": "github.description.text", "value": "x"})
    github, found = a_team(policy("p", team("devs", description="Ours"), rule))
    assert (github["description"], found) == ("Ours", [])


def test_the_nearest_policy_above_that_refuses_a_default_is_named() -> None:
    closed = TEAMS | {"writable": ["*", "!github.description"]}
    inner = policy("inner", team("devs"), defaulted({"path": "github.description", "value": "x"}))
    middle = policy("middle", inner, closed, DELEGATION)
    _, found = a_team(policy("outer", middle, closed, DELEGATION))
    assert [s for _, s in found if "isn't filled" in s] == [
        "team devs's github.description isn't filled with the default \"x\" from rule teams of"
        " policy inner, by acme: policy middle above it doesn't allow it"
    ]


def configured(written_github: dict[str, Any], *defaults: dict[str, Any]) -> tuple[Any, list[Any]]:
    """Repo api's config as it ends up, written with `written_github` below a policy's
    `defaults`, and what's found."""
    configs = {
        "handle": "configs",
        "match": {"kind": "repository_config"},
        "writable": ["*"],
        "defaults": list(defaults),
    }
    config = written("repository_config", "api", github=written_github)
    repo = written("repository", "api", github={"name": "api"}, config=policy("p", config, configs))
    org, found = read(organization(repositories=[repo]))
    [api] = [c.built for c in org.children]
    [built] = [c.built for c in api.children]
    return built.placed.spec.github, found


def test_a_written_list_or_mapping_is_never_merged_into() -> None:
    github, found = configured(
        {"topics": ["ours"]}, {"path": "github.topics", "value": ["platform"]}
    )
    assert (github.topics, found) == (("ours",), [])
    github, _ = configured({"topics": ["ours"]}, {"path": "github", "value": {"has_wiki": False}})
    assert github.has_wiki is None


def test_a_warning_only_a_default_causes_is_found() -> None:
    _, found = configured({}, {"path": "github.topics", "value": ["a", "a"]})
    assert [at for at, _ in found] == [
        "spec.repositories[0].spec.config.spec.child.spec.github.topics"
    ]


def test_a_refs_own_fields_are_never_filled() -> None:
    renderer: dict[str, Any] = {"kind": "renderer/none", "spec": {}}
    rule = {
        "handle": "refs",
        "match": {"kind": "ref/*"},
        "defaults": [{"path": "renderer", "value": renderer}],
    }
    wrapper = validate(policy("p", team("devs"), rule), catalogue=CATALOGUE, node=NodePath()).value
    spec: dict[str, object] = {"file": "devs.yaml"}
    ref = {"kind": "ref/file", "handle": "devs", "spec": spec}
    placed = validate(ref, catalogue=CATALOGUE, node=NodePath()).value
    assert wrapper is not None
    assert placed is not None

    def never(_: dict[str, object]) -> Outcome[Placed[Any] | None]:
        raise AssertionError("a ref is never validated again")

    chain = [Wrapping(Built(wrapper, NodePath()), 0)]
    assert bounds(chain, Written(placed, spec, never)) == Bounded(placed)


def test_a_default_with_brackets_fills_each_element_that_leaves_it_unwritten() -> None:
    kept = {"handle": "kept", "match": {"kind": "team"}, "deny": False}
    filling = {
        "handle": "policies",
        "match": {"kind": "policy"},
        "writable": ["*"],
        "defaults": [{"path": "rules[].deny", "value": True}],
    }
    inner = policy("inner", team("devs"), TEAMS, kept)
    _, found = read(organization(teams=[policy("outer", inner, TEAMS, filling)]))
    assert found == [  # rule teams is filled, and rule kept keeps what it writes
        (
            "spec.teams[0].spec.child.spec.child",
            "rule teams of policy inner, by acme, denies team devs",
        )
    ]


def test_a_default_on_each_element_its_policy_keeps_closed_is_a_fixed_value_for_each() -> None:
    def branch_rule_checks(*checks: dict[str, Any]) -> tuple[list[Any], list[str]]:
        github = {"name": "main", "patterns": ["main"], "status_checks": {"checks": list(checks)}}
        config = written(
            "repository_config",
            "api",
            github={"branches": [{"kind": "branch_rule", "spec": {"github": github}}]},
        )
        rules = [
            {"handle": "configs", "match": {"kind": "repository_config"}, "writable": ["*"]},
            {
                "handle": "ci",
                "match": {"kind": "branch_rule"},
                "writable": ["*", "!github.status_checks.checks[].app_id"],
                "defaults": [{"path": "github.status_checks.checks[].app_id", "value": 15368}],
            },
        ]
        repo = written(
            "repository", "api", github={"name": "api"}, config=policy("p", config, *rules)
        )
        org, found = read(organization(repositories=[repo]))
        [rule] = [c.built for c in org.children[0].built.children[0].built.children]
        checks_now = rule.placed.spec.github.status_checks.checks
        return [(c.context, c.app_id) for c in checks_now], [summary for _, summary in found]

    assert branch_rule_checks({"context": "ci/test"}, {"context": "lint"}) == (
        [("ci/test", 15368), ("lint", 15368)],
        [],
    )
    assert branch_rule_checks({"context": "ci/test"}, {"context": "lint", "app_id": 1})[1] == [
        "branch_rule main's github.status_checks.checks[].app_id isn't writable here: policy p"
        " doesn't allow it"
    ]


def test_a_default_with_brackets_fills_nothing_where_there_is_no_list() -> None:
    rule = defaulted({"path": "previously[].x", "value": 1})
    assert a_team(policy("p", team("devs"), rule))[1] == []


def test_a_default_steps_into_each_element_of_each_nested_list() -> None:
    named = TEAMS | {"validate": [{"path": "github.name", "glob": ["*"]}]}
    filling = {
        "handle": "policies",
        "match": {"kind": "policy"},
        "writable": ["*"],
        "defaults": [{"path": "rules[].validate[].const", "value": "ops"}],
    }
    inner = policy("inner", team("devs"), named)
    _, found = read(organization(teams=[policy("outer", inner, TEAMS, filling)]))
    assert [summary for _, summary in found] == [
        "team devs's github.name fails rule teams of policy inner, by acme"
    ]


def test_a_rules_defaults_fill_only_where_it_matches_the_object_as_written() -> None:
    closing = defaulted({"path": "github.privacy", "value": "closed"})
    closed: dict[str, Any] = {
        "handle": "closed",
        "match": {"kind": "team", "when": [{"path": "github.privacy", "const": "closed"}]},
        "defaults": [{"path": "github.description", "value": "Closed"}],
    }
    github, _ = a_team(policy("p", team("devs"), closing, closed))
    assert (github["privacy"], github["description"]) == ("closed", None)
    github, _ = a_team(policy("p", team("devs", privacy="closed"), closing, closed))
    assert github["description"] == "Closed"


def test_a_rules_when_met_by_its_kinds_default_lets_its_defaults_fill() -> None:
    private = {"path": "github.visibility", "const": "private"}
    configs = {
        "handle": "configs",
        "match": {"kind": "repository_config", "when": [private]},
        "writable": ["*"],
        "defaults": [{"path": "github.topics", "value": ["internal"]}],
    }
    config = written("repository_config", "api")
    repo = written("repository", "api", github={"name": "api"}, config=policy("p", config, configs))
    org, found = read(organization(repositories=[repo]))
    [api] = [c.built for c in org.children]
    [built] = [c.built for c in api.children]
    assert (built.placed.spec.github.topics, found) == (("internal",), [])


def test_a_policy_above_lets_a_default_fill_where_its_rule_matches_the_object_as_written() -> None:
    closed = [{"path": "github.privacy", "const": "closed"}]
    outer = {"handle": "closed", "match": {"kind": "team", "when": closed}, "writable": ["*"]}
    inner = defaulted({"path": "github.description", "value": "Ours"})

    def wrapped(**github: Any) -> dict[str, Any]:
        return policy("outer", policy("inner", team("devs", **github), inner), outer, DELEGATION)

    github, found = a_team(wrapped(privacy="closed"))
    assert (github["description"], found) == ("Ours", [])
    github, found = a_team(wrapped(privacy="secret"))
    assert github["description"] is None
    assert any("isn't filled with" in summary and "policy outer" in summary for _, summary in found)


def test_a_default_never_meets_the_when_of_the_policy_above_that_lets_it_fill() -> None:
    closed = [{"path": "github.privacy", "const": "closed"}]
    outer = {"handle": "closed", "match": {"kind": "team", "when": closed}, "writable": ["*"]}
    closing = defaulted({"path": "github.privacy", "value": "closed"})
    wrapped = policy("outer", policy("inner", team("devs"), closing), outer, DELEGATION)
    github, found = a_team(wrapped)
    assert github["privacy"] is None
    assert any(
        "github.privacy isn't filled with" in summary and "policy outer" in summary
        for _, summary in found
    )

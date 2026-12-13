"""Each object a holder holds has a handle of its own among those of its kind."""

from tests.support.trees import policy
from tests.support.walk import built_ok, written

from treepos.framework.handles_once import handles_once


def repo(handle: str, name: str) -> dict[str, object]:
    return written("repository", handle, github={"name": name})


def team(handle: str, name: str) -> dict[str, object]:
    return written("team", handle, github={"name": name})


def test_an_object_with_an_earlier_ones_handle_is_a_problem_at_its_handle() -> None:
    repos = [repo("a", "x"), repo("b", "y"), repo("a", "z")]
    config = built_ok(written("repository_config", "data", repositories=repos))
    [found] = handles_once(config)
    assert str(found.at) == "spec.repositories[2].handle"
    assert "repository a is declared twice here" in found.params["problem"]


def test_every_kind_is_held_to_it_teams_too() -> None:
    config = built_ok(written("repository_config", "data", teams=[team("a", "x"), team("a", "y")]))
    [found] = handles_once(config)
    assert str(found.at) == "spec.teams[1].handle"


def test_another_kinds_handle_is_no_clash() -> None:
    config = built_ok(
        written("repository_config", "data", repositories=[repo("a", "x")], teams=[team("a", "a")])
    )
    assert list(handles_once(config)) == []


def test_a_repeat_inside_a_pass_through_is_found_at_its_own_handle() -> None:
    wrapped = policy(
        "guard", team("a", "y"), {"handle": "teams", "match": {"kind": "team"}, "writable": ["*"]}
    )
    config = built_ok(written("repository_config", "data", teams=[team("a", "x"), wrapped]))
    [found] = handles_once(config)
    assert str(found.at) == "spec.teams[1].spec.child.handle"

"""Each object a holder holds of a kind has a handle of its own."""

from tests.support.walk import built_ok, written

from treepos.framework.handles_once import handles_once


def repo(handle: str, name: str) -> dict[str, object]:
    return written("repository", handle, github={"name": name})


def test_an_object_with_an_earlier_ones_handle_is_a_problem_at_its_handle() -> None:
    repos = [repo("a", "x"), repo("b", "y"), repo("a", "z")]
    config = built_ok(written("repository_config", "data", repositories=repos))
    [found] = handles_once(config, "repository")
    assert str(found.at) == "spec.repositories[2].handle"
    assert "repository a is declared twice here" in found.params["problem"]


def test_another_kinds_handle_is_no_concern_of_it() -> None:
    teams = [written("team", "a", github={"name": "a"})]
    config = built_ok(
        written("repository_config", "data", repositories=[repo("a", "x")], teams=teams)
    )
    assert list(handles_once(config, "repository")) == []

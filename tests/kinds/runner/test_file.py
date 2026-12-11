"""What the runner file holds: a runner, never wrapped."""

from tests.support.org import organization
from tests.support.runner import runner
from tests.support.walk import built, built_ok, written

from treepos.kinds.runner.file import file_problem


def test_a_runner_alone_is_what_the_runner_file_holds() -> None:
    assert file_problem(built_ok(runner(organization()))) is None


def test_a_kind_other_than_runner_isnt() -> None:
    problem = file_problem(built_ok(organization()))
    assert problem == "the runner file holds organization, not runner"


def test_a_runner_wrapped_in_a_policy_isnt_since_a_policy_wraps_its_top() -> None:
    wrapped, _ = built(written("policy", "around", child=runner(organization())))
    assert wrapped is not None
    assert file_problem(wrapped) == (
        "the runner file holds the runner, never a policy around it: wrap its top instead"
    )

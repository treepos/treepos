"""What the runner file holds: a runner."""

from tests.support.org import organization
from tests.support.runner import runner
from tests.support.trees import policy
from tests.support.walk import built_ok

from treepos.kinds.runner.file import file_problem


def test_a_runner_alone_is_what_the_runner_file_holds() -> None:
    assert file_problem(built_ok(runner(organization()))) is None


def test_a_kind_other_than_runner_isnt() -> None:
    problem = file_problem(built_ok(organization()))
    assert problem == "the runner file holds organization, not runner"


def test_a_runner_wrapped_in_a_policy_is() -> None:
    allows = {"handle": "all", "match": {"kind": "*"}, "writable": ["*"]}
    assert file_problem(built_ok(policy("around", runner(organization()), allows))) is None

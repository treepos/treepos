"""Which of a credential's keys signed in, as findings about the root."""

import pytest

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.paths import NodePath
from treepos.pipeline.sign_in.key_findings import key_findings
from treepos.ports.sign_in import Key

SECRET = "ghp_0123456789abcdef"  # shaped as a token is, to show it's never quoted


def key(number: int) -> Key:
    return Key(number, SECRET, f"key {number}'s variable KEY_{number}")


def test_the_first_key_signing_in_is_confirmed_where_a_run_was_given_more_than_one() -> None:
    assert key_findings(key(1), 2) == (
        Finding(Code.CREDENTIAL_KEY_SIGNED_IN, NodePath(), {"key": "key 1's variable KEY_1"}),
    )


@pytest.mark.parametrize("number", [2, 3])
def test_a_later_key_signing_in_says_the_keys_before_it_didnt_authenticate(number: int) -> None:
    assert key_findings(key(number), 3) == (
        Finding(
            Code.CREDENTIAL_KEY_UNAUTHENTICATED,
            NodePath(),
            {"key": f"key {number}'s variable KEY_{number}"},
        ),
    )


def test_a_run_given_one_key_has_nothing_to_say_of_which_signed_in() -> None:
    assert key_findings(key(1), 1) == ()


def test_signing_in_with_no_key_has_nothing_to_say() -> None:
    assert key_findings(None, 2) == ()


@pytest.mark.parametrize("number", [1, 2])
def test_a_finding_names_where_the_key_was_read_never_the_key(number: int) -> None:
    (found,) = key_findings(key(number), 2)
    assert SECRET not in found.summary
    assert f"key {number}'s variable KEY_{number}" in found.summary

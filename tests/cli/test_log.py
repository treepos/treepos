"""The text log: one line per finding of a result on stderr: its level, code and node, and where it
was."""

from typing import Any

import pytest

from treepos.cli.log import line, log
from treepos.core.codes import Code
from treepos.core.files import Checkout, Commit, FileAt
from treepos.core.findings import Finding
from treepos.core.paths import FieldPath, NodePath
from treepos.pipeline.result.header import header

ORG = FileAt("acme-runner", Checkout(), ".treepos/org.yaml")
SHA = "0123456789abcdef0123456789abcdef01234567"


def result(*findings: Finding) -> dict[str, Any]:
    return header("plan", findings, preview=())


def line_of(finding: Finding) -> str:
    return line(result(finding)["findings"][0])


def test_a_finding_in_a_file_says_where_and_which_field() -> None:
    finding = Finding(
        Code.UNKNOWN_FIELD,
        NodePath(("acme",)),
        {"kind": "team"},
        FieldPath(("spec", "colour")),
        ORG,
        9,
    )
    assert line_of(finding) == (
        "error unknown_field acme: isn't a field of team"
        " (acme-runner@local:.treepos/org.yaml:9, spec.colour)"
    )


def test_a_file_at_a_commit_is_named_by_its_whole_sha() -> None:
    at = FileAt("acme/config", Commit(SHA), "teams/qa.yaml")
    finding = Finding(Code.UNKNOWN_FIELD, NodePath(("acme",)), {"kind": "team"}, file=at)
    assert line_of(finding).endswith(f"(acme/config@{SHA}:teams/qa.yaml)")


def test_a_finding_about_the_root_says_so() -> None:
    finding = Finding(Code.NODE_HELD, NodePath(), {"codes": "render_error"})
    assert line_of(finding).startswith("warning node_held (root): held with everything below it")


def test_each_finding_is_a_line_on_stderr_and_nothing_goes_to_stdout(
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = Finding(Code.NODE_HELD, NodePath(), {"codes": "render_error"})
    log(result(root, root))
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("", f"{line_of(root)}\n{line_of(root)}\n")


def test_a_finding_a_command_line_option_answers_says_which() -> None:
    unnamed = line_of(Finding(Code.RUNNER_REPO_UNNAMED, NodePath(("acme",))))
    assert unnamed.endswith(": name one with --runner-repo-id")


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        (
            Code.CREDENTIAL_KEY_SIGNED_IN,
            "info credential_key_signed_in (root): the run signed in with key 2's variable"
            " TREEPOS_TOKEN",
        ),
        (
            Code.CREDENTIAL_KEY_UNAUTHENTICATED,
            "warning credential_key_unauthenticated (root): the run signed in with key 2's variable"
            " TREEPOS_TOKEN, as the keys before it didn't authenticate",
        ),
    ],
)
def test_the_key_a_run_signed_in_with_is_logged_by_where_it_was_read(
    code: Code, expected: str
) -> None:
    assert line_of(Finding(code, NodePath(), {"key": "key 2's variable TREEPOS_TOKEN"})) == expected

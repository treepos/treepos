"""The text log: one line per finding on stderr: its level, code and node, and where it was."""

import pytest

from treepos.cli.log import line, log
from treepos.core.codes import Code
from treepos.core.files import Checkout, FileAt
from treepos.core.findings import Finding
from treepos.core.paths import FieldPath, NodePath

ORG = FileAt("acme-runner", Checkout(), ".treepos/org.yaml")


def test_a_finding_in_a_file_says_where_and_which_field() -> None:
    finding = Finding(
        Code.UNKNOWN_FIELD,
        NodePath(("acme",)),
        {"kind": "team"},
        FieldPath(("spec", "colour")),
        ORG,
        9,
    )
    assert line(finding) == (
        "error unknown_field acme: isn't a field of team"
        " (acme-runner@local:.treepos/org.yaml:9, spec.colour)"
    )


def test_a_finding_about_the_root_says_so() -> None:
    finding = Finding(Code.NODE_HELD, NodePath(), {"codes": "render_error"})
    assert line(finding).startswith("warning node_held (root): held with everything below it")


def test_each_finding_is_a_line_on_stderr_and_nothing_goes_to_stdout(
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = Finding(Code.NODE_HELD, NodePath(), {"codes": "render_error"})
    log([root, root])
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("", f"{line(root)}\n{line(root)}\n")


def test_a_finding_a_command_line_option_answers_says_which() -> None:
    unnamed = line(Finding(Code.RUNNER_REPO_UNNAMED, NodePath(("acme",))))
    assert unnamed.endswith(": name one with --runner-repo-id")

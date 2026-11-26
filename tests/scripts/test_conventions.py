"""The repo's commit-message and branch-name conventions (docs/contributing/git.md)."""

from __future__ import annotations

import pytest

import conventions as c


class TestCommitHeader:
    @pytest.mark.parametrize(
        "message",
        [
            "feat: add the none renderer",
            "fix(engine): hold a node whose ref can't be read",
            "feat(model)!: rename the bounds field",
            "docs: explain bounds files",
            "test(policy): cover the worked example",
            "chore: bump ruff",
            "feat: subject\n\nA body explaining why.\n\nRefs: #12",
        ],
    )
    def test_accepts_conventional_headers(self, message: str) -> None:
        assert c.check_commit_message(message) == []

    @pytest.mark.parametrize(
        ("message", "problem"),
        [
            ("add the none renderer", "type"),
            ("feature: add the none renderer", "type"),
            ("Feat: add it", "type"),
            ("feat:add it", "type"),
            ("feat: ", "description"),
            ("feat(Engine): add it", "scope"),
            ("feat: " + "x" * 80, "72"),
            ("feat: subject\nno blank line before the body", "blank line"),
            ("feat: ends with a period.", "period"),
        ],
    )
    def test_rejects_with_a_reason(self, message: str, problem: str) -> None:
        problems = c.check_commit_message(message)
        assert problems, f"{message!r} should be refused"
        assert any(problem in p for p in problems), problems

    def test_ignores_git_comment_lines(self) -> None:
        message = "feat: add it\n# Please enter the commit message\n# Lines starting with '#'"
        assert c.check_commit_message(message) == []

    @pytest.mark.parametrize(
        "message",
        ['Merge branch "feat/x"', 'Revert "feat: add it"', "fixup! feat: add it"],
    )
    def test_allows_messages_git_writes_itself(self, message: str) -> None:
        assert c.check_commit_message(message) == []

    def test_strict_refuses_fixups(self) -> None:
        assert c.check_commit_message("fixup! feat: add it", strict=True)


class TestBranchName:
    @pytest.mark.parametrize(
        "name",
        ["main", "feat/m0-offline-build", "feat/m0/assembler", "fix/ref-cycle", "release/0.1.0"],
    )
    def test_accepts(self, name: str) -> None:
        assert c.check_branch_name(name) == []

    @pytest.mark.parametrize(
        "name",
        ["master", "feature/x", "feat/", "feat/Has-Caps", "feat/under_score", "wip", "feat/a--b"],
    )
    def test_rejects(self, name: str) -> None:
        assert c.check_branch_name(name)


def test_one_list_of_types_serves_both() -> None:
    for kind in c.TYPES:
        assert c.check_commit_message(f"{kind}: do a thing") == []
        assert c.check_branch_name(f"{kind}/do-a-thing") == []

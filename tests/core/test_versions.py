"""Declared versions, and which line of a kind reads one."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from treepos.core.versions import Line, SemVer, VersionError, accepted, line_for


class TestSemVer:
    def test_a_version_is_a_major_minor_patch_string(self) -> None:
        version = SemVer.parse("0.12.3")
        assert (version.major, version.minor, version.patch) == (0, 12, 3)
        assert version.line == Line(0, 12)
        assert str(version) == "0.12.3"

    @pytest.mark.parametrize("value", [1.0, 1, None, "1.0", "1.0.0.0", "01.0.0", "v1.0.0", ""])
    def test_anything_else_is_refused_with_the_format(self, value: object) -> None:
        with pytest.raises(VersionError, match=r"version must be MAJOR\.MINOR\.PATCH"):
            SemVer.parse(value)


class TestLine:
    def test_a_line_is_major_minor(self) -> None:
        assert Line.parse("1.12") == Line(1, 12)
        assert str(Line(0, 1)) == "0.1"

    @pytest.mark.parametrize("text", ["1", "1.0.0", "0.x", "01.1"])
    def test_anything_else_is_refused(self, text: str) -> None:
        with pytest.raises(VersionError, match=r"MAJOR\.MINOR"):
            Line.parse(text)


class TestLineFor:
    LINES = (Line(0, 1), Line(0, 2))

    def test_a_file_is_read_by_the_line_it_names_whatever_its_patch(self) -> None:
        assert line_for(SemVer.parse("0.2.7"), self.LINES) == Line(0, 2)

    @pytest.mark.parametrize("version", ["0.3.0", "1.0.0"])
    def test_a_newer_line_names_the_schema_the_file_needs(self, version: str) -> None:
        line = SemVer.parse(version).line
        with pytest.raises(VersionError, match=rf"this file needs schema {line}"):
            line_for(SemVer.parse(version), self.LINES)

    def test_an_older_line_names_the_lines_this_engine_reads(self) -> None:
        with pytest.raises(VersionError, match=r"schema 0\.1 isn't one .* it reads 0\.2, 1\.0"):
            line_for(SemVer.parse("0.1.0"), (Line(1, 0), Line(0, 2)))


class TestAccepted:
    def test_while_major_is_zero_only_a_listed_line_is_accepted(self) -> None:
        listed = (Line(0, 1), Line(0, 3))
        assert [accepted(Line(0, m), listed) for m in range(5)] == [False, True, False, True, False]

    def test_after_one_a_listed_line_accepts_the_rest_of_its_major(self) -> None:
        listed = (Line(1, 2),)
        assert [accepted(line, listed) for line in (Line(1, 1), Line(1, 2), Line(1, 9))] == [
            False,
            True,
            True,
        ]
        assert not accepted(Line(2, 0), listed)


@given(st.integers(0, 10**6), st.integers(0, 10**6), st.integers(0, 10**6))
def test_a_version_reads_back_as_it_was_written(major: int, minor: int, patch: int) -> None:
    text = f"{major}.{minor}.{patch}"
    assert str(SemVer.parse(text)) == text
    assert str(SemVer.parse(text).line) == f"{major}.{minor}"

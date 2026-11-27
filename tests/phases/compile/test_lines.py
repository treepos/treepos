"""Which line of a rendered file a field is on."""

from treepos.core.paths import FieldPath
from treepos.phases.compile.lines import line_of

LINES = {"": 1, "/spec": 3, "/spec/name": 4}


def test_a_field_is_on_the_line_its_value_was_written() -> None:
    assert line_of(FieldPath(("spec", "name")), LINES) == 4


def test_a_field_with_no_line_of_its_own_is_on_its_nearest_written_parents() -> None:
    assert line_of(FieldPath(("spec", "size")), LINES) == 3  # say, a required field left out


def test_the_file_itself_is_on_its_first_value() -> None:
    assert line_of(FieldPath(), LINES) == 1
    assert line_of(FieldPath(("x",)), {}) is None

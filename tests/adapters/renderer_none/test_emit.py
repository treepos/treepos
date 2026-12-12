"""Writing a JSON object as strict YAML 1.2 that the none renderer reads back as it was."""

from hypothesis import given
from hypothesis import strategies as st

from treepos.adapters.renderer_none.emit import emit
from treepos.adapters.renderer_none.parse import parse
from treepos.core.json import JSON

LEAVES = (
    st.none()
    | st.booleans()
    | st.integers()
    | st.floats(allow_nan=False, allow_infinity=False)
    | st.text()
)
VALUES = st.recursive(
    LEAVES,
    lambda inner: st.lists(inner, max_size=4) | st.dictionaries(st.text(), inner, max_size=4),
    max_leaves=20,
)


@given(st.dictionaries(st.text(), VALUES, max_size=5))
def test_any_json_object_reads_back_as_it_was_written(value: dict[str, JSON]) -> None:
    assert parse(emit(value), file="x.yaml").value == value


def test_each_mapping_is_a_block_and_each_key_sequence_item_and_leaf_is_json() -> None:
    value: dict[str, JSON] = {"orgs": {"acme": {"plan": "team", "teams": [{"name": "a: b"}]}}}
    assert emit(value) == (
        '"orgs":\n  "acme":\n    "plan": "team"\n    "teams":\n      - {"name": "a: b"}\n'
    )


def test_a_character_yaml_would_read_otherwise_is_escaped() -> None:
    name = f"a{chr(0x2028)}b{chr(0x85)}c"
    assert emit({"name": name}) == '"name": "a\\u2028b\\u0085c"\n'


def test_an_empty_object_is_written_as_one() -> None:
    assert parse(emit({}), file="x.yaml").value == {}

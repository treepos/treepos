"""Each mark property's definition: one per property, set only by org actors."""

from treepos.github.mark_properties.definitions import DEFINITIONS
from treepos.github.repository.marks import PROPERTIES


def test_every_mark_property_has_one_definition_set_only_by_org_actors() -> None:
    assert [d.name for d in DEFINITIONS] == list(PROPERTIES)
    assert {d.values_editable_by for d in DEFINITIONS} == {"org_actors"}
    assert not any(d.required or d.default_value for d in DEFINITIONS)

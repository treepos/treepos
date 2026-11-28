"""The mark properties' definition as the plan format writes it: in the org, none defined yet."""

from treepos.framework.described import Described
from treepos.github.mark_properties.operations import MarkPropertiesOperation
from treepos.github.mark_properties.type_name import TYPE_NAME


def describe(operation: MarkPropertiesOperation, org: str) -> Described:
    return Described("define", {"kind": TYPE_NAME, "org": org}, {"absent": True}, {})

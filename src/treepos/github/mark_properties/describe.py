"""The mark properties' definition as the plan format writes it: in the org, none defined yet,
and each definition it makes."""

from dataclasses import asdict

from treepos.core.json import JSON
from treepos.framework.described import Described
from treepos.github.mark_properties.operations import MarkPropertiesOperation
from treepos.github.type_names import MARK_PROPERTIES as TYPE_NAME


def describe(operation: MarkPropertiesOperation, org: str) -> Described:
    defined: list[JSON] = [
        {
            **asdict(each),
            "allowed_values": None if each.allowed_values is None else list(each.allowed_values),
        }
        for each in operation.definitions
    ]
    return Described(
        "define", {"kind": TYPE_NAME, "org": org}, {"absent": True}, {"definitions": defined}
    )

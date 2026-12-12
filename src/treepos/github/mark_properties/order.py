"""How the mark properties' definition is ordered: before any operation that writes a mark,
which needs the key `("mark_properties", "treepos")`."""

from treepos.framework.object_type import Key
from treepos.github.mark_properties.model import ADDRESS
from treepos.github.mark_properties.operations import MarkPropertiesOperation
from treepos.github.type_names import MARK_PROPERTIES as TYPE_NAME

DEFINED: Key = (TYPE_NAME, ADDRESS)  # what an operation writing a mark needs


def provides(operation: MarkPropertiesOperation) -> tuple[Key, ...]:
    return (DEFINED,)

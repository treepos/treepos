"""The mark properties as an object type: one set per org, defined once and never removed."""

from treepos.framework.object_type import ObjectType
from treepos.github.mark_properties.as_read import as_read
from treepos.github.mark_properties.describe import describe
from treepos.github.mark_properties.diff import diff, remove
from treepos.github.mark_properties.model import ADDRESS, MarkProperties
from treepos.github.mark_properties.operations import MarkPropertiesOperation
from treepos.github.mark_properties.order import provides
from treepos.github.mark_properties.precondition import unmet
from treepos.github.mark_properties.read_back import read_back
from treepos.github.type_names import MARK_PROPERTIES as TYPE_NAME

MARK_PROPERTIES_TYPE = ObjectType[MarkProperties, MarkPropertiesOperation](
    name=TYPE_NAME,
    address=lambda _: ADDRESS,
    diff=diff,
    remove=remove,
    describe=describe,
    read_back=read_back,
    as_read=as_read,
    unmet=unmet,
    provides=provides,
)

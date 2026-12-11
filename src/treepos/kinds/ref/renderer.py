"""The renderer a ref names to read its file, which every ref may name."""

from treepos.core.paths import FieldPath
from treepos.framework.built import Built

_RENDERER = FieldPath(("renderer",))


def named_renderer(ref: Built) -> str | None:
    """The renderer kind `ref` names, if it names one."""
    named = ref.child(_RENDERER)
    return None if named is None else named.placed.definition.name

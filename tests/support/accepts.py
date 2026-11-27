"""What a test's version accepts, written by kind when every field holding one accepts the same."""

from treepos.framework.holds import holding_fields
from treepos.framework.spec import Spec


def accepting(spec: type[Spec], **lines: tuple[str, ...]) -> dict[str, dict[str, tuple[str, ...]]]:
    """`accepts` for `spec`: in each field holding objects, `lines` of each kind it holds."""
    return {
        path: {kind: lines[kind] for kind in holds.kinds}
        for path, holds in holding_fields(spec).items()
    }

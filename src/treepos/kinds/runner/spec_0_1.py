"""`runner` 0.1: the tree's ID, its identity, which every mark names; the top object, in place or
through a ref to its file in the runner repo; and the
credential the runner signs in with, optional for now where the design requires it.

The runner is no node: its top object is the tree's first, and an `organization` until the
`enterprise` and `instance` kinds are built. Its other settings arrive with what
they set, and until then each is refused as an unknown field, never ignored: `provider` with its
kind, `renderers` once there's a renderer other than `none`, `ref_depth`
once the walk's cap is the runner's, and `checks`, `escalation_live` and `unmanaged` with the
findings and fields they adjust.
"""

from typing import Annotated

from treepos.framework.holds import Held, Holds
from treepos.framework.spec import Spec
from treepos.framework.tree_id import TreeId


class RunnerSpec0_1(Spec):
    tree: TreeId  # the tree's identity, which every mark names: written once
    top: Annotated[Held, Holds("organization")]
    # The tree's one credential, which does every read and makes every change. Optional until a
    # run signs in only through it: a raw token or a live-state file reads without it.
    credential: Annotated[Held | None, Holds("credential")] = None

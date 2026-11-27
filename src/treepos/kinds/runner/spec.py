"""`runner` 0.1: the top object, read through a ref to its file in the runner repo.

The runner is no node: its top object is the tree's first, and an `organization` until the
`enterprise` and `instance` kinds are built. Its other settings arrive with what
they set, and until then each is refused as an unknown field, never ignored: `provider` and
`credential` with their kinds, `renderers` once there's a renderer other than `none`, `ref_depth`
once the walk's cap is the runner's, and `checks`, `escalation_live` and `unmanaged` with the
findings and fields they adjust.
"""

from typing import Annotated

from treepos.framework.holds import Held, Holds
from treepos.framework.spec import Spec


class RunnerSpec(Spec):
    top: Annotated[Held, Holds("organization")]

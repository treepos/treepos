"""What every ref has, in the contract's 0.1: the renderer that reads its file."""

from typing import Annotated

from treepos.framework.holds import Held, Holds
from treepos.framework.spec import Spec


class RefSpec0_1(Spec):
    renderer: Annotated[Held | None, Holds("renderer")] = None  # the runner's default if left out

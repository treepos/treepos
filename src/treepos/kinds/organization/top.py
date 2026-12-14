"""What a top file holds: an organization, until the `enterprise` and `instance` kinds are built."""

from treepos.framework.built import Built
from treepos.framework.holds import Holds

TOP = Holds("organization")  # what a top file holds, written in it or brought in by a ref


def top_problem(top: Built) -> str | None:
    """What's wrong with `top`, the object a top file holds, if it isn't a kind `TOP` holds."""
    name = top.placed.definition.name
    if name not in TOP.kinds:
        return f"the top file holds {name}, not {' or '.join(TOP.kinds)}"
    return None

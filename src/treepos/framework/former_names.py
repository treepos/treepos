"""Former names: the names under which a live object is renamed to its name now. None is its name
now, and each is written once, names being the same where `key` makes them so, as the object type
compares them."""

from collections.abc import Callable, Iterable

from treepos.framework.sets import written_twice


def check_former_names(name: str, previously: Iterable[str], key: Callable[[str], str]) -> None:
    """A `ValueError` if a name in `previously` is `name`, or is written twice, by `key`."""
    seen = {key(name): name}
    for former in previously:
        if (earlier := seen.get(key(former))) == name:
            raise ValueError(f"{former!r} is its name now, so it isn't a former one")
        if earlier is not None:
            raise written_twice(former, f"it's the same name as {earlier!r}")
        seen[key(former)] = former

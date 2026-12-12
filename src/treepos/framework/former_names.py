"""Former names: the names under which a live object is renamed to its name now, as addresses.

Each is the address `key` makes of it, as the object type compares names, held once; one that's the
name now is no former name, so it's dropped.
"""

from collections.abc import Callable, Iterable


def former(name: str, previously: Iterable[str], key: Callable[[str], str]) -> tuple[str, ...]:
    """The addresses of `previously`, each once, in the order written, but for `name`'s."""
    now = key(name)
    return tuple(dict.fromkeys(a for a in map(key, previously) if a != now))

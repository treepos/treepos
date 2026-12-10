"""Reading GitHub's JSON answers: a field of an object, whatever it holds, and a value only where
GitHub gave one of the kind asked for."""

from typing import cast

from treepos.adapters.github_api.api.errors import ApiError


def id_of(answer: object) -> object:
    """The `id` of a JSON object GitHub answered with, whatever it holds."""
    return field(answer, "id")


def object_of(answer: object, what: str) -> dict[str, object]:
    """`answer`, a JSON object GitHub answered with, or an `ApiError` saying `what` isn't one."""
    if not isinstance(answer, dict):
        raise ApiError(f"{what} isn't an object")
    return cast(dict[str, object], answer)


def field(answer: object, name: str) -> object:
    """A field of a JSON object GitHub answered with, whatever it holds."""
    return cast(dict[str, object], answer).get(name) if isinstance(answer, dict) else None


def strings(values: object) -> tuple[str, ...] | None:
    if not isinstance(values, list):
        return None
    return tuple(str(each) for each in cast(list[object], values))


def given[T](value: object, kind: type[T]) -> T | None:
    """`value` where GitHub gave one of `kind`, or none: never a default in its place."""
    return value if isinstance(value, kind) else None

"""Where something is: a node in the tree, and a field within an object."""

from dataclasses import dataclass


@dataclass(frozen=True)
class NodePath:
    """A node's handles from the top object down: `acme/platform/platform-data`."""

    handles: tuple[str, ...] = ()

    def child(self, handle: str) -> NodePath:
        return NodePath((*self.handles, handle))

    def __str__(self) -> str:
        return "/".join(self.handles)


@dataclass(frozen=True)
class FieldPath:
    """A field within an object: `spec.github.name`, or `spec.repositories[0]` in a list."""

    parts: tuple[str | int, ...] = ()

    def __truediv__(self, inner: FieldPath) -> FieldPath:
        return FieldPath((*self.parts, *inner.parts))

    def __str__(self) -> str:
        text = ""
        for part in self.parts:
            text += f"[{part}]" if isinstance(part, int) else f".{part}" if text else part
        return text

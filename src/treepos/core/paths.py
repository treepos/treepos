"""Where something is: a node in the tree, and a field within an object."""

from dataclasses import dataclass


@dataclass(frozen=True)
class NodePath:
    """A node's handles from the top object down: `acme/platform/platform-data`."""

    handles: tuple[str, ...] = ()

    def child(self, handle: str) -> NodePath:
        return NodePath((*self.handles, handle))

    def is_above(self, other: NodePath) -> bool:
        """Whether `other` is somewhere below this node."""
        depth = len(self.handles)
        return depth < len(other.handles) and other.handles[:depth] == self.handles

    def __str__(self) -> str:
        return "/".join(self.handles)


@dataclass(frozen=True)
class FieldPath:
    """A field within an object: `spec.github.name`, or `spec.repositories[0]` in a list."""

    parts: tuple[str | int, ...] = ()

    def __truediv__(self, inner: FieldPath) -> FieldPath:
        return FieldPath((*self.parts, *inner.parts))

    @property
    def parent(self) -> FieldPath | None:
        return FieldPath(self.parts[:-1]) if self.parts else None

    @property
    def pointer(self) -> str:
        """As a JSON Pointer, the key a renderer records each value's line by."""
        return "".join(f"/{pointer_token(str(part))}" for part in self.parts)

    def __str__(self) -> str:
        text = ""
        for part in self.parts:
            text += f"[{part}]" if isinstance(part, int) else f".{part}" if text else part
        return text


def pointer_token(key: str) -> str:
    """A key as one token of a JSON Pointer."""
    return key.replace("~", "~0").replace("/", "~1")

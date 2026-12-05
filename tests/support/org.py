"""An organization object as a test writes it, with what it needs and nothing else: `acme`, with
`will` its one owner and break-glass owner. A test passes what it's about, which is added, or in
`github`, merged over the org's own GitHub settings."""

from collections.abc import Mapping
from typing import Any

from tests.support.walk import written


def organization(
    handle: str = "acme", *, github: Mapping[str, Any] | None = None, **spec: Any
) -> dict[str, Any]:
    """A written `organization`: `acme`, owned by `will`, with `github` over its GitHub settings
    and `spec` over the rest."""
    settings = {"login": "acme", "owners": ["will"]} | dict(github or {})
    return written("organization", handle, **({"github": settings, "break_glass": ["will"]} | spec))

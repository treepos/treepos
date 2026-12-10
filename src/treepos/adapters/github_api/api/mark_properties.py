"""The org's custom property definitions, as GitHub's REST API reads and defines them."""

from typing import Protocol

from treepos.github.mark_properties.definitions import Definition


class MarkPropertiesApi(Protocol):
    def property_definitions(self, org: str) -> list[Definition]: ...

    def define_properties(self, org: str, definitions: tuple[Definition, ...]) -> None: ...

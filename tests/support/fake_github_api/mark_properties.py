"""The fake of GitHub's custom property definitions endpoints.

It owns a custom property's definition as the org holds it, which the in-memory GitHub, defining
the names only, doesn't keep: defining sets each definition sent, and only those, as GitHub's call
creates or updates each, so an adapter sending the wrong ones is read back as defined otherwise. A
property the in-memory GitHub was given by name reads as treepos defines it, and one defined by
hand as a test says (`defined_as`).
"""

from tests.support.fake_github_api.shared import SharedFake
from treepos.github.mark_properties.definitions import DEFINITIONS, Definition


class FakeMarkPropertiesApi:
    def __init__(self, shared: SharedFake) -> None:
        self.shared = shared
        self._definitions = dict[tuple[str, str], Definition]()

    def defined_as(self, org: str, definition: Definition) -> None:
        """The org defines the custom property with this definition, as someone may have changed
        it by hand."""
        self.shared.github.properties(org).add(definition.name)
        self._definitions[(org, definition.name)] = definition

    def property_definitions(self, org: str) -> list[Definition]:
        self.shared.call("property_definitions", org)
        self.shared.known(org)
        ours = {d.name: d for d in DEFINITIONS}
        return [
            self._definitions.get((org, name)) or ours.get(name) or Definition(name, "string")
            for name in sorted(self.shared.github.properties(org))
        ]

    def define_properties(self, org: str, definitions: tuple[Definition, ...]) -> None:
        self.shared.call_writing("define_properties", org, definitions)
        self.shared.known(org)
        for definition in definitions:  # as GitHub's call creates or updates each, and no other
            self.shared.github.properties(org).add(definition.name)
            self._definitions[(org, definition.name)] = definition

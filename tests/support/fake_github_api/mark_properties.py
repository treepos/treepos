"""The fake of GitHub's custom property definitions endpoints.

It owns nothing the in-memory GitHub doesn't hold: it lists the definitions the org holds, and
defines them through the in-memory GitHub's writer, which keeps GitHub's rules. That sets each
definition sent, and only those, so an adapter sending the wrong ones is read back as defined
otherwise.
"""

from tests.support.fake_github_api.shared import SharedFake
from treepos.adapters.memory_github.mark_properties import MarkPropertiesWriter
from treepos.github.mark_properties.model import Definition
from treepos.github.mark_properties.operations import DefineMarkProperties


class FakeMarkPropertiesApi:
    def __init__(self, shared: SharedFake) -> None:
        self.shared = shared

    def property_definitions(self, org: str) -> list[Definition]:
        self.shared.call("property_definitions", org)
        self.shared.known(org)
        return sorted(self.shared.github.properties(org).values(), key=lambda d: d.name)

    def define_properties(self, org: str, definitions: tuple[Definition, ...]) -> None:
        self.shared.call_writing("define_properties", org, definitions)
        self.shared.known(org)
        writer = MarkPropertiesWriter(self.shared.github)
        self.shared.write(lambda: writer.run(org, DefineMarkProperties(definitions)))

"""The fake of GitHub's custom property definitions endpoints.

It owns nothing the in-memory GitHub doesn't hold: it lists the definitions the org holds, and
defining sets each definition sent, and only those, as GitHub's call creates or updates each, so
an adapter sending the wrong ones is read back as defined otherwise.
"""

from tests.support.fake_github_api.shared import SharedFake
from treepos.github.mark_properties.model import Definition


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
        self.shared.github.properties(org).update({d.name: d for d in definitions})

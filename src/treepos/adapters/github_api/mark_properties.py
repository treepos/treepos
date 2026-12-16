"""An org's mark properties over GitHub's API: the definitions it lists, as GitHub shows them, and
defining those an operation carries. Defining is one call; one GitHub refuses is a `WriteRefused`.
"""

from collections.abc import Mapping

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.mark_properties import MarkPropertiesApi
from treepos.github.mark_properties.model import ADDRESS, MarkProperties
from treepos.github.mark_properties.operations import MarkPropertiesOperation
from treepos.ports.github import ReadError, WriteRefused


class MarkPropertiesReader:
    def __init__(self, api: MarkPropertiesApi) -> None:
        self._api = api

    def read(self, org: str) -> Mapping[str, MarkProperties]:
        try:
            listed = self._api.property_definitions(org)
        except ApiError as error:
            raise ReadError(f"{org}'s custom properties can't be read: {error}") from error
        return {ADDRESS: MarkProperties(tuple(listed))}


class MarkPropertiesWriter:
    def __init__(self, api: MarkPropertiesApi) -> None:
        self._api = api

    def run(self, org: str, operation: MarkPropertiesOperation) -> None:
        try:
            self._api.define_properties(org, operation.definitions)
        except ApiError as error:
            raise WriteRefused(f"{org}'s mark properties: {error}") from error

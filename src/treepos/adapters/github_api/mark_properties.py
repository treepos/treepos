"""treepos's mark properties over GitHub's API: their definitions read, and defined.

Those an org defines are read as `github/mark_properties/as_read.py` says, and a set changed by
hand is a `ReadError`. Defining them is one call; one GitHub refuses is a `WriteRefused`.
"""

from collections.abc import Mapping

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.mark_properties import MarkPropertiesApi
from treepos.github.mark_properties.as_read import ChangedByHand, as_read
from treepos.github.mark_properties.definitions import DEFINITIONS
from treepos.github.mark_properties.model import MarkProperties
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
        try:
            return as_read(listed)
        except ChangedByHand as error:
            raise ReadError(f"{org}'s {error}") from error


class MarkPropertiesWriter:
    def __init__(self, api: MarkPropertiesApi) -> None:
        self._api = api

    def run(self, org: str, operation: MarkPropertiesOperation) -> None:
        try:
            self._api.define_properties(org, DEFINITIONS)
        except ApiError as error:
            raise WriteRefused(f"{org}'s mark properties: {error}") from error

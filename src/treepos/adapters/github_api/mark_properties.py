"""treepos's mark properties over GitHub's API: their definitions read, and defined.

The marks are input, and input that can't be read is never read as empty (I6): the org defining
none of them reads as none, and all of them, as `DEFINITIONS` says, as the set; one missing, or
defined otherwise, was changed by hand, which is a `ReadError`. Defining them is one call; one
GitHub refuses is a `WriteRefused`.
"""

from collections.abc import Mapping

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.mark_properties import MarkPropertiesApi
from treepos.github.mark_properties.definitions import DEFINITIONS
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
        defined = {each.name: each for each in listed}
        ours = [d for d in DEFINITIONS if d.name in defined]
        if not ours:
            return {}
        changed = [d.name for d in DEFINITIONS if defined.get(d.name) != d]
        if changed:
            raise ReadError(
                f"{org}'s mark properties {', '.join(changed)} are missing or defined otherwise"
            )
        return {ADDRESS: MarkProperties()}


class MarkPropertiesWriter:
    def __init__(self, api: MarkPropertiesApi) -> None:
        self._api = api

    def run(self, org: str, operation: MarkPropertiesOperation) -> None:
        try:
            self._api.define_properties(org, DEFINITIONS)
        except ApiError as error:
            raise WriteRefused(f"{org}'s mark properties: {error}") from error

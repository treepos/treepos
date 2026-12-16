"""A live ruleset once the plan's renames have run: GitHub keeps it in its repo by ID."""

from dataclasses import replace

from treepos.framework.object_type import Renames
from treepos.github.repository.address import at
from treepos.github.ruleset.model import Ruleset
from treepos.github.type_names import REPOSITORY


def follow(live: Ruleset, renames: Renames) -> Ruleset:
    """`live`, in its repo's new name if the plan renames the repo."""
    repos = renames.get(REPOSITORY, {})
    return replace(live, repo=repos[at(live.repo)]) if at(live.repo) in repos else live

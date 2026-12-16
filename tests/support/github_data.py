"""GitHub's data as the client protocol gives it, built from what a test is about: a team or a repo
by its name, as GitHub would list it with nothing else said, and `over` the fields it's about; and
the custom properties an org defines by their names."""

from typing import Any

from treepos.adapters.github_api.api.repos import RepoData
from treepos.adapters.github_api.api.teams import TeamData
from treepos.github.mark_properties.model import Definition

SHA = "3f9c2e1a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e"
"""A commit's SHA, 40 hex digits as GitHub gives one."""


def team_data(slug: str, **over: Any) -> TeamData:
    """A team GitHub lists: closed, with no parent or description, named and slugged `slug`, and
    numbered 1, unless `over` says other (a field of `TeamData`)."""
    fields: dict[str, Any] = {
        "id": 1,
        "name": slug,
        "slug": slug,
        "privacy": "closed",
        "parent": None,
    }
    return TeamData(**(fields | over))


def repo_data(name: str, **over: Any) -> RepoData:
    """A repo GitHub lists: private, unarchived, with no topics or settings, numbered 1, unless
    `over` says other (a field of `RepoData`)."""
    fields: dict[str, Any] = {
        "id": 1,
        "name": name,
        "visibility": "private",
        "topics": (),
        "archived": False,
    }
    return RepoData(**(fields | over))


def string_properties(*names: str) -> dict[str, Definition]:
    """Custom property definitions by name, each a plain string property as GitHub defaults one."""
    return {name: Definition(name, "string") for name in names}

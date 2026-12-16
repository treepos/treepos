"""A repo's settings, as an update changes them: its name, its visibility and its topics, and its
provider settings."""

from treepos.github.repository.model import Repo
from treepos.github.repository.provider import PROVIDER

SETTINGS = ("name", "visibility", "topics")


def value(repo: Repo, setting: str) -> object:
    """A setting's value in `repo`: one of its own, or a provider setting, none if not read."""
    return getattr(repo.provider, setting) if setting in PROVIDER else getattr(repo, setting)

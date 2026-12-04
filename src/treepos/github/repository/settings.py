"""A repo's settings, as an update changes them: its name, its visibility and its topics, and its
provider settings; and a repo as a plan saw it."""

from treepos.github.repository.model import Repo
from treepos.github.repository.provider import PROVIDER

SETTINGS = ("name", "visibility", "topics")


def value(repo: Repo, setting: str) -> object:
    """A setting's value in `repo`: one of its own, or a provider setting, none if not read."""
    return getattr(repo.provider, setting) if setting in PROVIDER else getattr(repo, setting)


def as_seen(repo: Repo) -> dict[str, object]:
    """What a change to the live `repo` expects still holds: its ID, so a repo deleted and made
    again under the name isn't changed in its place, and every setting of its own."""
    seen: dict[str, object] = {"id": repo.id}
    return seen | {name: getattr(repo, name) for name in SETTINGS}

"""A repo as a plan saw it: what a change to it expects still holds."""

from treepos.github.repository.model import Repo
from treepos.github.repository.settings import SETTINGS


def as_seen(repo: Repo) -> dict[str, object]:
    """What a change to the live `repo` expects still holds: its ID, so a repo deleted and made
    again under the name isn't changed in its place, and every setting of its own."""
    seen: dict[str, object] = {"id": repo.id}
    return seen | {name: getattr(repo, name) for name in SETTINGS}

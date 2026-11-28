"""A repo's settings, as an update changes them: its name, its visibility and its topics; and a
repo as a plan saw it."""

from treepos.github.repository.model import Repo

SETTINGS = ("name", "visibility", "topics")


def as_seen(repo: Repo) -> dict[str, object]:
    """What a change to the live `repo` expects still holds: its ID, so a repo deleted and made
    again under the name isn't changed in its place, and every setting."""
    seen: dict[str, object] = {"id": repo.id}
    return seen | {name: getattr(repo, name) for name in SETTINGS}

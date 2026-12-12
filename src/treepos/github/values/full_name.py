"""A repo's full name, `owner/name`, as GitHub names a repo across owners."""


def full_name(owner: str, name: str) -> str:
    """The full name of `owner`'s repo `name`."""
    return f"{owner}/{name}"


def owner_and_name(repo: str) -> tuple[str | None, str]:
    """The owner a repo's name `repo` names, if it names one, and the repo's own name. An owner
    left empty, as in `/name`, is named all the same, as the empty text, which is no login."""
    owner, slash, name = repo.rpartition("/")
    return owner if slash else None, name

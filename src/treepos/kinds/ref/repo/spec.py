"""`ref/repo`: a file in a repo, from its root, at a revision."""

from typing import Annotated

from pydantic import AfterValidator

from treepos.core.files import PathError, repo_path
from treepos.framework.holds import Held, Holds
from treepos.github.repository.repo_name import repo_name
from treepos.github.values.full_name import owner_and_name
from treepos.github.values.login import login
from treepos.kinds.ref.spec import RefSpec


def _repo(text: str) -> str:
    """A repo's name in GitHub's syntax, or `owner/repo` where another owner's is meant."""
    owner, name = owner_and_name(text)
    try:
        if owner is not None:
            login(owner)
        repo_name(name)
    except ValueError as error:
        raise ValueError(f"{text!r} isn't a repo name, or owner/repo") from error
    return text


def _path(path: str) -> str:
    try:
        return repo_path(path)
    except PathError as error:
        raise ValueError(str(error)) from error


class RefRepoSpec(RefSpec):
    repo: Annotated[str, AfterValidator(_repo)]
    path: Annotated[str, AfterValidator(_path)]
    at: Annotated[Held, Holds("revision")]

"""A source read from GitHub: a file in a repo, at a branch or a commit, through the contents API.

A repo is named as a ref writes it: by its name, in the tree's org, or as `owner/name`. A path is
read as a repo path, its case exact, as GitHub has it. Only a file is read: a folder, a symlink or
a submodule is refused, as the local source refuses a link, and so is a file over GitHub's 1 MB,
which the API sends no content for. A branch is named to GitHub in full, `refs/heads/<name>`, so
neither a tag nor a commit of the same name is read in its place, as the contents API takes it
(seen in a sandbox run); a working copy is never on GitHub. A pinned commit isn't yet checked to
be reachable from a branch of the repo it names. A path is sent as written, and GitHub's
case-sensitive on it (unverified). Any call failing is a `SourceError`, never an empty file.
"""

from treepos.adapters.github_api.api import ApiError, SourceApi
from treepos.core.files import Branch, Checkout, Commit, FileAt, PathError, repo_path
from treepos.ports.source import SourceError

NOT_FOUND = 404


class GitHubSource:
    def __init__(self, api: SourceApi, owner: str) -> None:
        self._api, self._owner = api, owner  # `owner` is the tree's org, for a repo named alone

    def read(self, at: FileAt) -> str:
        try:
            path = repo_path(at.path)
        except PathError as error:
            raise SourceError(f"{at} isn't a path in a repo: {error}") from error
        owner, _, name = at.repo.rpartition("/")
        match at.revision:
            case Branch(name=branch):
                ref = f"refs/heads/{branch}"
            case Commit(sha=sha):
                ref = sha
            case Checkout():
                raise SourceError(
                    f"{at} is a working copy on disk, which is never read from GitHub"
                )
        try:
            found = self._api.file(owner or self._owner, name, path, ref=ref)
        except ApiError as error:
            if error.status == NOT_FOUND:
                raise SourceError(
                    f"{at} doesn't exist: its repo, branch, commit or file, or the credential can't"
                    " read it"
                ) from error
            raise SourceError(f"{at} can't be read: {error}") from error
        if found.kind != "file":
            raise SourceError(f"{at} is a {found.kind}, not a file: use a ref/file to share one")
        if found.content is None:
            raise SourceError(f"{at} is over GitHub's 1 MB, which it sends no content for")
        try:
            return found.content.decode("utf-8")
        except UnicodeDecodeError as error:
            raise SourceError(f"{at} isn't UTF-8: {error}") from error

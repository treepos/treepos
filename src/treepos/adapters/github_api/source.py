"""A source read from GitHub: a file in a repo, at a branch or a commit, through the contents API.

A repo is named as a ref writes it: by its name, in the tree's org, or as `owner/name`. A path is
read as a repo path, its case exact, as GitHub has it. Only a file is read: a folder, a symlink or
a submodule is refused, as the local source refuses a link, and so is a file over GitHub's 1 MB,
which the API sends no content for. A branch is named to GitHub in full, `refs/heads/<name>`, so
neither a tag nor a commit of the same name is read in its place, as the contents API takes it
(seen in a sandbox run); a working copy is never on GitHub. A pinned commit is read only where
it's on a branch of the repo it names, its ancestor or its head, as the compare API says: a fork
shares its network's commits, so one pushed only to a fork would otherwise be read as the repo's
own (T34). The default branch is tried first, which a pin is nearly always on, and the others
only if it isn't there. Each repo and commit is checked once. A path is sent as written, and
GitHub's case-sensitive on it (unverified). Any call failing is a `SourceError`, never an empty
file. One for a repo that isn't there says how a tree makes a repo and then reads a file in it, as a
ref written before its repo is made is the likeliest cause.
"""

from treepos.adapters.github_api.api.errors import NOT_FOUND, ApiError
from treepos.adapters.github_api.api.source import SourceApi
from treepos.core.files import Branch, Checkout, Commit, FileAt, PathError, repo_path
from treepos.ports.source import SourceError

NO_COMPARISON = (404, 422)  # a commit GitHub doesn't know, or a branch with no history in common
ON_THE_BRANCH = ("behind", "identical")  # a commit at or before a branch's head, by compare


class GitHubSource:
    def __init__(self, api: SourceApi, owner: str) -> None:
        self._api, self._owner = api, owner  # `owner` is the tree's org, for a repo named alone
        self._on_a_branch: dict[tuple[str, str, str], bool] = {}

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
                self._check_on_a_branch(at, owner or self._owner, name, sha)
                ref = sha
            case Checkout():
                raise SourceError(
                    f"{at} is a working copy on disk, which is never read from GitHub"
                )
        try:
            found = self._api.file(owner or self._owner, name, path, ref=ref)
        except ApiError as error:
            if error.status == NOT_FOUND:
                raise SourceError(self._missing(at, owner or self._owner, name)) from error
            raise SourceError(f"{at} can't be read: {error}") from error
        if found.kind != "file":
            raise SourceError(f"{at} is a {found.kind}, not a file: use a ref/file to share one")
        if found.content is None:
            raise SourceError(f"{at} is over GitHub's 1 MB, which it sends no content for")
        try:
            return found.content.decode("utf-8")
        except UnicodeDecodeError as error:
            raise SourceError(f"{at} isn't UTF-8: {error}") from error

    def _missing(self, at: FileAt, owner: str, repo: str) -> str:
        """What's missing of `at`, which GitHub answered 404 for: it says so of a repo, a branch and
        a file alike, so the repo is asked for by itself. A commit is on a branch by now."""
        try:
            self._api.default_branch(owner, repo)
        except ApiError as error:
            if error.status == NOT_FOUND:
                return self._no_repo(at, owner, repo)
            return f"{at} wasn't found, and whether its repo is there can't be read: {error}"
        what = "its branch or its file" if isinstance(at.revision, Branch) else "its file"
        return f"{at} doesn't exist: {what}"

    def _no_repo(self, at: FileAt, owner: str, repo: str) -> str:
        """That `owner/repo` isn't there, and if it's one the tree could make, how to."""
        missing = f"repo {owner}/{repo} doesn't exist, or the credential can't read it"
        if owner.lower() != self._owner.lower():
            return missing
        return (
            f"{missing}. If this tree is to make it, first apply its entry without this ref, then"
            f" add {at.path} to the new repo, then put the ref back"
        )

    def _check_on_a_branch(self, at: FileAt, owner: str, repo: str, sha: str) -> None:
        """A `SourceError` unless `sha` is on some branch of `owner/repo`."""
        key = (owner, repo, sha)
        if key not in self._on_a_branch:
            try:
                default = self._api.default_branch(owner, repo)
                self._on_a_branch[key] = self._on(owner, repo, default, sha) or any(
                    self._on(owner, repo, branch, sha)
                    for branch in self._api.branches(owner, repo)
                    if branch != default
                )
            except ApiError as error:
                if error.status == NOT_FOUND:
                    raise SourceError(self._no_repo(at, owner, repo)) from error
                raise SourceError(f"{at} can't be checked to be on a branch: {error}") from error
        if not self._on_a_branch[key]:
            raise SourceError(
                f"{at}: commit {sha} is on no branch of {owner}/{repo}, only in its fork network"
            )

    def _on(self, owner: str, repo: str, branch: str, sha: str) -> bool:
        """Whether `sha` is `branch`'s head or before it. One GitHub can't compare, such as an
        orphan branch, `gh-pages` often, or a commit only a fork has, isn't on it."""
        try:
            return self._api.compare(owner, repo, branch, sha) in ON_THE_BRANCH
        except ApiError as error:
            if error.status in NO_COMPARISON:
                return False
            raise

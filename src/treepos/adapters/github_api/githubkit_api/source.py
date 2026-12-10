"""Files in other repos, their branches, and how two refs stand: the source protocol over
githubkit."""

import base64
import binascii
from urllib.parse import quote

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.api.source import FileData
from treepos.adapters.github_api.githubkit_api.answers import field
from treepos.adapters.github_api.githubkit_api.shared import SharedClient
from treepos.adapters.github_api.githubkit_api.transport import PER_PAGE, Transport


class SourceClient:
    """Fills `SourceApi`."""

    def __init__(self, transport: Transport) -> None:
        self._t, self._shared = transport, SharedClient(transport)

    def file(self, owner: str, repo: str, path: str, *, ref: str) -> FileData:
        answer = self._t.call(
            lambda: self._t.rest.repos.get_content(owner, repo, path, ref=ref).json()
        )
        if isinstance(answer, list):  # a folder's entries
            return FileData("dir", None)
        kind = field(answer, "type")
        if not isinstance(kind, str):
            raise ApiError(f"GitHub's answer for {owner}/{repo}:{path} names no type")
        if kind != "file":
            return FileData(kind, None)
        content, encoding = field(answer, "content"), field(answer, "encoding")
        if encoding != "base64" or not isinstance(content, str):
            return FileData(kind, None)  # over GitHub's 1 MB, which it sends no content for
        try:
            return FileData(kind, base64.b64decode(content))
        except binascii.Error as error:
            raise ApiError(f"GitHub's answer for {owner}/{repo}:{path} isn't base64") from error

    def default_branch(self, owner: str, repo: str) -> str:
        branch = self._shared.repo_answer(owner, repo).get("default_branch")
        if not isinstance(branch, str):
            raise ApiError(f"GitHub's answer for {owner}/{repo} names no default branch")
        return branch

    def branches(self, owner: str, repo: str) -> list[str]:
        rest = self._t.rest
        listed = self._t.call(
            lambda: list(
                rest.paginate(rest.repos.list_branches, owner=owner, repo=repo, per_page=PER_PAGE)
            )
        )
        return [branch.name for branch in listed]

    def compare(self, owner: str, repo: str, base: str, head: str) -> str:
        # githubkit puts the path in as given, so a branch's `#`, `?` or `%` is escaped here; its
        # `/` stays, as GitHub reads it. One commit a page keeps the answer small.
        basehead = f"{quote(base, safe='/')}...{quote(head, safe='/')}"
        answer = self._t.call(
            lambda: self._t.rest.repos.compare_commits(owner, repo, basehead, per_page=1).json()
        )
        status = field(answer, "status")
        if not isinstance(status, str):
            raise ApiError(
                f"GitHub's comparison of {base} and {head} in {owner}/{repo} has no status"
            )
        return status

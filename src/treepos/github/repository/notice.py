"""What a declared repo's pairing is worth telling whoever reads the plan: a claim of a repo that
isn't managed, which sets its every setting; or a new repo where one its node owned, or one with
its handle, isn't declared any more, since listing that one's name in `previously` would have
renamed it instead."""

from collections.abc import Sequence

from treepos.core.codes import Code
from treepos.framework.notice import Notice
from treepos.framework.run import Run
from treepos.github.repository.as_read import managed
from treepos.github.repository.model import Repo


def notice(
    desired: Repo, live: Repo | None, unwanted: Sequence[Repo], run: Run
) -> tuple[Notice, ...]:
    if live is None:
        old = ", ".join(repo.name for repo in unwanted if _could_be(desired, repo, run))
        return (Notice(Code.REPO_REPLACED, {"old": old, "new": desired.name}),) if old else ()
    return () if managed(live, run) else (Notice(Code.REPO_CLAIMED, {"name": live.name}),)


def _could_be(desired: Repo, unwanted: Repo, run: Run) -> bool:
    """Whether the declared repo, which is new, could be the live one under another name."""
    ours, theirs = desired.marks, unwanted.marks
    if ours is None or theirs is None or not managed(unwanted, run):
        return False
    return theirs.owner == ours.owner or theirs.handle == ours.handle

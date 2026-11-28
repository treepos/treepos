"""What a declared repo's pairing is worth telling whoever reads the plan: a claim of a repo this
tree didn't mark, which sets its every setting; or a replacement, the marked repo under a name its
`previously` doesn't list being archived and a new one made, which listing the name would make a
rename instead."""

from treepos.core.codes import Code
from treepos.framework.notice import Notice
from treepos.github.repository.address import address, by_name
from treepos.github.repository.model import Repo


def notice(desired: Repo, live: Repo | None) -> tuple[Notice, ...]:
    if live is None:
        return ()
    names = {name.lower() for name in (desired.name, *desired.previously)}
    if live.name.lower() not in names:
        return (Notice(Code.REPO_REPLACED, {"old": live.name, "new": desired.name}),)
    if address(live) == by_name(live.name):
        return (Notice(Code.REPO_CLAIMED, {"name": live.name}),)
    return ()

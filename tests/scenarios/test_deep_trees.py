"""The deepest tree treepos takes, planned, applied and planned again without a crash.

Reading files is where a run recurses deepest, since each file is read inside the one that refs it,
and a line too deep to read is refused at the ref, short of a crash (`read.py`). The tree here is
as deep as files can nest repos and as long as a line of refs may be, so it's read as far as
reading can go. Every later phase then runs on that, and one that recursed deeper would crash.
"""

from pathlib import Path
from typing import Any

from tests.support.org_files import Files, OrgFiles, findings, team
from tests.support.runner_repo import runner_repo
from tests.support.walk import written

from treepos.adapters.renderer_none.parse import MAX_DEPTH
from treepos.core.codes import Code
from treepos.phases.compile.read import MAX_HOPS

# Repos nested in each file, as many as fit under the parser's cap: a file's config nests 2
# levels, each repo below it 5 more, and the next file's repo comes last.
PER_FILE = (MAX_DEPTH - 2) // 5 - 1


def nested(file: int, level: int, last: int) -> dict[str, Any]:
    """The repo at `level` of file `file`'s chain, holding the rest of it, the last holding the
    next file's."""
    handle = f"r{file}-{level}"
    if level == PER_FILE:
        below = [team(f"d{file + 1}")] if file < last else []
    else:
        below = [nested(file, level + 1, last)]
    config = written("repository_config", handle, repositories=below)
    return written("repository", handle, github={"name": handle}, config=config)


def deepest() -> Files:
    """The org, then a line of files as long as the cap takes, each nesting repos as deep as it
    can: the org file, the top file, is the line's first."""
    last = MAX_HOPS - 1
    files: Files = {"org": [team("d1")]}
    return files | {f"d{f}": [nested(f, 1, last)] for f in range(1, last + 1)}


def test_the_deepest_tree_is_planned_applied_and_planned_again_without_a_crash(
    tmp_path: Path,
) -> None:
    org = OrgFiles(runner_repo(tmp_path))
    first = org.plan(deepest())
    assert {code for _, code in findings(first)} == {Code.REF_DEPTH_EXCEEDED.value}
    assert len(first["operations"]) > 150  # read deep, whatever's past it refused
    org.apply()
    assert org.plan(deepest())["operations"] == []

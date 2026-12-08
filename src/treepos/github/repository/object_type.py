"""The GitHub repo as an object type: addressed by its marks or its name, diffed, ordered, limited
by the org's plan, and removed by archiving."""

from treepos.framework.object_type import ObjectType
from treepos.github.repository.address import address, unowned
from treepos.github.repository.clash import clash
from treepos.github.repository.describe import describe
from treepos.github.repository.diff import diff
from treepos.github.repository.limits import limits
from treepos.github.repository.model import Repo
from treepos.github.repository.notice import notice
from treepos.github.repository.operations import RepoOperation
from treepos.github.repository.order import needs
from treepos.github.repository.precondition import unmet
from treepos.github.repository.read_back import read_back
from treepos.github.repository.removal import remove
from treepos.github.repository.type_name import TYPE_NAME

REPOSITORY_TYPE = ObjectType[Repo, RepoOperation](
    name=TYPE_NAME,
    address=address,
    diff=diff,
    remove=remove,
    describe=describe,
    read_back=read_back,
    unmet=unmet,
    needs=needs,
    unowned=unowned,
    clash=clash,
    notice=notice,
    limits=limits,
)

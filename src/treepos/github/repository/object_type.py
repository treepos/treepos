"""The GitHub repo as an object type: addressed by its name, owned by the node its marks name,
diffed, ordered, limited by the org's plan, removed by archiving, and the runner repo spared."""

from treepos.framework.object_type import ObjectType
from treepos.github.repository.address import address
from treepos.github.repository.as_read import as_read, managed
from treepos.github.repository.describe import describe
from treepos.github.repository.diff import diff
from treepos.github.repository.limits import limits
from treepos.github.repository.model import Repo
from treepos.github.repository.notice import notice
from treepos.github.repository.operations import RepoOperation
from treepos.github.repository.order import needs, provides
from treepos.github.repository.own import with_owners
from treepos.github.repository.precondition import unmet
from treepos.github.repository.read_back import read_back
from treepos.github.repository.removal import remove
from treepos.github.repository.spare import spare
from treepos.github.type_names import REPOSITORY as TYPE_NAME

REPOSITORY_TYPE = ObjectType[Repo, RepoOperation](
    name=TYPE_NAME,
    address=address,
    as_read=as_read,
    diff=diff,
    remove=remove,
    describe=describe,
    read_back=read_back,
    unmet=unmet,
    needs=needs,
    provides=provides,
    managed=managed,
    notice=notice,
    limits=limits,
    own=with_owners,
    spare=spare,
)

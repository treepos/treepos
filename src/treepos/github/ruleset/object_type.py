"""The ruleset as an object type: addressed by repo and name, within its repo, each undeclared one
warned of as a plan deletes it."""

from treepos.framework.object_type import ObjectType
from treepos.github.ruleset.address import address
from treepos.github.ruleset.describe import describe
from treepos.github.ruleset.diff import diff
from treepos.github.ruleset.follow import follow
from treepos.github.ruleset.limits import limits
from treepos.github.ruleset.model import Ruleset
from treepos.github.ruleset.operations import RulesetOperation
from treepos.github.ruleset.order import needs, remove, removing, within
from treepos.github.ruleset.precondition import unmet
from treepos.github.ruleset.read_back import read_back
from treepos.github.type_names import RULESET as TYPE_NAME

RULESET_TYPE = ObjectType[Ruleset, RulesetOperation](
    name=TYPE_NAME,
    address=address,
    diff=diff,
    remove=remove,
    describe=describe,
    read_back=read_back,
    unmet=unmet,
    needs=needs,
    follow=follow,
    within=within,
    limits=limits,
    removing=removing,
)

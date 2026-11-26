"""The catalogue the engine ships: every kind and GitHub object type, in one list."""

from treepos.framework.catalogue import Catalogue
from treepos.kinds.ref import REF
from treepos.kinds.ref.file import REF_FILE
from treepos.kinds.ref.repo import REF_REPO
from treepos.kinds.renderer import RENDERER
from treepos.kinds.renderer.none import RENDERER_NONE
from treepos.kinds.revision import REVISION
from treepos.kinds.revision.branch import REVISION_BRANCH
from treepos.kinds.revision.commit import REVISION_COMMIT

CATALOGUE = Catalogue.build(
    [
        REF,
        REF_FILE,
        REF_REPO,
        RENDERER,
        RENDERER_NONE,
        REVISION,
        REVISION_BRANCH,
        REVISION_COMMIT,
    ]
)

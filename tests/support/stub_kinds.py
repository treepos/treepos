"""Stubs of the shipped kinds, so a tree may be built in which only the kinds given are real.

Each stub has its kind's name and role, and is a node where its kind is, by its kind's own rule; it
holds only what its kind holds, in the same fields, but takes nothing else and has no parts. So a
tree is shaped as the shipped kinds shape it, and nothing another kind checks or wants is in it: a
change to a kind changes its stub only where it changes the kind's place in the tree or a field
holding others. A stub entry's key is its `key`, as written.

`kinds(...)` is a catalogue of the kinds a test gives, a stub of each other one, and the generic
kinds, real: `policy`, `ref`, `renderer` and `revision`, and their implementations, which say how a
tree is read, never what it wants.
"""

from typing import Annotated, Any

from treepos.framework.catalogue import Catalogue
from treepos.framework.holds import Held, Holds
from treepos.framework.kind import Kind, Role
from treepos.framework.many import Many
from treepos.framework.spec import Spec
from treepos.kinds.policy import POLICY
from treepos.kinds.ref import REF
from treepos.kinds.ref.file import REF_FILE
from treepos.kinds.ref.repo import REF_REPO
from treepos.kinds.renderer import RENDERER
from treepos.kinds.renderer.none import RENDERER_NONE
from treepos.kinds.repository_config.spec import declares
from treepos.kinds.revision import REVISION
from treepos.kinds.revision.branch import REVISION_BRANCH
from treepos.kinds.revision.commit import REVISION_COMMIT


class _Organization(Spec):
    teams: Annotated[Many[Held], Holds("team")] = ()
    repositories: Annotated[Many[Held], Holds("repository")] = ()
    people: Annotated[Held | None, Holds("people")] = None


class _People(Spec):
    accounts: Annotated[Many[Held], Holds("account")] = ()
    retired: Annotated[Many[Held], Holds("account")] = ()


class _TeamGitHub(Spec):
    members: Annotated[Held | None, Holds("member_source")] = None


class _Team(Spec):
    github: _TeamGitHub = _TeamGitHub()


class _Repository(Spec):
    config: Annotated[Held | None, Holds("repository_config")] = None


class _Access(Spec):
    teams: Annotated[Many[Held], Holds("team_access")] = ()


class _ConfigGitHub(Spec):
    access: _Access = _Access()
    branches: Annotated[Many[Held], Holds("branch_rule")] = ()


class _Config(Spec):
    github: _ConfigGitHub = _ConfigGitHub()
    teams: Annotated[Many[Held], Holds("team")] = ()
    repositories: Annotated[Many[Held], Holds("repository")] = ()


class _Entry(Spec):
    key: str = ""


def _key(spec: _Entry) -> str:
    return spec.key


STUBS = (
    Kind(name="account", role=Role.OBJECT, spec=Spec),
    Kind(name="branch_rule", role=Role.ENTRY, spec=_Entry, key=_key),
    Kind(name="member_source", role=Role.CONTRACT, spec=Spec),
    Kind(name="member_source/list", role=Role.VALUE, spec=Spec),
    Kind(name="organization", role=Role.OBJECT, spec=_Organization, node=True),
    Kind(name="people", role=Role.OBJECT, spec=_People),
    Kind(name="repository", role=Role.OBJECT, spec=_Repository),
    Kind(name="repository_config", role=Role.OBJECT, spec=_Config, node_when=declares),
    Kind(name="team", role=Role.OBJECT, spec=_Team),
    Kind(name="team_access", role=Role.ENTRY, spec=_Entry, key=_key),
)


GENERIC = (
    POLICY,
    REF,
    REF_FILE,
    REF_REPO,
    RENDERER,
    RENDERER_NONE,
    REVISION,
    REVISION_BRANCH,
    REVISION_COMMIT,
)


def kinds(*real: Kind[Any]) -> Catalogue:
    """A catalogue of the `real` kinds, a stub of each other shipped kind, and the generic kinds."""
    given = {kind.name for kind in real}
    stubs = (stub for stub in STUBS if stub.name not in given)
    return Catalogue.build([*real, *stubs, *GENERIC])

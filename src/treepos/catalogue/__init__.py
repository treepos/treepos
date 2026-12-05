"""The catalogue the engine ships: every kind and GitHub object type, in one list."""

from collections.abc import Mapping
from typing import Any

from treepos.framework.catalogue import Catalogue
from treepos.framework.object_type import ObjectType
from treepos.github.mark_properties.object_type import MARK_PROPERTIES_TYPE
from treepos.github.org_member.object_type import ORG_MEMBER_TYPE
from treepos.github.organization.object_type import ORG_TYPE
from treepos.github.repository.object_type import REPOSITORY_TYPE
from treepos.github.team.object_type import TEAM_TYPE
from treepos.github.team_member.object_type import TEAM_MEMBER_TYPE
from treepos.kinds.account import ACCOUNT
from treepos.kinds.credential import CREDENTIAL
from treepos.kinds.credential.app_installation import CREDENTIAL_APP_INSTALLATION
from treepos.kinds.credential.fine_grained_pat import CREDENTIAL_FINE_GRAINED_PAT
from treepos.kinds.member_source import MEMBER_SOURCE
from treepos.kinds.member_source.list import MEMBER_SOURCE_LIST
from treepos.kinds.organization import ORGANIZATION
from treepos.kinds.people import PEOPLE
from treepos.kinds.policy import POLICY
from treepos.kinds.ref import REF
from treepos.kinds.ref.file import REF_FILE
from treepos.kinds.ref.repo import REF_REPO
from treepos.kinds.renderer import RENDERER
from treepos.kinds.renderer.none import RENDERER_NONE
from treepos.kinds.repository import REPOSITORY
from treepos.kinds.repository_config import REPOSITORY_CONFIG
from treepos.kinds.revision import REVISION
from treepos.kinds.revision.branch import REVISION_BRANCH
from treepos.kinds.revision.commit import REVISION_COMMIT
from treepos.kinds.runner import RUNNER
from treepos.kinds.runner_secret import RUNNER_SECRET
from treepos.kinds.runner_secret.environment_secret import RUNNER_SECRET_ENVIRONMENT_SECRET
from treepos.kinds.team import TEAM

CATALOGUE = Catalogue.build(
    [
        ACCOUNT,
        CREDENTIAL,
        CREDENTIAL_APP_INSTALLATION,
        CREDENTIAL_FINE_GRAINED_PAT,
        MEMBER_SOURCE,
        MEMBER_SOURCE_LIST,
        ORGANIZATION,
        PEOPLE,
        POLICY,
        REF,
        REF_FILE,
        REF_REPO,
        RENDERER,
        RENDERER_NONE,
        REPOSITORY,
        REPOSITORY_CONFIG,
        REVISION,
        REVISION_BRANCH,
        REVISION_COMMIT,
        RUNNER,
        RUNNER_SECRET,
        RUNNER_SECRET_ENVIRONMENT_SECRET,
        TEAM,
    ]
)

OBJECT_TYPES: Mapping[str, ObjectType[Any, Any]] = {
    each.name: each
    for each in (
        MARK_PROPERTIES_TYPE,
        ORG_TYPE,
        REPOSITORY_TYPE,
        TEAM_TYPE,
        ORG_MEMBER_TYPE,
        TEAM_MEMBER_TYPE,
    )
}

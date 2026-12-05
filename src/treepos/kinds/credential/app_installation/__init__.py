"""`credential/app_installation`: a GitHub App, signed in as its installation on the org."""

from treepos.framework.kind import Kind, Role
from treepos.kinds.credential.app_installation.spec import AppInstallationSpec

CREDENTIAL_APP_INSTALLATION = Kind(
    name="credential/app_installation",
    role=Role.VALUE,
    spec=AppInstallationSpec,
)

"""`credential/app_installation`: a GitHub App, signed in as its installation on the org."""

from treepos.framework.kind import Kind, Role, Version
from treepos.kinds.credential.app_installation.spec_0_1 import AppInstallationSpec0_1

CREDENTIAL_APP_INSTALLATION = Kind(
    name="credential/app_installation",
    role=Role.VALUE,
    model=AppInstallationSpec0_1,
    versions=(Version(line="0.1", spec=AppInstallationSpec0_1, contract="0.1"),),
)

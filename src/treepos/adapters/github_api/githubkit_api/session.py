"""Signing in: the account a token signs in as, and an App's installation on an org."""

from treepos.adapters.github_api.api.account import Account
from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.githubkit_api.answers import field, id_of
from treepos.adapters.github_api.githubkit_api.transport import Transport


class SessionClient:
    """The calls signing in makes."""

    def __init__(self, transport: Transport) -> None:
        self._t = transport

    def identity(self) -> Account:
        answer = self._t.call(lambda: self._t.rest.users.get_authenticated().json())
        account, login = id_of(answer), field(answer, "login")
        if not isinstance(account, int) or not isinstance(login, str):
            raise ApiError("GitHub's answer for the signed-in account names no ID and login")
        return Account(account, login)

    def org_installation(self, org: str) -> int:
        """The ID of the signed-in App's installation on `org`."""
        apps = self._t.rest.apps
        installation = id_of(self._t.call(lambda: apps.get_org_installation(org).json()))
        if not isinstance(installation, int):
            raise ApiError(f"GitHub's answer for the App's installation on {org} names no ID")
        return installation

    def installation_reads(self) -> None:
        """Read as the signed-in installation, which takes its token: a call that fails if it
        can't."""
        apps = self._t.rest.apps
        self._t.call(lambda: apps.list_repos_accessible_to_installation(per_page=1))

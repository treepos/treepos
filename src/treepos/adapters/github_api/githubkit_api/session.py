"""Signing in: the account a token signs in as, and a read as an App's installation."""

from treepos.adapters.github_api.api.errors import ApiError
from treepos.adapters.github_api.githubkit_api.answers import field, id_of
from treepos.adapters.github_api.githubkit_api.transport import Transport
from treepos.ports.sign_in import Account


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

    def installation_reads(self) -> None:
        """Read as the signed-in installation, which takes its token: a call that fails if it
        can't."""
        apps = self._t.rest.apps
        self._t.call(lambda: apps.list_repos_accessible_to_installation(per_page=1))

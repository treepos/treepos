"""The githubkit clients treepos uses: for a token, or for a GitHub App.

Each keeps no HTTP cache, since GitHub marks some answers cacheable for a minute, and apply's
re-read before each write must see GitHub as it is; has a timeout, where githubkit has none; and
retries as the run's `Retrying` says (`retrying.py`), which a run gives every client it builds. An
App's client keeps the JWTs and tokens it makes to itself, where githubkit would share them with
every client of the App in the process, keyed by the App alone: a JWT one key signed was then
sent for the next key too, so after a key that no longer signed in, the next never got to
sign.
"""

from typing import Any

import httpx
from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from githubkit import AppAuthStrategy, AppInstallationAuthStrategy, GitHub
from githubkit.cache import MemCacheStrategy

from treepos.adapters.github_api.retrying import Retrying

TIMEOUT = httpx.Timeout(30.0, connect=10.0)  # seconds to connect, and to send or read


def client(token: str, *, retrying: Retrying | None = None, **settings: Any) -> GitHub[Any]:
    """githubkit's client for `token`, retrying as `retrying` says, a run's, or a policy of its
    own; `settings` are githubkit's own."""
    return GitHub(token, **_settings(retrying, settings))


def signs(private_key: str) -> bool:
    """Whether `private_key` is an RSA private key, unencrypted, as an App's is, which signs its
    JWTs with RS256. What's wrong with one is never said: it could quote the key."""
    try:
        key = serialization.load_pem_private_key(private_key.encode(), password=None)
    except ValueError, TypeError, UnsupportedAlgorithm:
        return False
    return isinstance(key, rsa.RSAPrivateKey)


def app_client(
    app_id: int,
    private_key: str,
    installation_id: int | None = None,
    *,
    retrying: Retrying | None = None,
    **settings: Any,
) -> GitHub[Any]:
    """githubkit's client for a GitHub App, signing its JWTs with `private_key`: as the App, or as
    its installation `installation_id`, retrying as `client`'s does."""
    auth = (
        AppAuthStrategy(app_id, private_key)
        if installation_id is None
        else AppInstallationAuthStrategy(app_id, private_key, installation_id)
    )
    own = {"cache_strategy": MemCacheStrategy()}  # its JWTs and tokens, never another's
    return GitHub(auth, **_settings(retrying, own | settings))


def _settings(retrying: Retrying | None, settings: dict[str, Any]) -> dict[str, Any]:
    """Every client's settings, with `settings` over them."""
    given = {"http_cache": False, "auto_retry": retrying or Retrying(), "timeout": TIMEOUT}
    return given | settings

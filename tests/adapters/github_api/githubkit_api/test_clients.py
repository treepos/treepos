"""The githubkit clients: no HTTP cache, the run's retries, a timeout, an App's private key, and
an App's JWTs and tokens kept to its own client."""

from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from tests.support.private_key import private_key

from treepos.adapters.github_api.githubkit_api.clients import TIMEOUT, app_client, client, signs
from treepos.adapters.github_api.retrying import Retrying


def test_the_client_keeps_no_http_cache_so_each_read_asks_github_afresh() -> None:
    # GitHub marks some answers cacheable for a minute; apply's re-read must never get one.
    assert client("token").config.http_cache is False


def test_the_client_retries_as_the_runs_policy_says_and_times_out() -> None:
    policy = Retrying()
    config = client("token", retrying=policy).config
    settings: Any = config  # githubkit's settings, its timeout untyped
    timeout: object = settings.timeout
    assert (config.auto_retry, timeout) == (policy, TIMEOUT)


def test_each_apps_client_keeps_its_jwts_and_tokens_to_itself() -> None:
    one, other = (app_client(123, private_key(), 456) for _ in range(2))
    assert one.config.cache_strategy is not other.config.cache_strategy


def pem(
    key: Any, form: serialization.PrivateFormat, how: serialization.KeySerializationEncryption
) -> str:
    return key.private_bytes(serialization.Encoding.PEM, form, how).decode()


RSA = rsa.generate_private_key(public_exponent=65537, key_size=2048)


PRIVATE_KEYS = {
    "an unencrypted RSA key": (
        pem(RSA, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()),
        True,
    ),
    "an encrypted RSA key": (
        pem(
            RSA,
            serialization.PrivateFormat.PKCS8,
            serialization.BestAvailableEncryption(b"pass"),
        ),
        False,
    ),
    "an elliptic-curve key": (
        pem(
            ec.generate_private_key(ec.SECP256R1()),
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ),
        False,
    ),
    "a token": ("ghp_token", False),
    "nothing": ("", False),
}


@pytest.mark.parametrize(
    ("credential", "signs_as_an_app"), PRIVATE_KEYS.values(), ids=PRIVATE_KEYS.keys()
)
def test_only_an_unencrypted_pem_rsa_private_key_signs_as_an_apps_does(
    credential: str, signs_as_an_app: bool
) -> None:
    assert signs(credential) is signs_as_an_app

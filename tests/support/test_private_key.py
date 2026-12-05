"""A fresh private key, as an App's is."""

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from tests.support.private_key import private_key


def test_the_key_is_an_unencrypted_pem_rsa_key_and_each_one_is_fresh() -> None:
    pem = private_key()
    loaded = serialization.load_pem_private_key(pem.encode(), password=None)
    assert isinstance(loaded, rsa.RSAPrivateKey)
    assert pem != private_key()

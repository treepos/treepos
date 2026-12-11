"""A token, checked to be one before any HTTP library can quote it in an error: one line of
printable characters, with no spaces."""

from treepos.ports.sign_in import SignInError


def token(text: str, where: str) -> str:
    """The token `text` holds, read from `where`, which never names it."""
    token = text.strip()
    if not token:
        raise SignInError(f"{where} holds no token")
    if not all(c.isprintable() and not c.isspace() for c in token):
        raise SignInError(f"{where} holds no token: a token is one line, with no spaces")
    return token

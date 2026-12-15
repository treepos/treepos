"""Which of a credential's keys signed in, as findings about the root: where a run was given more
than one key, it says whether the first signed in or a later one did, so a new key that doesn't
authenticate shows before the old one is revoked. A finding names the key by where it was read,
never by what it holds."""

from treepos.core.codes import Code
from treepos.core.findings import Finding
from treepos.core.paths import NodePath
from treepos.ports.sign_in import Key


def key_findings(key: Key | None, given: int) -> tuple[Finding, ...]:
    """The finding for `key`, the one that signed in of the `given` keys; none where only one was
    given, or `key` is none, as signing in with a raw token has no key."""
    if key is None or given < 2:
        return ()
    code = Code.CREDENTIAL_KEY_SIGNED_IN if key.number == 1 else Code.CREDENTIAL_KEY_UNAUTHENTICATED
    return (Finding(code, NodePath(), {"key": key.where}),)

"""The name of a secret a key is read from: any name but one GitHub keeps for its own values.

GitHub lets no stored secret have a name starting `GITHUB_`, in any case, so in Actions such a name
could only find a value GitHub gives the job, above all the workflow's own token. Whether a name
can be stored as a secret at all is GitHub's to say, when it's stored, since treepos never stores
one.
"""

from typing import Annotated

from pydantic import AfterValidator


def secret_name(name: str) -> str:
    """`name`, if a key may be read from it; a `ValueError` if not."""
    if name.upper().startswith("GITHUB_"):
        raise ValueError(
            f"{name!r} starts with GITHUB_, as only the runner's own values do: name a secret you"
            " stored"
        )
    return name


type SecretName = Annotated[str, AfterValidator(secret_name)]

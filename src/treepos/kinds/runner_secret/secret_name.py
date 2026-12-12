"""The name of a secret the runner reads a key from, looked up exactly as written, in
`TREEPOS_SECRETS` or else the environment.

It's never written to GitHub, so it takes any name but one starting `GITHUB_`, in any case: GitHub
lets no stored secret have one, so in Actions such a name could only find a value GitHub gives the
job, above all the workflow's own token, which `TREEPOS_SECRETS` holds as `github_token`. Whether
a name can be stored as a secret at all is GitHub's to say, when it's stored.
"""

from typing import Annotated

from pydantic import AfterValidator


def _secret_name(name: str) -> str:
    if name.upper().startswith("GITHUB_"):
        raise ValueError(
            f"{name!r} starts with GITHUB_, as only the runner's own values do: name a secret you"
            " stored"
        )
    return name


type SecretName = Annotated[str, AfterValidator(_secret_name)]

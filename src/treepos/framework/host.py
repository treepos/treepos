"""A host name: a host's DNS name, in lowercase, such as `github.com` or `ghes.acme.internal`.

At least two labels, so never `localhost`; each label at most 63 characters and the whole name at
most 253, as DNS allows. No port, scheme, path or trailing dot.
"""

import re
from typing import Annotated

from pydantic import AfterValidator

_LABEL = r"[a-z0-9]([a-z0-9-]*[a-z0-9])?"
_HOST = re.compile(rf"{_LABEL}(\.{_LABEL})+")


def _host(text: str) -> str:
    labels_fit = all(len(label) <= 63 for label in text.split("."))
    if len(text) > 253 or not labels_fit or not _HOST.fullmatch(text):
        raise ValueError(f"{text!r} isn't a host name, such as github.com, in lowercase")
    return text


type HostName = Annotated[str, AfterValidator(_host)]

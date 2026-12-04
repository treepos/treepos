"""A host name: a host's DNS name, in lowercase."""

import pytest
from pydantic import TypeAdapter, ValidationError
from tests.support.json_schema import schema_takes

from treepos.framework.host import HostName

HOST = TypeAdapter(HostName)


@pytest.mark.parametrize("host", ["github.com", "ghes.acme.internal", "git-hub.example.co"])
def test_a_dns_name_is_a_host(host: str) -> None:
    assert HOST.validate_python(host) == host
    assert schema_takes(HOST, host)


@pytest.mark.parametrize(
    "host",
    [
        "GitHub.com",
        "github",
        "localhost",
        "https://github.com",
        "github.com:443",
        "github.com.",
        "git_hub.com",
        "-github.com",
        "github..com",
        "github.com/",
        f"{'a' * 64}.com",
        "",
    ],
)
def test_anything_else_is_refused(host: str) -> None:
    with pytest.raises(ValidationError, match="isn't a host name"):
        HOST.validate_python(host)

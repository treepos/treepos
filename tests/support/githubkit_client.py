"""What every test of the githubkit clients shares, each against GitHub's REST API replayed with
respx (`github_answers.py`): a transport whose retries are quick, the org's repos' URL, and what a
route was sent."""

import json
from typing import Any

import respx

from tests.support.github_answers import API
from tests.support.retrying import quick
from treepos.adapters.github_api.githubkit_api.clients import client
from treepos.adapters.github_api.githubkit_api.transport import Transport

ORG_REPOS = f"{API}/orgs/acme/repos"


def quick_transport() -> Transport:
    """A transport for a token, retrying quickly."""
    return Transport(client("token", retrying=quick()))


def sent(route: respx.Route) -> Any:
    """What the client sent the route, as the JSON it parses to."""
    return json.loads(route.calls.last.request.content)

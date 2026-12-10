"""The errors GitHub's API answers with, as the client protocol raises them, so a test names the
failure it needs, not the text and status GitHub gives it."""

from treepos.adapters.github_api.api.errors import ApiError


def bad_gateway() -> ApiError:
    """A server's error, which says nothing of whether a write was made."""
    return ApiError("GitHub answered 502: Bad Gateway", status=502)


def not_found() -> ApiError:
    """What GitHub answers for anything it hasn't, or won't show."""
    return ApiError("GitHub answered 404: Not Found", status=404)


def forbidden() -> ApiError:
    """What GitHub answers a call the credential may not make."""
    return ApiError("GitHub answered 403: Forbidden", status=403)


def unprocessable(reason: str = "Validation Failed") -> ApiError:
    """A write GitHub refuses, saying why."""
    return ApiError(f"GitHub answered 422: {reason}", status=422)


def retried(status: int) -> ApiError:
    """GitHub's answer to a write the client's policy tried again on a 5xx or a lost answer, so
    one GitHub may already have carried out."""
    return ApiError(f"GitHub answered {status}", status=status, retried=True)

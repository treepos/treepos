"""How a call to GitHub fails: an `ApiError`, with GitHub's status where it answered."""

UNAUTHENTICATED = 401  # the status for a credential GitHub doesn't take, which another key may mend
FORBIDDEN = 403  # the status for a call the credential may not make
NOT_FOUND = 404  # the status for what isn't there, or what the credential can't see


class ApiError(Exception):
    """A call GitHub answered with an error, or that never reached it."""

    def __init__(self, message: str, *, status: int | None = None, retried: bool = False) -> None:
        super().__init__(message)
        self.status = status  # GitHub's HTTP status; none when the call never got an answer
        # tried again on a 5xx or a lost answer, so GitHub may already have carried it out
        self.retried = retried

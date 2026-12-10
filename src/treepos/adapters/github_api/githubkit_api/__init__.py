"""The client protocols over githubkit: GitHub's REST API, typed, every page of a list read.

One `Transport` makes every call and turns each failure into an `ApiError`, and one client for
each kind wraps it, filling that kind's protocol; what two kinds read is one shared client's, which
each holds (`shared.py`). Signing in is the session client's, and `clients.py` builds the githubkit
clients a transport is given.
"""

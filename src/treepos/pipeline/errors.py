"""What keeps a command from starting: the runner file, or live state, can't be read."""


class BootstrapError(Exception):
    """The run can't start, so nothing is planned or written; the CLI exits 2."""

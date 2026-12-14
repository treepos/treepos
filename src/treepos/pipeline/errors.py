"""What keeps a command from starting: the top file, the run's settings, or live state, can't be
read."""


class BootstrapError(Exception):
    """The run can't start, so nothing is planned or written; the CLI exits 2."""

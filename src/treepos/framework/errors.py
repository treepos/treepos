"""The error for a kind declared or converting wrongly."""


class DefinitionError(Exception):
    """A kind declared or converting wrongly: a bug in treepos, never in the files it reads."""

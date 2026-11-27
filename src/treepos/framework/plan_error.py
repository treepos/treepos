"""A plan that can't be applied as written: an operation its type can't read back."""


class PlanError(ValueError):
    """An operation that isn't one of its type's, in the plan format; apply refuses the plan."""

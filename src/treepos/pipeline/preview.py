"""Why a result is a preview, from the result format's fixed set, in its order.

A preview can't stand for the runner's result, so it's never applied, except a plan that's a
preview only because it read local sources, applied to the live-state file it was made from.
"""

from collections.abc import Iterable

RAW_TOKEN = "raw_token"  # read with a raw token, whose identity nothing declares
SOURCES = "sources"  # read through a source override, such as the runner repo's folder
REASONS = (RAW_TOKEN, "below_root", SOURCES, "checks_not_made", "runner_object_not_read")


def preview(reasons: Iterable[str]) -> tuple[str, ...]:
    """`reasons`, once each, in the order the result format lists them."""
    given = set(reasons)
    return tuple(reason for reason in REASONS if reason in given)

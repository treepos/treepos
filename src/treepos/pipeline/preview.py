"""Why a result is a preview, from the result format's fixed set, in its order.

A preview can't stand for the runner's result, so it's never applied. The format's other reasons
come with what makes them.
"""

from collections.abc import Iterable

RAW_TOKEN = "raw_token"  # read with a raw token, whose identity nothing declares
REASONS = (RAW_TOKEN,)  # every reason a run gives, or `preview` drops it


def preview(reasons: Iterable[str]) -> tuple[str, ...]:
    """`reasons`, once each, in the order the result format lists them."""
    given = set(reasons)
    return tuple(reason for reason in REASONS if reason in given)

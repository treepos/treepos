"""A repo topic, as GitHub takes one: lowercase letters, digits and hyphens, starting with a
letter or digit, at most 50."""

import re
from typing import Annotated

from pydantic import AfterValidator, WithJsonSchema

_TOPIC = re.compile(r"[a-z0-9][a-z0-9-]{0,49}")


def _topic(topic: str) -> str:
    if not _TOPIC.fullmatch(topic):
        raise ValueError(
            f"{topic!r} isn't a topic: lowercase letters, digits and hyphens, starting with a"
            " letter or digit, at most 50"
        )
    return topic


type Topic = Annotated[
    str,
    AfterValidator(_topic),
    WithJsonSchema({"type": "string", "pattern": f"^{_TOPIC.pattern}$"}),
]

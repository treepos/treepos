"""A repo topic, as GitHub takes one."""

import pytest
from pydantic import TypeAdapter, ValidationError

from treepos.github.repository.topic import Topic

TOPIC = TypeAdapter[str](Topic)


@pytest.mark.parametrize("topic", ["config", "a1", "data-platform", "a" * 50])
def test_a_topic_is_lowercase_letters_digits_and_hyphens(topic: str) -> None:
    assert TOPIC.validate_python(topic) == topic


@pytest.mark.parametrize("topic", ["", "-x", "Config", "a_b", "a" * 51])
def test_anything_else_isnt_a_topic(topic: str) -> None:
    with pytest.raises(ValidationError, match="isn't a topic"):
        TOPIC.validate_python(topic)

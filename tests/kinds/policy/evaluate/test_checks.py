"""Whether a check holds on an object's values: each keyword at its path."""

from typing import Any

import pytest

from treepos.kinds.policy.check import Check
from treepos.kinds.policy.evaluate.checks import holds

VALUES: dict[str, Any] = {
    "visibility": "internal",
    "approvals": 2,
    "archived": False,
    "branches": ["main", "dev"],
    "people": [{"role": "read"}, {"role": "write"}],
}


def check(path: str, **keywords: Any) -> Check:
    return Check.model_validate({"path": path} | keywords)


@pytest.mark.parametrize(
    ("written", "passes"),
    [
        (check("visibility", const="internal"), True),
        (check("visibility", **{"in": ["private"]}), False),
        (check("visibility", glob=["inter*"]), True),
        (check("visibility", glob=["ext*", "priv*"]), False),
        (check("visibility", glob=["ext*", "inter*"]), True),  # any one of them
        (check("approvals", min=1, max=2), True),
        (check("approvals", min=3), False),
        (check("approvals", min=2), True),  # a bound is met by its own value
        (check("approvals", max=3), True),
        (check("archived", const=False), True),
        (check("archived", const=0), False),  # never the same as false
        (check("approvals", const=2.0), False),
        (check("branches", includes=["main"]), True),
        (check("branches", includes=["main", "release"]), False),
        (check("people[].role", **{"in": ["read", "write"]}), True),
        (check("people[].role", const="read"), False),
        (check("missing", const=1), False),
        (check("visibility", min=1), False),
        (check("visibility", max=1), False),  # a bound holds only on a number
        (check("visibility", const="internal", **{"in": ["internal", "private"]}), True),
        (check("visibility", const="internal", **{"in": ["private"]}), False),
        (check("approvals", min=1, max=0), False),  # 2 clears the min, but no value is both
        (check("approvals", min=3, max=2), False),  # 2 clears the max, but no value is both
        (check("approvals", max=1), False),
        (check("visibility", includes=["internal"]), False),  # includes holds only on a list
    ],
)
def test_every_keyword_must_hold_on_the_value(written: Check, passes: bool) -> None:
    assert holds(written, VALUES) is passes


@pytest.mark.parametrize(
    ("const", "value"),
    [(10**20, int("1" + "0" * 20)), (2.5, float("2.5")), ("ab", "".join(["a", "b"]))],
    ids=["a big int", "a float", "text"],
)
def test_a_value_is_its_const_by_equality_not_as_the_same_object(
    const: object, value: object
) -> None:
    assert value is not const
    assert holds(check("v", const=const), {"v": value})


CHECKS = [{"context": "ci/test", "app_id": 1}, {"context": "lint", "app_id": 15368}]


def test_some_holds_where_one_element_meets_every_condition_together() -> None:
    some = check(
        "checks", some=[{"path": "context", "const": "ci/test"}, {"path": "app_id", "const": 15368}]
    )
    assert not holds(some, {"checks": CHECKS})  # each condition met, but by different elements
    assert holds(some, {"checks": [*CHECKS, {"context": "ci/test", "app_id": 15368}]})


def test_some_fails_on_an_empty_list_where_every_element_passes() -> None:
    assert not holds(check("checks", some=[{"path": "app_id", "min": 1}]), {"checks": []})
    assert holds(check("checks[].app_id", min=1), {"checks": []})
    assert not holds(check("checks", some=[{"path": "app_id", "min": 1}]), {"checks": "x"})


def test_a_star_checks_each_field_present_and_holds_nothing_under_a_list() -> None:
    fields = {"a": "x", "b": "x"}
    assert holds(check("*", const="x"), fields)
    assert not holds(check("*", const="x"), fields | {"c": "y"})
    assert not holds(check("branches.*", const="main"), VALUES)


def test_brackets_need_every_element_and_hold_on_an_empty_list() -> None:
    writers = check("people[].role", const="write")
    assert holds(writers, VALUES | {"people": [{"role": "write"}]})
    assert not holds(writers, VALUES)
    nobody: dict[str, Any] = VALUES | {"people": []}
    assert holds(writers, nobody)

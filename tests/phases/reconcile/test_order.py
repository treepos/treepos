"""Ordering a plan: each step after what it needs, each chain in its own order, nothing lost."""

import pytest
from hypothesis import given
from hypothesis import strategies as st

from treepos.phases.reconcile.order import Step, in_order
from treepos.phases.reconcile.plan import Planned

KEYS = "abcdef"


def make(index: int, needs: str = "", provides: str = "") -> Step:
    def keyed(keys: str) -> frozenset[tuple[str, str]]:
        return frozenset(("toy", key) for key in keys)

    return Step(Planned("toy", index, None), keyed(needs), keyed(provides))


@st.composite
def plans(draw: st.DrawFn) -> list[list[Step]]:
    """Chains as a type makes them: each key provided once at most, and no loop of needs.

    Steps are numbered in an order that satisfies every need; each chain keeps that order, and
    the chains come in any order.
    """
    count = draw(st.integers(0, 12))
    provider = {key: draw(st.integers(-1, count - 1)) for key in KEYS}  # -1: already live
    steps = [
        make(
            i,
            needs="".join(k for k in KEYS if provider[k] < i and draw(st.booleans())),
            provides="".join(k for k in KEYS if provider[k] == i),
        )
        for i in range(count)
    ]
    chain_of = [draw(st.integers(0, 3)) for _ in steps]
    chains = [[s for s, c in zip(steps, chain_of, strict=True) if c == n] for n in range(4)]
    return draw(st.permutations(chains))


def operations(chains: list[list[Step]]) -> list[object]:
    return [planned.operation for planned in in_order(chains)]


def test_a_step_waits_for_what_another_chain_provides() -> None:
    assert operations([[make(0, needs="p")], [make(1, provides="p")]]) == [1, 0]


def test_a_need_nothing_in_the_plan_provides_is_taken_as_live() -> None:
    assert operations([[make(0, needs="x")], [make(1)]]) == [0, 1]


def needs(chains: list[list[Step]]) -> list[tuple[int, ...]]:
    return [planned.needs for planned in in_order(chains)]


def test_a_step_names_the_one_before_it_in_its_chain_and_each_that_provides_its_needs() -> None:
    chains = [[make(0, needs="p"), make(1)], [make(2, provides="p")], [make(3)]]
    assert operations(chains) == [2, 0, 1, 3]
    assert needs(chains) == [(), (0,), (1,), ()]


def test_where_nothing_waits_the_order_given_is_kept() -> None:
    assert operations([[make(2), make(0)], [make(1)]]) == [2, 0, 1]


def test_steps_waiting_on_each_other_are_a_bug_in_their_type_and_fail_loudly() -> None:
    with pytest.raises(ValueError, match="wait on each other"):
        in_order([[make(0, needs="b", provides="a")], [make(1, needs="a", provides="b")]])


def test_a_step_waiting_on_one_later_in_its_own_chain_fails_loudly_too() -> None:
    with pytest.raises(ValueError, match="wait on each other"):
        in_order([[make(0, needs="a"), make(1, provides="a")]])


@given(plans())
def test_every_step_is_kept_in_its_chains_order_and_after_what_it_needs(
    chains: list[list[Step]],
) -> None:
    steps = [s for chain in chains for s in chain]
    done = operations(chains)
    assert sorted(done, key=str) == sorted((s.planned.operation for s in steps), key=str)
    at = {operation: i for i, operation in enumerate(done)}
    for chain in chains:
        places = [at[s.planned.operation] for s in chain]
        assert places == sorted(places)
    for later in steps:
        for earlier in steps:
            if later.needs & earlier.provides:
                assert at[earlier.planned.operation] < at[later.planned.operation]
    position = {s.planned.operation: s for s in steps}
    for planned in in_order(chains):
        first = position[planned.operation]
        chain = next(c for c in chains if first in c)
        before = chain[: chain.index(first)]
        providers = {at[s.planned.operation] for s in steps if s.provides & first.needs}
        expected = providers | ({at[before[-1].planned.operation]} if before else set[int]())
        assert set(planned.needs) == expected

"""Former names: each an address, once, and never the name now, by the key that compares them."""

from treepos.framework.former_names import former


def test_former_names_are_their_addresses_in_the_order_written() -> None:
    assert former("api", ["Web", "old"], str.lower) == ("web", "old")


def test_the_name_now_by_the_key_is_no_former_name() -> None:
    assert former("api", ["API", "old"], str.lower) == ("old",)


def test_a_former_name_written_again_by_the_key_is_dropped() -> None:
    assert former("api", ["old", "Old", "web"], str.lower) == ("old", "web")

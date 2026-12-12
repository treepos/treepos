"""Why a result is a preview: the result format's reasons, once each, in its order."""

from treepos.pipeline.preview import RAW_TOKEN, preview


def test_a_reason_is_listed_once() -> None:
    assert preview([RAW_TOKEN, RAW_TOKEN]) == (RAW_TOKEN,)


def test_no_reason_is_no_preview() -> None:
    assert preview([]) == ()

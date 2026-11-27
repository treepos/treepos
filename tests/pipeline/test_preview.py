"""Why a result is a preview: the result format's reasons, once each, in its order."""

from treepos.pipeline.preview import RAW_TOKEN, SOURCES, preview


def test_reasons_are_listed_once_each_in_the_result_formats_order() -> None:
    assert preview([SOURCES, RAW_TOKEN, SOURCES]) == (RAW_TOKEN, SOURCES)


def test_no_reason_is_no_preview() -> None:
    assert preview([]) == ()

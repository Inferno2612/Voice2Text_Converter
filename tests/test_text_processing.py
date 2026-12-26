import pytest

from voice_detector.text_processing import Segment, join_segments, merge_text_parts, postprocess_text


def test_merge_removes_only_boundary_overlap():
    assert merge_text_parts(["привет как", "как дела сегодня"]) == "привет как дела сегодня"
    assert merge_text_parts(["один два три", "один два три", "три четыре"]) == "один два три четыре"


def test_merge_preserves_intentional_repetition_inside_fragment():
    assert merge_text_parts(["это очень очень важно"]) == "это очень очень важно"


def test_join_segments_adds_spaces_and_capital_letters():
    segments = [Segment("первый фрагмент", 0, 1), Segment("второй фрагмент", 1.1, 2)]
    assert join_segments(segments) == "Первый фрагмент второй фрагмент"


def test_join_segments_uses_long_pause_for_paragraph():
    segments = [Segment("первый абзац", 0, 1), Segment("второй абзац", 2.8, 4)]
    assert join_segments(segments) == "Первый абзац\n\nВторой абзац"


@pytest.mark.parametrize("raw,expected", [
    (" привет ,как дела?отлично . ", "Привет, как дела? Отлично."),
    ("первое предложение!второе предложение", "Первое предложение! Второе предложение"),
    (" новая строка \n ещё одна ", "Новая строка\nЕщё одна"),
])
def test_postprocessing(raw, expected):
    assert postprocess_text(raw) == expected

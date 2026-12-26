from voice_detector.themes import highlight_rgba, palette_for
from voice_detector.windows_effects import (
    DWMSBT_NONE,
    DWMSBT_TRANSIENTWINDOW,
    DWMWA_SYSTEMBACKDROP_TYPE,
    apply_dwm_effects,
)


def test_highlight_colors_match_theme():
    dark = highlight_rgba("dark")
    light = highlight_rgba("light")
    assert dark[2] > dark[1] > dark[0]
    assert light[1] > light[0] > light[2]
    assert 0 < dark[3] < 100
    assert 0 < light[3] < 100


def test_theme_text_contrast_direction():
    assert palette_for("dark").text.lightness() > 200
    assert palette_for("dark").window_bottom.lightness() < 60
    assert palette_for("light").text.lightness() < 60
    assert palette_for("light").window_top.lightness() > 200


def test_transparency_can_be_disabled_safely():
    calls = []
    def setter(hwnd, attribute, value):
        calls.append((hwnd, attribute, value))
        return 0
    assert apply_dwm_effects(42, True, False, setter) is False
    assert (42, DWMWA_SYSTEMBACKDROP_TYPE, DWMSBT_NONE) in calls
    calls.clear()
    assert apply_dwm_effects(42, False, True, setter) is True
    assert (42, DWMWA_SYSTEMBACKDROP_TYPE, DWMSBT_TRANSIENTWINDOW) in calls


def test_native_effect_failure_falls_back():
    def failing_setter(hwnd, attribute, value):
        return 1
    assert apply_dwm_effects(42, True, True, failing_setter) is False

from types import SimpleNamespace

import pytest

from voice_detector.hotkeys import GlobalHotkey, normalize_hotkey


def test_normalize_hotkey():
    assert normalize_hotkey("Control + Alt + Space") == "ctrl+alt+space"
    assert normalize_hotkey("Ctrl+Shift+V") == "ctrl+shift+v"
    with pytest.raises(ValueError):
        normalize_hotkey("ctrl+ctrl+a")


class FakeKeyboard:
    def __init__(self):
        self.pressed = set()

    @staticmethod
    def normalize_name(name):
        return name

    def is_pressed(self, key):
        return key in self.pressed


def test_hold_hotkey_press_and_release_edges():
    events = []
    manager = GlobalHotkey(lambda: events.append("down"), lambda: events.append("up"))
    manager._keyboard = FakeKeyboard()
    manager._target = "space"
    manager._modifiers = ["ctrl", "alt"]
    manager._keyboard.pressed = {"ctrl", "alt", "space"}
    event = SimpleNamespace(name="space", event_type="down")
    manager._on_event(event)
    manager._on_event(event)  # повтор от автоповтора клавиши
    manager._on_event(SimpleNamespace(name="space", event_type="up"))
    assert events == ["down", "up"]

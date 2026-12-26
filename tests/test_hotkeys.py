import sys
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


def test_health_checks_both_keyboard_listener_threads():
    manager = GlobalHotkey(lambda: None, lambda: None)
    listener = SimpleNamespace(
        listening=True,
        listening_thread=SimpleNamespace(is_alive=lambda: True),
        processing_thread=SimpleNamespace(is_alive=lambda: True),
    )
    manager._keyboard = SimpleNamespace(_listener=listener)
    manager._handler = object()
    manager.hotkey = "ctrl+alt+space"
    assert manager.is_healthy()
    listener.listening_thread = SimpleNamespace(is_alive=lambda: False)
    assert not manager.is_healthy()


def test_start_resets_dead_listener_before_registering(monkeypatch):
    listener = SimpleNamespace(
        listening=True,
        listening_thread=SimpleNamespace(is_alive=lambda: False),
    )
    keyboard = SimpleNamespace(
        _listener=listener,
        add_hotkey=lambda hotkey, callback, suppress: "handler",
        remove_hotkey=lambda handler: None,
    )
    monkeypatch.setitem(sys.modules, "keyboard", keyboard)
    manager = GlobalHotkey(lambda: None, lambda: None)

    manager.start("ctrl+alt+space", "toggle")

    assert listener.listening is False
    assert manager._handler == "handler"
    manager.stop()


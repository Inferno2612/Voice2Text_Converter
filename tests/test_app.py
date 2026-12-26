from types import SimpleNamespace
from unittest.mock import Mock

from PySide6.QtWidgets import QSystemTrayIcon

from voice_detector.app import VoiceDetectorApp
from voice_detector.hotkeys import HotkeyError


def app_shell():
    return SimpleNamespace(
        panel=Mock(),
        _hotkey_retry_timer=Mock(),
        _hotkey_watchdog=Mock(),
    )


def test_background_start_keeps_panel_hidden_and_delays_hotkey(monkeypatch):
    app = app_shell()
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True))

    VoiceDetectorApp.start(app, background=True)

    app.panel.show_panel.assert_not_called()
    app.panel.show_notice.assert_not_called()
    app._hotkey_retry_timer.start.assert_called_once_with(4000)
    app._hotkey_watchdog.start.assert_called_once_with()


def test_normal_start_shows_panel_and_registers_hotkey_immediately(monkeypatch):
    app = app_shell()
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True))

    VoiceDetectorApp.start(app)

    app.panel.show_panel.assert_called_once_with()
    app._hotkey_retry_timer.start.assert_called_once_with(0)
    app._hotkey_watchdog.start.assert_called_once_with()


def test_unhealthy_hotkey_is_registered_again():
    app = SimpleNamespace(
        hotkey=SimpleNamespace(is_healthy=Mock(return_value=False)),
        register_hotkey=Mock(),
    )

    VoiceDetectorApp._check_hotkey(app)

    app.register_hotkey.assert_called_once_with()


def test_healthy_hotkey_is_left_alone():
    app = SimpleNamespace(
        hotkey=SimpleNamespace(is_healthy=Mock(return_value=True)),
        register_hotkey=Mock(),
    )

    VoiceDetectorApp._check_hotkey(app)

    app.register_hotkey.assert_not_called()


def test_failed_hotkey_registration_is_retried():
    app = SimpleNamespace(
        _hotkey_retry_timer=Mock(),
        hotkey=SimpleNamespace(start=Mock(side_effect=HotkeyError("not ready"))),
        config=SimpleNamespace(hotkey="ctrl+alt+space", hotkey_mode="toggle"),
        panel=Mock(),
    )

    VoiceDetectorApp.register_hotkey(app)

    app.panel.set_error.assert_called_once_with("not ready")
    app._hotkey_retry_timer.start.assert_called_once_with(5000)

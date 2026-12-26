from types import SimpleNamespace
from unittest.mock import Mock

from PySide6.QtWidgets import QSystemTrayIcon

from voice_detector.app import VoiceDetectorApp


def test_background_start_keeps_panel_hidden(monkeypatch):
    app = SimpleNamespace(panel=Mock())
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True))

    VoiceDetectorApp.start(app, background=True)

    app.panel.show_panel.assert_not_called()
    app.panel.show_notice.assert_not_called()


def test_normal_start_shows_panel(monkeypatch):
    app = SimpleNamespace(panel=Mock())
    monkeypatch.setattr(QSystemTrayIcon, "isSystemTrayAvailable", staticmethod(lambda: True))

    VoiceDetectorApp.start(app)

    app.panel.show_panel.assert_called_once_with()

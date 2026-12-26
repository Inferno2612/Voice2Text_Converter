from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication


@dataclass(frozen=True, slots=True)
class ThemePalette:
    name: str
    window_top: QColor
    window_bottom: QColor
    border: QColor
    text: QColor
    muted: QColor
    input: QColor
    button: QColor
    button_hover: QColor
    accent: QColor
    danger: QColor


def palette_for(theme: str) -> ThemePalette:
    if theme == "dark":
        return ThemePalette(
            "dark", QColor(28, 32, 40, 222), QColor(17, 20, 27, 232),
            QColor(255, 255, 255, 55), QColor(242, 245, 249), QColor(174, 183, 195),
            QColor(8, 12, 18, 135), QColor(255, 255, 255, 20), QColor(255, 255, 255, 38),
            QColor(103, 153, 255), QColor(255, 112, 112),
        )
    return ThemePalette(
        "light", QColor(250, 252, 255, 224), QColor(232, 237, 243, 234),
        QColor(64, 76, 92, 45), QColor(27, 34, 44), QColor(89, 100, 115),
        QColor(255, 255, 255, 150), QColor(255, 255, 255, 70), QColor(255, 255, 255, 135),
        QColor(40, 103, 210), QColor(190, 48, 55),
    )


def highlight_rgba(theme: str) -> tuple[int, int, int, int]:
    return (75, 132, 235, 82) if theme == "dark" else (132, 184, 79, 88)


def css_color(color: QColor) -> str:
    return f"rgba({color.red()}, {color.green()}, {color.blue()}, {color.alpha()})"


def application_stylesheet(theme: str) -> str:
    p = palette_for(theme)
    return f"""
    QDialog, QMessageBox {{ background: {css_color(p.window_bottom)}; color: {css_color(p.text)}; }}
    QLabel {{ color: {css_color(p.text)}; background: transparent; }}
    QMenu {{
        background: {css_color(p.window_bottom)}; color: {css_color(p.text)};
        border: 1px solid {css_color(p.border)}; padding: 5px;
    }}
    QMenu::item {{ padding: 7px 24px; border-radius: 5px; }}
    QMenu::item:selected {{ background: {css_color(p.button_hover)}; }}
    QLineEdit, QTextEdit, QPlainTextEdit, QComboBox, QKeySequenceEdit {{
        color: {css_color(p.text)}; background: {css_color(p.input)};
        border: 1px solid {css_color(p.border)}; border-radius: 7px; padding: 6px;
        selection-background-color: {css_color(p.accent)};
    }}
    QComboBox::drop-down {{ border: none; width: 24px; }}
    QPushButton, QToolButton {{
        color: {css_color(p.text)}; background: {css_color(p.button)};
        border: 1px solid {css_color(p.border)}; border-radius: 7px; padding: 7px 11px;
    }}
    QPushButton:hover, QToolButton:hover {{ background: {css_color(p.button_hover)}; }}
    QPushButton:disabled, QToolButton:disabled {{ color: {css_color(p.muted)}; background: transparent; }}
    QCheckBox {{ color: {css_color(p.text)}; spacing: 8px; }}
    QToolTip {{
        color: {css_color(p.text)}; background: {css_color(p.window_bottom)};
        border: 1px solid {css_color(p.border)}; padding: 5px;
    }}
    QScrollArea {{ border: none; background: transparent; }}
    """


class ThemeManager(QObject):
    changed = Signal(str)

    def __init__(self, app: QApplication, mode: str = "system") -> None:
        super().__init__()
        self.app = app
        self.mode = mode
        self._current = ""
        hints = app.styleHints()
        if hasattr(hints, "colorSchemeChanged"):
            hints.colorSchemeChanged.connect(self._system_changed)
        self.apply(mode)

    def effective_theme(self) -> str:
        if self.mode in {"light", "dark"}:
            return self.mode
        hints = self.app.styleHints()
        if hasattr(hints, "colorScheme"):
            from PySide6.QtCore import Qt
            return "dark" if hints.colorScheme() == Qt.ColorScheme.Dark else "light"
        return "dark" if self.app.palette().color(QPalette.ColorRole.Window).lightness() < 128 else "light"

    def apply(self, mode: str | None = None) -> None:
        if mode is not None:
            self.mode = mode
        theme = self.effective_theme()
        if theme == self._current:
            return
        self._current = theme
        self.app.setStyleSheet(application_stylesheet(theme))
        self.changed.emit(theme)

    def _system_changed(self) -> None:
        if self.mode == "system":
            self.apply()

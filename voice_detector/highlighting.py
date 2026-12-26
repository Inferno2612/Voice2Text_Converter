from __future__ import annotations

from PySide6.QtCore import QElapsedTimer, QObject, QTimer
from PySide6.QtGui import QColor, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import QTextEdit

from .themes import highlight_rgba, palette_for


class StreamingHighlighter(QObject):
    """Изменяет только суффикс документа и использует один таймер затухания."""

    def __init__(self, editor: QTextEdit, theme: str = "dark") -> None:
        super().__init__()
        self.editor = editor
        self.theme = theme
        self._range: tuple[int, int] | None = None
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(80)
        self._timer.timeout.connect(self._fade)

    def set_theme(self, theme: str) -> None:
        self.theme = theme
        self.finish()

    def apply_update(self, text: str) -> None:
        self._timer.stop()
        self.clear_highlight()
        document = self.editor.document()
        old = self.editor.toPlainText()
        prefix = 0
        limit = min(len(old), len(text))
        while prefix < limit and old[prefix] == text[prefix]:
            prefix += 1
        if old == text:
            return
        cursor = QTextCursor(document)
        cursor.setPosition(prefix)
        cursor.setPosition(max(prefix, document.characterCount() - 1), QTextCursor.MoveMode.KeepAnchor)
        cursor.removeSelectedText()
        suffix = text[prefix:]
        if suffix:
            color = QColor(*highlight_rgba(self.theme))
            fmt = QTextCharFormat()
            fmt.setForeground(palette_for(self.theme).text)
            fmt.setBackground(color)
            cursor.insertText(suffix, fmt)
            self._range = (prefix, prefix + len(suffix))
            self._clock.start()
            self._timer.start()
        else:
            self._range = None
        self.editor.moveCursor(QTextCursor.MoveOperation.End)

    def clear_highlight(self) -> None:
        if self._range is None:
            return
        start, end = self._range
        if end <= self.editor.document().characterCount():
            cursor = QTextCursor(self.editor.document())
            cursor.setPosition(start)
            cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
            fmt = QTextCharFormat()
            fmt.setBackground(QColor(0, 0, 0, 0))
            cursor.mergeCharFormat(fmt)
        self._range = None

    def _fade(self) -> None:
        if self._range is None or not self._clock.isValid():
            self._timer.stop()
            return
        progress = min(1.0, self._clock.elapsed() / 1000.0)
        if progress >= 1.0:
            self._timer.stop()
            self.clear_highlight()
            return
        rgba = highlight_rgba(self.theme)
        color = QColor(rgba[0], rgba[1], rgba[2], round(rgba[3] * (1.0 - progress)))
        start, end = self._range
        cursor = QTextCursor(self.editor.document())
        cursor.setPosition(start)
        cursor.setPosition(end, QTextCursor.MoveMode.KeepAnchor)
        fmt = QTextCharFormat()
        fmt.setBackground(color)
        cursor.mergeCharFormat(fmt)

    def finish(self) -> None:
        self._timer.stop()
        self._range = None
        cursor = QTextCursor(self.editor.document())
        cursor.select(QTextCursor.SelectionType.Document)
        fmt = QTextCharFormat()
        fmt.setBackground(QColor(0, 0, 0, 0))
        fmt.setForeground(palette_for(self.theme).text)
        cursor.mergeCharFormat(fmt)

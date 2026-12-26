from PySide6.QtCore import QTimer
from PySide6.QtGui import QColor, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QTextEdit

from voice_detector.highlighting import StreamingHighlighter


def test_streaming_highlight_updates_text_and_fades(qapp):
    editor = QTextEdit()
    highlighter = StreamingHighlighter(editor, "dark")
    highlighter.apply_update("Привет")
    assert highlighter._timer.isActive()
    highlighter.apply_update("Привет мир")
    assert editor.toPlainText() == "Привет мир"
    assert highlighter._range == (6, 10)
    QTest.qWait(1150)
    assert not highlighter._timer.isActive()
    assert highlighter._range is None


def test_repeated_updates_do_not_accumulate_timers(qapp):
    editor = QTextEdit()
    highlighter = StreamingHighlighter(editor, "light")
    for index in range(40):
        highlighter.apply_update("слово " * (index + 1))
    assert len(highlighter.findChildren(QTimer)) == 1
    highlighter.finish()
    assert not highlighter._timer.isActive()
    assert editor.toPlainText().endswith("слово ")


def test_finalization_removes_background_without_changing_text(qapp):
    editor = QTextEdit()
    highlighter = StreamingHighlighter(editor, "dark")
    highlighter.apply_update("Новый фрагмент")
    highlighter.finish()
    assert editor.toPlainText() == "Новый фрагмент"
    cursor = QTextCursor(editor.document())
    cursor.select(QTextCursor.SelectionType.Document)
    assert cursor.charFormat().background().color() == QColor(0, 0, 0, 0)

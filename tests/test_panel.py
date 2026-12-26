from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest

from voice_detector.panel import DictationPanel
from voice_detector.state import DictationState
from voice_detector.themes import palette_for


def test_panel_keeps_text_when_hidden(qapp):
    panel = DictationPanel()
    panel.prepare_for_session()
    panel.set_final_text("Черновик с ручной правкой")
    panel.editor.moveCursor(panel.editor.textCursor().MoveOperation.End)
    panel.editor.insertPlainText("!")
    panel.hide()
    assert panel.text() == "Черновик с ручной правкой!"
    assert panel.copy_button.isEnabled()
    assert panel.save_button.isEnabled()
    panel.clear_text()
    assert not panel.copy_button.isEnabled()
    assert not panel.save_button.isEnabled()


def test_panel_changes_theme_without_recreating_editor(qapp):
    panel = DictationPanel()
    editor_id = id(panel.editor)
    panel.editor.setPlainText("Текст")
    panel.set_theme("light")
    panel.set_theme("dark")
    assert id(panel.editor) == editor_id
    assert panel.theme_name == "dark"
    cursor = QTextCursor(panel.editor.document())
    cursor.select(QTextCursor.SelectionType.Document)
    assert cursor.charFormat().foreground().color() == palette_for("dark").text


def test_window_controls_fade_without_layout_shift(qapp):
    panel = DictationPanel()
    size = panel.size()
    panel._animate_controls(True)
    QTest.qWait(180)
    assert panel.control_opacity.opacity() == 1.0
    assert panel.window_controls.isEnabled()
    panel._animate_controls(False)
    QTest.qWait(180)
    assert panel.control_opacity.opacity() == 0.0
    assert not panel.window_controls.isEnabled()
    assert panel.size() == size


def test_commands_are_icon_only_and_live_in_top_toolbar(qapp):
    panel = DictationPanel()
    panel.set_theme("dark")
    buttons = (
        panel.record_button,
        panel.copy_button,
        panel.save_button,
        panel.settings_button,
        panel.clear_button,
        panel.hide_button,
    )
    for button in buttons:
        assert button.text() == ""
        assert not button.icon().isNull()
        assert button.toolTip()
        assert button.parentWidget() is panel.toolbar
    assert panel.notice.isHidden()
    panel.notice.setText("Сообщение")
    assert not panel.notice.isHidden()
    panel.notice.clear()
    assert panel.notice.isHidden()


def test_recording_button_changes_to_stop_icon_without_text(qapp):
    panel = DictationPanel()
    panel.set_theme("dark")
    panel.prepare_for_session()
    panel.recording_started()
    assert panel.record_button.text() == ""
    assert panel.record_button.toolTip() == "Остановить запись"
    assert not panel.record_button.icon().isNull()


def test_long_text_wraps_without_horizontal_overflow_or_effect_cache(qapp):
    panel = DictationPanel()
    panel.set_theme("dark")
    panel.show()
    long_text = "\n\n".join(
        f"Абзац {index}: длинная расшифровка с несколькими строками, "
        f"которая должна оставаться внутри текстового поля. {'оченьдлинноеслово' * 3}"
        for index in range(80)
    )

    panel.prepare_for_session()
    panel.recording_started()
    panel.set_partial(long_text[: len(long_text) // 2])
    panel.processing_started()
    panel.set_final_text(long_text)
    QTest.qWait(120)

    assert panel.text() == long_text
    assert panel.editor.lineWrapMode() == panel.editor.LineWrapMode.WidgetWidth
    assert panel.editor.horizontalScrollBar().maximum() == 0
    assert panel.editor.verticalScrollBar().maximum() > 0
    ancestor = panel.editor
    while ancestor is not None:
        assert ancestor.graphicsEffect() is None
        ancestor = ancestor.parentWidget()
    image = panel.editor.viewport().grab()
    assert not image.isNull()
    assert image.size() == panel.editor.viewport().size()
    panel.close()


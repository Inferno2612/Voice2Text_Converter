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

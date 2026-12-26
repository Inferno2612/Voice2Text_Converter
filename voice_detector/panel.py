from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QEasingCurve, QPoint, QPropertyAnimation, Qt, QTimer, Signal, QByteArray, QSize
from PySide6.QtGui import QColor, QCloseEvent, QCursor, QGuiApplication, QIcon, QLinearGradient, QMouseEvent, QPainter, QPaintEvent, QPen, QPixmap, QShowEvent, QShortcut, QKeySequence, QTextCursor
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QSizePolicy,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .highlighting import StreamingHighlighter
from .state import DictationState, StateMachine
from .themes import ThemePalette, css_color, palette_for
from .windows_effects import apply_dwm_effects

ASSETS = Path(__file__).with_name("assets")


def icon(name: str, color: QColor | None = None) -> QIcon:
    path = ASSETS / f"{name}.svg"
    if color is None:
        return QIcon(str(path))
    svg = path.read_text(encoding="utf-8").replace("currentColor", color.name())
    pixmap = QPixmap(24, 24)
    pixmap.fill(Qt.GlobalColor.transparent)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    painter = QPainter(pixmap)
    renderer.render(painter)
    painter.end()
    return QIcon(pixmap)


class GlassFrame(QFrame):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.palette = palette_for("dark")
        self.setObjectName("glassFrame")

    def set_palette(self, palette: ThemePalette) -> None:
        self.palette = palette
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(1, 1, -1, -1)
        gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
        gradient.setColorAt(0.0, self.palette.window_top)
        gradient.setColorAt(1.0, self.palette.window_bottom)
        painter.setBrush(gradient)
        painter.setPen(QPen(self.palette.border, 1))
        painter.drawRoundedRect(rect, 14, 14)
        highlight = QColor(255, 255, 255, 18 if self.palette.name == "dark" else 80)
        painter.setPen(QPen(highlight, 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect.adjusted(2, 2, -2, -2), 12, 12)


class NoticeLabel(QLabel):
    """Сообщение не оставляет пустую строку, когда его нет."""

    def __init__(self) -> None:
        super().__init__()
        self.hide()

    def setText(self, text: str) -> None:
        super().setText(text)
        self.setVisible(bool(text))

    def clear(self) -> None:
        self.setText("")


class DictationPanel(QWidget):
    record_requested = Signal()
    stop_requested = Signal()
    settings_requested = Signal()
    save_requested = Signal()

    _STATUS = {
        DictationState.IDLE: "Готово",
        DictationState.RECORDING: "Запись",
        DictationState.PROCESSING: "Распознавание",
        DictationState.READY: "Готово",
        DictationState.ERROR: "Ошибка",
    }

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Голосовая панель")
        self.setWindowIcon(icon("app"))
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setMouseTracking(True)
        self.resize(780, 232)
        self.setMinimumSize(620, 190)
        self.machine = StateMachine()
        self.theme_name = "dark"
        self.transparency = True
        self._drag_origin: QPoint | None = None
        self._clock = QElapsedTimer()
        self._build_ui()
        self.highlighter = StreamingHighlighter(self.editor, self.theme_name)
        self._record_timer = QTimer(self)
        self._record_timer.setInterval(250)
        self._record_timer.timeout.connect(self._update_timer)
        self._notice_timer = QTimer(self)
        self._notice_timer.setSingleShot(True)
        self._notice_timer.timeout.connect(lambda: self.notice.clear())
        self._update_buttons()
        escape = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        escape.activated.connect(self.hide)
        minimize = QShortcut(QKeySequence("Ctrl+M"), self)
        minimize.activated.connect(self.showMinimized)

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)
        self.glass = GlassFrame()
        outer.addWidget(self.glass)
        # Не применяем QGraphicsEffect к контейнеру редактора: offscreen-кеш
        # эффекта оставляет устаревшие фрагменты текста при прокрутке и замене документа.
        layout = QVBoxLayout(self.glass)
        layout.setContentsMargins(16, 11, 16, 10)
        layout.setSpacing(8)

        self.toolbar = QWidget()
        top = QHBoxLayout(self.toolbar)
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(5)
        self.status_dot = QLabel("●")
        self.status_dot.setFixedWidth(14)
        self.status_label = QLabel("Готово")
        self.status_label.setObjectName("statusLabel")
        self.timer_label = QLabel("00:00")
        self.timer_label.setObjectName("timerLabel")
        top.addWidget(self.status_dot)
        top.addWidget(self.status_label)
        top.addSpacing(4)
        top.addWidget(self.timer_label)
        self.activity = QProgressBar()
        self.activity.setRange(0, 0)
        self.activity.setTextVisible(False)
        self.activity.setFixedSize(88, 8)
        self.activity.setToolTip("Подготовка модели или финальная обработка")
        self.activity.hide()
        top.addWidget(self.activity)
        top.addStretch(1)

        self.record_button = self._make_tool_button("mic", "Начать запись")
        self.record_button.clicked.connect(self._record_clicked)
        self.copy_button = self._make_tool_button("copy", "Копировать текст")
        self.copy_button.clicked.connect(self._copy)
        self.save_button = self._make_tool_button("save", "Сохранить в Obsidian")
        self.save_button.clicked.connect(self.save_requested)
        self.settings_button = self._make_tool_button("settings", "Настройки")
        self.settings_button.clicked.connect(self.settings_requested)
        self.clear_button = self._make_tool_button("clear", "Очистить текст")
        self.clear_button.clicked.connect(self.clear_text)
        self.hide_button = self._make_tool_button("hide", "Скрыть панель в трей")
        self.hide_button.clicked.connect(self.hide)
        for button in (
            self.record_button,
            self.copy_button,
            self.save_button,
            self.settings_button,
            self.clear_button,
            self.hide_button,
        ):
            top.addWidget(button)

        self.window_controls = QWidget()
        controls_layout = QHBoxLayout(self.window_controls)
        controls_layout.setContentsMargins(4, 0, 0, 0)
        controls_layout.setSpacing(4)
        self.minimize_button = self._make_tool_button("minimize", "Свернуть (Ctrl+M)")
        self.minimize_button.clicked.connect(self.showMinimized)
        self.close_button = self._make_tool_button("close", "Скрыть в трей (Esc)")
        self.close_button.clicked.connect(self.hide)
        controls_layout.addWidget(self.minimize_button)
        controls_layout.addWidget(self.close_button)
        top.addWidget(self.window_controls)
        layout.addWidget(self.toolbar)

        self.control_opacity = QGraphicsOpacityEffect(self.window_controls)
        self.window_controls.setGraphicsEffect(self.control_opacity)
        self.control_opacity.setOpacity(0.0)
        self.window_controls.setEnabled(False)
        self.control_animation = QPropertyAnimation(self.control_opacity, b"opacity", self)
        self.control_animation.setDuration(140)
        self.control_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.control_animation.finished.connect(self._disable_invisible_controls)

        self.editor = QTextEdit()
        self.editor.setObjectName("dictationText")
        self.editor.setPlaceholderText("Нажмите глобальный хоткей и начните говорить…")
        self.editor.setAcceptRichText(False)
        self.editor.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self.editor.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.editor.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.editor.textChanged.connect(self._update_buttons)
        layout.addWidget(self.editor, 1)

        self.notice = NoticeLabel()
        self.notice.setObjectName("noticeLabel")
        layout.addWidget(self.notice)

    @staticmethod
    def _make_tool_button(icon_name: str, tooltip: str) -> QToolButton:
        button = QToolButton()
        button.setIcon(icon(icon_name))
        button.setIconSize(QSize(19, 19))
        button.setToolTip(tooltip)
        button.setAccessibleName(tooltip)
        button.setFixedSize(32, 32)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        return button

    def _record_clicked(self) -> None:
        if self.machine.state == DictationState.RECORDING:
            self.stop_requested.emit()
        elif self.machine.state in {DictationState.IDLE, DictationState.READY, DictationState.ERROR}:
            self.record_requested.emit()

    def _copy(self) -> None:
        text = self.editor.toPlainText()
        if text.strip():
            QGuiApplication.clipboard().setText(text)
            self.show_notice("Текст скопирован.")

    def clear_text(self) -> None:
        if self.machine.state not in {DictationState.RECORDING, DictationState.PROCESSING}:
            self.highlighter.finish()
            self.editor.clear()
            self.notice.clear()
            self._update_buttons()

    def set_theme(self, theme: str) -> None:
        self.theme_name = theme
        p = palette_for(theme)
        for button, name in (
            (self.record_button, "stop" if self.machine.state == DictationState.RECORDING else "mic"),
            (self.copy_button, "copy"),
            (self.save_button, "save"),
            (self.settings_button, "settings"),
            (self.clear_button, "clear"),
            (self.hide_button, "hide"),
            (self.minimize_button, "minimize"),
            (self.close_button, "close"),
        ):
            color = p.danger if button is self.record_button and self.machine.state == DictationState.RECORDING else p.text
            button.setIcon(icon(name, color))
        self.glass.set_palette(p)
        self.highlighter.set_theme(theme)
        self.setStyleSheet(f"""
            #statusLabel {{ font-weight: 600; color: {css_color(p.text)}; }}
            #timerLabel, #noticeLabel {{ color: {css_color(p.muted)}; }}
            #dictationText {{
                color: {css_color(p.text)}; background: {css_color(p.input)};
                border: 1px solid {css_color(p.border)}; border-radius: 10px; padding: 10px;
                font-size: 15px; selection-background-color: {css_color(p.accent)};
            }}
            QToolButton {{
                color: {css_color(p.text)}; background: {css_color(p.button)};
                border: 1px solid {css_color(p.border)}; border-radius: 7px; padding: 0;
            }}
            QToolButton:hover {{ background: {css_color(p.button_hover)}; }}
            QToolButton:disabled {{ color: {css_color(p.muted)}; background: transparent; }}
            QProgressBar {{ background: {css_color(p.input)}; border: none; border-radius: 4px; }}
            QProgressBar::chunk {{ background: {css_color(p.accent)}; border-radius: 4px; }}
        """)
        self._apply_status_color()
        if self.isVisible():
            self._apply_native_effects()

    def set_transparency(self, enabled: bool) -> None:
        self.transparency = enabled
        self._apply_native_effects()

    def _apply_native_effects(self) -> None:
        apply_dwm_effects(int(self.winId()), self.theme_name == "dark", self.transparency)

    def _set_state(self, state: DictationState) -> None:
        self.machine.transition(state)
        self.status_label.setText(self._STATUS[state])
        self.activity.setVisible(state == DictationState.PROCESSING)
        self.editor.setReadOnly(state in {DictationState.RECORDING, DictationState.PROCESSING})
        recording = state == DictationState.RECORDING
        record_tooltip = "Остановить запись" if recording else "Начать запись"
        self.record_button.setIcon(icon("stop" if recording else "mic", palette_for(self.theme_name).danger if recording else palette_for(self.theme_name).text))
        self.record_button.setToolTip(record_tooltip)
        self.record_button.setAccessibleName(record_tooltip)
        self.record_button.setEnabled(state != DictationState.PROCESSING)
        self.clear_button.setEnabled(state not in {DictationState.RECORDING, DictationState.PROCESSING})
        self._apply_status_color()
        self._update_buttons()

    def _apply_status_color(self) -> None:
        p = palette_for(self.theme_name)
        color = p.muted
        if self.machine.state == DictationState.RECORDING:
            color = p.danger
        elif self.machine.state == DictationState.PROCESSING:
            color = p.accent
        elif self.machine.state == DictationState.READY:
            color = QColor(91, 174, 116) if self.theme_name == "light" else QColor(119, 205, 145)
        self.status_dot.setStyleSheet(f"color: {color.name()};")

    def prepare_for_session(self) -> None:
        if self.machine.state != DictationState.IDLE:
            self.machine.transition(DictationState.IDLE)
        self.activity.setRange(0, 0)
        self.highlighter.finish()
        self.editor.clear()
        self.notice.setText("Подготовка модели и микрофона…")
        self.timer_label.setText("00:00")
        self._set_state(DictationState.PROCESSING)

    def recording_started(self) -> None:
        self._set_state(DictationState.RECORDING)
        self.notice.clear()
        self._clock.start()
        self._record_timer.start()

    def set_partial(self, text: str) -> None:
        if self.machine.state == DictationState.RECORDING:
            self.highlighter.apply_update(text)

    def processing_started(self) -> None:
        if self.machine.state == DictationState.RECORDING:
            self._record_timer.stop()
            self.activity.setRange(0, 0)
            self._set_state(DictationState.PROCESSING)
            self.notice.setText("Выполняется финальная расшифровка…")

    def set_download_progress(self, value: int) -> None:
        if self.machine.state == DictationState.PROCESSING:
            self.activity.setRange(0, 100)
            self.activity.setValue(value)

    def set_final_text(self, text: str) -> None:
        self._record_timer.stop()
        self.editor.setPlainText(text)
        self.highlighter.finish()
        # Полная перерисовка документа после замены потокового варианта финальным.
        self.editor.document().markContentsDirty(0, self.editor.document().characterCount())
        self.editor.viewport().update()
        self.editor.moveCursor(QTextCursor.MoveOperation.End)
        self.editor.ensureCursorVisible()
        self._set_state(DictationState.READY)
        self.notice.setText("Текст можно редактировать, копировать и сохранять.")

    def set_error(self, message: str) -> None:
        self._record_timer.stop()
        self.highlighter.finish()
        if self.machine.state != DictationState.ERROR:
            self._set_state(DictationState.ERROR)
        self.notice.setText(message)

    def session_cancelled(self) -> None:
        self._record_timer.stop()
        self.highlighter.finish()
        self.editor.clear()
        self._set_state(DictationState.IDLE)
        self.notice.setText("Запись отменена.")

    def show_notice(self, message: str) -> None:
        self.notice.setText(message)
        self._notice_timer.start(3500)

    def show_panel(self) -> None:
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        if screen:
            area = screen.availableGeometry()
            x = area.x() + (area.width() - self.width()) // 2
            y = area.y() + area.height() - self.height() - 24
            self.move(max(area.x(), x), max(area.y(), y))
        self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()
        self._apply_native_effects()

    def text(self) -> str:
        return self.editor.toPlainText()

    def _update_buttons(self) -> None:
        has_text = bool(self.editor.toPlainText().strip())
        editable = self.machine.state not in {DictationState.RECORDING, DictationState.PROCESSING}
        self.copy_button.setEnabled(has_text and editable)
        self.save_button.setEnabled(has_text and editable)
        self.clear_button.setEnabled(has_text and editable)

    def _update_timer(self) -> None:
        seconds = self._clock.elapsed() // 1000
        self.timer_label.setText(f"{seconds // 60:02d}:{seconds % 60:02d}")

    def _animate_controls(self, visible: bool) -> None:
        if visible:
            self.window_controls.setEnabled(True)
        self.control_animation.stop()
        self.control_animation.setStartValue(self.control_opacity.opacity())
        self.control_animation.setEndValue(1.0 if visible else 0.0)
        self.control_animation.start()

    def _disable_invisible_controls(self) -> None:
        if self.control_opacity.opacity() == 0:
            self.window_controls.setEnabled(False)

    def enterEvent(self, event) -> None:
        self._animate_controls(True)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._animate_controls(False)
        super().leaveEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_origin = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_origin is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_origin)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._drag_origin = None
        super().mouseReleaseEvent(event)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        self._apply_native_effects()

    def closeEvent(self, event: QCloseEvent) -> None:
        event.ignore()
        self.hide()

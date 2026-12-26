from __future__ import annotations

import logging

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QAction, QCursor
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from .config import AppConfig, ConfigStore
from .hotkeys import GlobalHotkey, HotkeyError
from .obsidian import ObsidianError, ObsidianStorage
from .panel import DictationPanel, icon
from .settings import SettingsDialog
from .state import DictationState
from .themes import ThemeManager
from .worker import DictationWorker

log = logging.getLogger(__name__)


class HotkeyBridge(QObject):
    pressed = Signal()
    released = Signal()


class VoiceDetectorApp(QObject):
    def __init__(self, qt_app: QApplication) -> None:
        super().__init__()
        self.qt_app = qt_app
        self.qt_app.setQuitOnLastWindowClosed(False)
        self.store = ConfigStore()
        self.config = self.store.load()
        self.themes = ThemeManager(qt_app, self.config.theme)
        self.panel = DictationPanel()
        self.panel.set_theme(self.themes.effective_theme())
        self.panel.set_transparency(self.config.transparency)
        self.storage = ObsidianStorage()
        self.detected_language: str | None = None
        self._accepting_stop = False
        self.worker = DictationWorker()
        self.bridge = HotkeyBridge()
        self.hotkey = GlobalHotkey(self.bridge.pressed.emit, self.bridge.released.emit)
        self._cleaned = False
        self._build_tray()
        self._connect()
        self._hotkey_retry_timer = QTimer(self)
        self._hotkey_retry_timer.setSingleShot(True)
        self._hotkey_retry_timer.timeout.connect(self.register_hotkey)
        self._hotkey_watchdog = QTimer(self)
        self._hotkey_watchdog.setInterval(5000)
        self._hotkey_watchdog.timeout.connect(self._check_hotkey)
        self.qt_app.aboutToQuit.connect(self.cleanup)

    def _build_tray(self) -> None:
        self.tray = QSystemTrayIcon(icon("app"), self.qt_app)
        self.tray.setToolTip("Голосовая панель — локальная диктовка")
        menu = QMenu()
        show_action = QAction("Показать панель", menu)
        show_action.triggered.connect(self.panel.show_panel)
        record_action = QAction("Начать / остановить запись", menu)
        record_action.triggered.connect(self.hotkey_pressed)
        settings_action = QAction("Настройки", menu)
        settings_action.triggered.connect(self.show_settings)
        quit_action = QAction("Выход", menu)
        quit_action.triggered.connect(self.shutdown)
        menu.addAction(show_action)
        menu.addAction(record_action)
        menu.addSeparator()
        menu.addAction(settings_action)
        menu.addSeparator()
        menu.addAction(quit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    def _connect(self) -> None:
        self.bridge.pressed.connect(self.hotkey_pressed)
        self.bridge.released.connect(self.hotkey_released)
        self.panel.record_requested.connect(self.start_session)
        self.panel.stop_requested.connect(self.stop_session)
        self.panel.settings_requested.connect(self.show_settings)
        self.panel.save_requested.connect(self.save_obsidian)
        self.themes.changed.connect(self.panel.set_theme)
        self.worker.recording_started.connect(self._recording_started)
        self.worker.partial_text.connect(self.panel.set_partial)
        self.worker.processing_started.connect(self._processing_started)
        self.worker.final_text.connect(self._final_text)
        self.worker.no_speech.connect(self.panel.set_error)
        self.worker.cancelled.connect(self._cancelled)
        self.worker.error.connect(self._worker_error)
        self.worker.status.connect(self.panel.notice.setText)
        self.worker.download_progress.connect(self.panel.set_download_progress)

    def start(self, background: bool = False) -> None:
        tray_available = QSystemTrayIcon.isSystemTrayAvailable()
        if not background or not tray_available:
            self.panel.show_panel()
        if not tray_available:
            self.panel.show_notice("Системный трей недоступен; не закрывайте последнее окно через диспетчер задач.")
        # Во время входа в Windows служба ввода ещё может быть не готова.
        self._hotkey_retry_timer.start(4000 if background else 0)
        self._hotkey_watchdog.start()

    def _check_hotkey(self) -> None:
        if self.hotkey.is_healthy():
            return
        log.warning("Слушатель хоткея не активен; выполняется повторная регистрация")
        self.register_hotkey()

    def register_hotkey(self) -> None:
        self._hotkey_retry_timer.stop()
        try:
            self.hotkey.start(self.config.hotkey, self.config.hotkey_mode)
            log.info("Зарегистрирован хоткей %s, режим %s", self.config.hotkey, self.config.hotkey_mode)
        except HotkeyError as exc:
            log.error("%s", exc)
            self.panel.set_error(str(exc))
            self._hotkey_retry_timer.start(5000)

    def hotkey_pressed(self) -> None:
        state = self.panel.machine.state
        if state == DictationState.RECORDING:
            if self.config.hotkey_mode == "toggle":
                self.stop_session()
        elif state in {DictationState.IDLE, DictationState.READY, DictationState.ERROR}:
            self.start_session()
        elif state == DictationState.PROCESSING and self._accepting_stop:
            self.stop_session()

    def hotkey_released(self) -> None:
        if self.config.hotkey_mode == "hold":
            if self.panel.machine.state == DictationState.RECORDING:
                self.stop_session()
            elif self.panel.machine.state == DictationState.PROCESSING and self._accepting_stop:
                self.stop_session()

    def start_session(self) -> None:
        if self.worker.busy:
            self.panel.show_notice("Дождитесь завершения предыдущей обработки.")
            return
        self.panel.show_panel()
        self.detected_language = None
        self.panel.prepare_for_session()
        self._accepting_stop = True
        self.worker.start(self.config)

    def stop_session(self) -> None:
        if not self.worker.busy or not self._accepting_stop:
            return
        self._accepting_stop = False
        self.panel.processing_started()
        self.panel.notice.setText("Остановка записи и финальная обработка…")
        self.worker.stop()

    def _recording_started(self) -> None:
        self._accepting_stop = True
        self.panel.recording_started()

    def _processing_started(self) -> None:
        self._accepting_stop = False
        self.panel.processing_started()

    def _cancelled(self) -> None:
        self._accepting_stop = False
        self.panel.session_cancelled()

    def _final_text(self, text: str, language: str) -> None:
        self._accepting_stop = False
        self.detected_language = language
        self.panel.set_final_text(text)

    def _worker_error(self, message: str) -> None:
        self._accepting_stop = False
        log.error("Ошибка показана пользователю: %s", message)
        self.panel.set_error(message)
        self.panel.show_panel()

    def show_settings(self) -> None:
        if self.worker.busy:
            self.panel.show_notice("Остановите запись и дождитесь обработки перед изменением настроек.")
            return
        dialog = SettingsDialog(self.config, self.panel)
        dialog.config_saved.connect(self.apply_config)
        dialog.exec()

    def apply_config(self, config: AppConfig) -> None:
        self.config = config.validated()
        try:
            self.store.save(self.config)
        except OSError as exc:
            QMessageBox.warning(self.panel, "Настройки", f"Не удалось сохранить конфигурацию: {exc}")
        self.themes.apply(self.config.theme)
        self.panel.set_theme(self.themes.effective_theme())
        self.panel.set_transparency(self.config.transparency)
        self.register_hotkey()
        self.panel.show_notice("Настройки применены.")

    def save_obsidian(self) -> None:
        text = self.panel.text()
        if not text.strip():
            return
        try:
            path = self.storage.save(text, self.config, language=self.detected_language or self.config.language)
            self.panel.show_notice(f"Сохранено: {path.name}")
            log.info("Заметка сохранена: %s", path)
        except ObsidianError as exc:
            self.panel.show_notice(str(exc))
            QMessageBox.warning(self.panel, "Сохранение в Obsidian", str(exc))

    def _tray_activated(self, reason) -> None:
        if reason in {QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick}:
            self.panel.show_panel()

    def shutdown(self) -> None:
        self.cleanup()
        self.qt_app.quit()

    def cleanup(self) -> None:
        if self._cleaned:
            return
        self._cleaned = True
        self._hotkey_retry_timer.stop()
        self._hotkey_watchdog.stop()
        self.hotkey.stop()
        self.worker.shutdown()
        self.tray.hide()

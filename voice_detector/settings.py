from __future__ import annotations

from pathlib import Path

import sounddevice as sd
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from .config import AppConfig
from .hotkeys import normalize_hotkey


class SettingsDialog(QDialog):
    config_saved = Signal(object)

    def __init__(self, config: AppConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Настройки голосовой панели")
        self.setModal(True)
        self.resize(590, 680)
        self._config = config
        root_layout = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        self.form = QFormLayout(content)
        self.form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        self.form.setHorizontalSpacing(18)
        self.form.setVerticalSpacing(12)
        scroll.setWidget(content)
        root_layout.addWidget(scroll, 1)

        microphone_row = QWidget()
        microphone_layout = QHBoxLayout(microphone_row)
        microphone_layout.setContentsMargins(0, 0, 0, 0)
        self.microphone = QComboBox()
        self.refresh_button = QPushButton("Обновить")
        self.refresh_button.clicked.connect(self.refresh_microphones)
        microphone_layout.addWidget(self.microphone, 1)
        microphone_layout.addWidget(self.refresh_button)
        self.form.addRow("Входной микрофон", microphone_row)

        self.language = QComboBox()
        for label, value in (("Русский", "ru"), ("English", "en"), ("Определять автоматически", "auto")):
            self.language.addItem(label, value)
        self.form.addRow("Язык распознавания", self.language)

        self.model = QComboBox()
        for value in ("small", "medium", "large-v3"):
            self.model.addItem(value, value)
        self.form.addRow("Модель Whisper", self.model)

        self.device = QComboBox()
        for label, value in (("Автоматически", "auto"), ("CPU", "cpu"), ("CUDA", "cuda")):
            self.device.addItem(label, value)
        self.form.addRow("Устройство вычислений", self.device)

        self.hotkey = QKeySequenceEdit()
        self.hotkey.setToolTip("Нажмите поле, затем новое сочетание клавиш")
        self.form.addRow("Глобальный хоткей", self.hotkey)

        self.hotkey_mode = QComboBox()
        self.hotkey_mode.addItem("Переключение", "toggle")
        self.hotkey_mode.addItem("Удержание", "hold")
        self.form.addRow("Режим записи", self.hotkey_mode)

        self.theme = QComboBox()
        for label, value in (("Системная", "system"), ("Светлая", "light"), ("Тёмная", "dark")):
            self.theme.addItem(label, value)
        self.form.addRow("Тема", self.theme)

        self.transparency = QCheckBox("Размытие и полупрозрачный фон Windows 11")
        self.form.addRow("Эффекты прозрачности", self.transparency)

        root_row = QWidget()
        root_layout_row = QHBoxLayout(root_row)
        root_layout_row.setContentsMargins(0, 0, 0, 0)
        self.obsidian_root = QLineEdit()
        self.obsidian_root.setPlaceholderText("Например, D:\\Notes\\MyVault")
        browse = QPushButton("Выбрать…")
        browse.clicked.connect(self._browse)
        root_layout_row.addWidget(self.obsidian_root, 1)
        root_layout_row.addWidget(browse)
        self.form.addRow("Корневая папка Obsidian", root_row)

        self.subfolder = QLineEdit()
        self.form.addRow("Подпапка для заметок", self.subfolder)

        self.obsidian_mode = QComboBox()
        self.obsidian_mode.addItem("Отдельные заметки", "separate")
        self.obsidian_mode.addItem("Ежедневная заметка", "daily")
        self.form.addRow("Режим сохранения", self.obsidian_mode)

        note = QLabel("Настройки хранятся в %APPDATA%\\VoiceDetector\\config.json. Модель скачивается только при первом использовании.")
        note.setWordWrap(True)
        self.form.addRow(note)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("Сохранить")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Отмена")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        root_layout.addWidget(buttons)
        self.refresh_microphones()
        self._load(config)

    @staticmethod
    def _select(combo: QComboBox, value) -> None:
        index = combo.findData(value)
        combo.setCurrentIndex(max(0, index))

    def _load(self, config: AppConfig) -> None:
        self._select(self.microphone, config.microphone)
        self._select(self.language, config.language)
        self._select(self.model, config.model)
        self._select(self.device, config.compute_device)
        sequence = QKeySequence(config.hotkey, QKeySequence.SequenceFormat.PortableText)
        self.hotkey.setKeySequence(sequence)
        self._select(self.hotkey_mode, config.hotkey_mode)
        self._select(self.theme, config.theme)
        self.transparency.setChecked(config.transparency)
        self.obsidian_root.setText(config.obsidian_root)
        self.subfolder.setText(config.obsidian_subfolder)
        self._select(self.obsidian_mode, config.obsidian_mode)

    def refresh_microphones(self) -> None:
        selected = self.microphone.currentData() if self.microphone.count() else self._config.microphone
        self.microphone.clear()
        self.microphone.addItem("Системный по умолчанию", None)
        try:
            devices = sd.query_devices()
            for index, device in enumerate(devices):
                if int(device.get("max_input_channels", 0)) > 0:
                    self.microphone.addItem(f"{index}: {device['name']}", index)
            self._select(self.microphone, selected)
        except (sd.PortAudioError, OSError) as exc:
            QMessageBox.warning(self, "Микрофоны", f"Не удалось получить список устройств: {exc}")

    def _browse(self) -> None:
        directory = QFileDialog.getExistingDirectory(self, "Корневая папка Obsidian", self.obsidian_root.text())
        if directory:
            self.obsidian_root.setText(directory)

    def result_config(self) -> AppConfig:
        return AppConfig(
            microphone=self.microphone.currentData(),
            language=self.language.currentData(),
            model=self.model.currentData(),
            compute_device=self.device.currentData(),
            hotkey=normalize_hotkey(self.hotkey.keySequence().toString(QKeySequence.SequenceFormat.PortableText)),
            hotkey_mode=self.hotkey_mode.currentData(),
            theme=self.theme.currentData(),
            transparency=self.transparency.isChecked(),
            obsidian_root=self.obsidian_root.text().strip(),
            obsidian_subfolder=self.subfolder.text().strip(),
            obsidian_mode=self.obsidian_mode.currentData(),
        )

    def accept(self) -> None:
        try:
            config = self.result_config()
            if not self.hotkey.keySequence().toString():
                raise ValueError("Задайте глобальный хоткей.")
            if not config.obsidian_subfolder:
                raise ValueError("Укажите подпапку для голосовых заметок.")
            relative = Path(config.obsidian_subfolder)
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("Подпапка должна быть относительной и не содержать «..».")
            if config.obsidian_root:
                root = Path(config.obsidian_root).expanduser()
                if not root.is_dir():
                    raise ValueError("Корневая папка Obsidian не существует или недоступна.")
        except ValueError as exc:
            QMessageBox.warning(self, "Проверьте настройки", str(exc))
            return
        self.config_saved.emit(config)
        super().accept()

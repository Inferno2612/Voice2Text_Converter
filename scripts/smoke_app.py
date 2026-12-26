"""Дымовой запуск без микрофона и скачивания модели."""
from __future__ import annotations

import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from voice_detector.app import VoiceDetectorApp


def main() -> None:
    app = QApplication([])
    app.setApplicationName("Voice Detector Smoke Test")
    app.setFont(QFont("Segoe UI", 10))
    controller = VoiceDetectorApp(app)
    controller.start()
    output = Path(__file__).resolve().parents[1] / ".test-artifacts"
    output.mkdir(exist_ok=True)
    controller.panel.prepare_for_session()
    controller.panel.recording_started()
    controller.panel.set_partial("Проверка потоковой расшифровки")
    controller.panel.processing_started()
    controller.panel.set_final_text("Проверка потоковой расшифровка завершена.")

    def capture() -> None:
        for theme in ("light", "dark"):
            controller.panel.set_theme(theme)
            app.processEvents()
            image = controller.panel.grab()
            if not image.save(str(output / f"panel-{theme}.png")):
                raise RuntimeError(f"Не удалось сохранить panel-{theme}.png")
        print("SMOKE_OK: приложение создано, панель показана, светлая и тёмная темы отрисованы")
        controller.shutdown()

    QTimer.singleShot(200, capture)
    QTimer.singleShot(5000, app.quit)
    raise SystemExit(app.exec())


if __name__ == "__main__":
    main()

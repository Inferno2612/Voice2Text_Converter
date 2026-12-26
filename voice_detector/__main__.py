from __future__ import annotations

import argparse
import sys

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QMessageBox

from .app import VoiceDetectorApp
from .instance_guard import SingleInstanceGuard
from .paths import configure_logging


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Локальная голосовая панель")
    parser.add_argument(
        "--background",
        action="store_true",
        help="запуститься в системном трее, не открывая панель",
    )
    args = parser.parse_args(argv)
    configure_logging()
    qt_app = QApplication([sys.argv[0]])
    qt_app.setApplicationName("Voice Detector")
    qt_app.setApplicationDisplayName("Голосовая панель")
    qt_app.setOrganizationName("VoiceDetector")
    qt_app.setFont(QFont("Segoe UI", 10))
    guard = SingleInstanceGuard()
    if not guard.acquired:
        QMessageBox.information(
            None,
            "Голосовая панель",
            "Приложение уже запущено. Проверьте значок в системном трее или откройте панель хоткеем.",
        )
        return 0
    try:
        application = VoiceDetectorApp(qt_app)
        application.start(background=args.background)
        return qt_app.exec()
    finally:
        guard.release()


if __name__ == "__main__":
    raise SystemExit(main())

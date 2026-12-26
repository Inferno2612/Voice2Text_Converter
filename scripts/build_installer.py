from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib


ROOT = Path(__file__).resolve().parents[1]


def generate_icon() -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer

    image = QImage(256, 256, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    renderer = QSvgRenderer(str(ROOT / "voice_detector" / "assets" / "app.svg"))
    painter = QPainter(image)
    renderer.render(painter)
    painter.end()
    target = ROOT / "packaging" / "app.ico"
    if not image.save(str(target)):
        raise RuntimeError(f"Не удалось создать {target}")


def find_makensis() -> Path:
    candidates = []
    if nsis_home := os.environ.get("NSIS_HOME"):
        candidates.extend((Path(nsis_home) / "Bin" / "makensis.exe", Path(nsis_home) / "makensis.exe"))
    if executable := shutil.which("makensis"):
        candidates.append(Path(executable))
    candidates.extend((ROOT / ".build-tools").glob("nsis-*/Bin/makensis.exe"))
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise RuntimeError("NSIS не найден. Установите NSIS 3 или задайте NSIS_HOME.")


def main() -> None:
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    generate_icon()
    build_environment = os.environ.copy()
    build_environment["PYINSTALLER_CONFIG_DIR"] = str(ROOT / ".build-tools" / "pyinstaller")
    subprocess.run(
        [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "packaging/VoiceDetector.spec"],
        cwd=ROOT,
        env=build_environment,
        check=True,
    )
    subprocess.run([str(find_makensis()), "/V2", "packaging/VoiceDetector.nsi"], cwd=ROOT, check=True)
    installer = ROOT / "dist" / f"VoiceDetector-Setup-{version}.exe"
    if not installer.is_file():
        raise RuntimeError("Установщик не был создан.")
    print(f"INSTALLER={installer}")


if __name__ == "__main__":
    main()

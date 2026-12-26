from __future__ import annotations

import threading
from datetime import datetime
from pathlib import Path

from .config import AppConfig


class ObsidianError(RuntimeError):
    pass


class ObsidianStorage:
    """Файловое сохранение заметок без API и запущенного Obsidian."""

    def __init__(self) -> None:
        self._lock = threading.Lock()

    @staticmethod
    def target_directory(config: AppConfig) -> Path:
        if not config.obsidian_root.strip():
            raise ObsidianError("Укажите корневую папку Obsidian в настройках.")
        root = Path(config.obsidian_root).expanduser()
        if not root.exists() or not root.is_dir():
            raise ObsidianError("Корневая папка Obsidian недоступна.")
        relative = Path(config.obsidian_subfolder)
        if relative.is_absolute() or ".." in relative.parts:
            raise ObsidianError("Подпапка должна быть относительным путём без «..».")
        target = root / relative
        try:
            target.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise ObsidianError(f"Не удалось создать папку заметок: {exc}") from exc
        return target

    def save(self, text: str, config: AppConfig, now: datetime | None = None, language: str | None = None) -> Path:
        text = text.strip()
        if not text:
            raise ObsidianError("Нельзя сохранить пустую заметку.")
        moment = now or datetime.now()
        directory = self.target_directory(config)
        with self._lock:
            if config.obsidian_mode == "daily":
                return self._append_daily(directory, text, moment)
            return self._create_separate(directory, text, moment, language or config.language)

    @staticmethod
    def _create_separate(directory: Path, text: str, moment: datetime, language: str) -> Path:
        stem = moment.strftime("%Y-%m-%d %H-%M-%S")
        content = (
            "---\n"
            f"created: {moment.isoformat(timespec='seconds')}\n"
            "source: voice-dictation\n"
            f"language: {language}\n"
            "---\n\n"
            f"{text}\n"
        )
        for suffix in range(1000):
            name = f"{stem}.md" if suffix == 0 else f"{stem} - {suffix + 1}.md"
            path = directory / name
            try:
                with path.open("x", encoding="utf-8", newline="\n") as stream:
                    stream.write(content)
                return path
            except FileExistsError:
                continue
            except OSError as exc:
                raise ObsidianError(f"Не удалось сохранить заметку: {exc}") from exc
        raise ObsidianError("Не удалось подобрать уникальное имя заметки.")

    @staticmethod
    def _append_daily(directory: Path, text: str, moment: datetime) -> Path:
        path = directory / f"{moment:%Y-%m-%d}.md"
        entry = f"## {moment:%H:%M:%S}\n\n{text}\n"
        try:
            needs_separator = path.exists() and path.stat().st_size > 0
            with path.open("a", encoding="utf-8", newline="\n") as stream:
                if needs_separator:
                    stream.write("\n")
                stream.write(entry)
            return path
        except OSError as exc:
            raise ObsidianError(f"Не удалось дополнить ежедневную заметку: {exc}") from exc

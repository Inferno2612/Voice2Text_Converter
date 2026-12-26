from __future__ import annotations

import json
import logging
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path
from typing import Any

from .paths import app_data_dir

log = logging.getLogger(__name__)


@dataclass(slots=True)
class AppConfig:
    microphone: int | None = None
    language: str = "ru"
    model: str = "small"
    compute_device: str = "auto"
    hotkey: str = "ctrl+alt+space"
    hotkey_mode: str = "toggle"
    theme: str = "system"
    transparency: bool = True
    obsidian_root: str = ""
    obsidian_subfolder: str = "Voice notes"
    obsidian_mode: str = "separate"

    def validated(self) -> "AppConfig":
        string_fields = (
            "language", "model", "compute_device", "hotkey", "hotkey_mode",
            "theme", "obsidian_root", "obsidian_subfolder", "obsidian_mode",
        )
        defaults = AppConfig()
        for name in string_fields:
            if not isinstance(getattr(self, name), str):
                log.warning("Некорректный тип параметра %s; используется значение по умолчанию", name)
                setattr(self, name, getattr(defaults, name))
        allowed = {
            "language": {"ru", "en", "auto"},
            "model": {"small", "medium", "large-v3"},
            "compute_device": {"auto", "cpu", "cuda"},
            "hotkey_mode": {"toggle", "hold"},
            "theme": {"system", "light", "dark"},
            "obsidian_mode": {"separate", "daily"},
        }
        for name, values in allowed.items():
            value = getattr(self, name)
            if value not in values:
                log.warning("Недопустимое значение %s=%r; используется значение по умолчанию", name, value)
                setattr(self, name, getattr(defaults, name))
        self.hotkey = self.hotkey.strip().lower() or "ctrl+alt+space"
        if self.microphone is not None:
            try:
                self.microphone = int(self.microphone)
            except (TypeError, ValueError):
                self.microphone = None
        if not isinstance(self.transparency, bool):
            self.transparency = True
        self.obsidian_subfolder = self.obsidian_subfolder.strip() or "Voice notes"
        return self


class ConfigStore:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or app_data_dir() / "config.json"

    def load(self) -> AppConfig:
        if not self.path.exists():
            return AppConfig()
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("Корень конфигурации должен быть объектом JSON")
            known = {item.name for item in fields(AppConfig)}
            unknown = set(raw) - known
            if unknown:
                log.warning("Неизвестные параметры конфигурации проигнорированы: %s", sorted(unknown))
            values: dict[str, Any] = {key: value for key, value in raw.items() if key in known}
            return AppConfig(**values).validated()
        except (OSError, ValueError, TypeError, json.JSONDecodeError) as exc:
            log.warning("Не удалось прочитать конфигурацию %s: %s. Используются значения по умолчанию.", self.path, exc)
            return AppConfig()

    def save(self, config: AppConfig) -> None:
        config.validated()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(asdict(config), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        os.replace(temporary, self.path)

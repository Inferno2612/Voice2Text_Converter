from datetime import datetime

import pytest

from voice_detector.config import AppConfig
from voice_detector.obsidian import ObsidianError, ObsidianStorage

MOMENT = datetime(2026, 12, 26, 3, 39, 0)


def config(tmp_path, mode="separate"):
    return AppConfig(obsidian_root=str(tmp_path), obsidian_subfolder="Voice", obsidian_mode=mode)


def test_separate_note_name_and_front_matter(tmp_path):
    path = ObsidianStorage().save("Текст расшифровки.", config(tmp_path), MOMENT, "ru")
    assert path.name == "2026-12-26 03-39-00.md"
    content = path.read_text(encoding="utf-8")
    assert "created: 2026-12-26T03:39:00" in content
    assert "source: voice-dictation" in content
    assert "language: ru" in content
    assert content.endswith("Текст расшифровки.\n")


def test_existing_note_is_never_overwritten(tmp_path):
    storage = ObsidianStorage()
    first = storage.save("Первый текст", config(tmp_path), MOMENT)
    second = storage.save("Второй текст", config(tmp_path), MOMENT)
    assert second.name == "2026-12-26 03-39-00 - 2.md"
    assert "Первый текст" in first.read_text(encoding="utf-8")
    assert "Второй текст" in second.read_text(encoding="utf-8")


def test_daily_note_created_and_appended(tmp_path):
    storage = ObsidianStorage()
    path = storage.save("Первая запись", config(tmp_path, "daily"), MOMENT)
    storage.save("Вторая запись", config(tmp_path, "daily"), MOMENT.replace(hour=4))
    content = path.read_text(encoding="utf-8")
    assert path.name == "2026-12-26.md"
    assert "## 03:39:00\n\nПервая запись" in content
    assert "\n## 04:39:00\n\nВторая запись" in content
    assert content.index("Первая запись") < content.index("Вторая запись")


def test_daily_note_preserves_existing_content(tmp_path):
    directory = tmp_path / "Voice"
    directory.mkdir()
    path = directory / "2026-12-26.md"
    path.write_text("# Мои заметки\n\nУже было.\n", encoding="utf-8")
    ObsidianStorage().save("Новое", config(tmp_path, "daily"), MOMENT)
    content = path.read_text(encoding="utf-8")
    assert content.startswith("# Мои заметки")
    assert "Уже было." in content


def test_empty_text_and_unsafe_paths_rejected(tmp_path):
    with pytest.raises(ObsidianError):
        ObsidianStorage().save("  ", config(tmp_path), MOMENT)
    unsafe = config(tmp_path)
    unsafe.obsidian_subfolder = "../outside"
    with pytest.raises(ObsidianError):
        ObsidianStorage().save("Текст", unsafe, MOMENT)

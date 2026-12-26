import json

from voice_detector.config import AppConfig, ConfigStore


def test_config_roundtrip(tmp_path):
    path = tmp_path / "settings" / "config.json"
    store = ConfigStore(path)
    expected = AppConfig(
        microphone=2, language="en", model="medium", compute_device="cpu",
        hotkey="ctrl+shift+v", hotkey_mode="hold", theme="light", transparency=False,
        obsidian_root=str(tmp_path), obsidian_subfolder="Dictation", obsidian_mode="daily",
    )
    store.save(expected)
    assert store.load() == expected
    assert json.loads(path.read_text(encoding="utf-8"))["hotkey_mode"] == "hold"


def test_corrupt_config_falls_back_to_defaults(tmp_path, caplog):
    path = tmp_path / "config.json"
    path.write_text("{broken", encoding="utf-8")
    assert ConfigStore(path).load() == AppConfig()
    assert "значения по умолчанию" in caplog.text


def test_invalid_values_are_sanitized(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"model": "english-only", "theme": "blue", "hotkey": " "}), encoding="utf-8")
    config = ConfigStore(path).load()
    assert config.model == "small"
    assert config.theme == "system"
    assert config.hotkey == "ctrl+alt+space"


def test_wrong_json_types_fall_back_safely(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"hotkey": 5, "obsidian_subfolder": None, "obsidian_root": []}), encoding="utf-8")
    config = ConfigStore(path).load()
    assert config.hotkey == "ctrl+alt+space"
    assert config.obsidian_subfolder == "Voice notes"
    assert config.obsidian_root == ""

import sys
from types import SimpleNamespace

import voice_detector.recognition as recognition
from voice_detector.recognition import WhisperEngine


def test_cpu_device_resolution_without_loading_model():
    engine = WhisperEngine("small", "cpu", "ru")
    assert engine._resolve_device() == ("cpu", "int8")


def test_auto_device_falls_back_to_cpu(monkeypatch):
    monkeypatch.setattr(WhisperEngine, "_cuda_available", staticmethod(lambda: False))
    engine = WhisperEngine("small", "auto", "auto")
    assert engine._resolve_device() == ("cpu", "int8")


def test_auto_device_uses_cpu_when_cuda_dll_is_missing(monkeypatch):
    monkeypatch.setattr(recognition.os, "name", "nt")
    monkeypatch.setitem(
        sys.modules,
        "ctranslate2",
        SimpleNamespace(get_cuda_device_count=lambda: 1),
    )

    def missing_library(name):
        raise OSError(f"{name} is missing")

    monkeypatch.setattr(recognition.ctypes, "WinDLL", missing_library, raising=False)
    engine = WhisperEngine("small", "auto", "ru")
    assert engine._resolve_device() == ("cpu", "int8")


def test_auto_transcription_retries_once_on_cpu_after_cuda_error(monkeypatch):
    statuses = []
    engine = WhisperEngine("small", "auto", "ru", statuses.append)

    class BrokenCudaModel:
        def transcribe(self, *args, **kwargs):
            def broken_segments():
                raise RuntimeError("Library cublas64_12.dll is not found or cannot be loaded")
                yield

            return broken_segments(), SimpleNamespace(language="ru")

    class WorkingCpuModel:
        def transcribe(self, *args, **kwargs):
            segment = SimpleNamespace(text=" Готово. ", start=0.0, end=1.2)
            return iter([segment]), SimpleNamespace(language="ru")

    engine._model = BrokenCudaModel()
    engine.resolved_device, engine.compute_type = "cuda", "float16"
    load_calls = 0

    def fake_load():
        nonlocal load_calls
        load_calls += 1
        if load_calls == 2:
            engine._model = WorkingCpuModel()
            engine.resolved_device, engine.compute_type = "cpu", "int8"

    monkeypatch.setattr(engine, "load", fake_load)
    result = engine.transcribe("recording.wav", final=True)

    assert load_calls == 2
    assert engine._force_cpu is True
    assert engine.resolved_device == "cpu"
    assert result.segments[0].text == "Готово."
    assert result.language == "ru"
    assert statuses == ["CUDA недоступна, переключение на CPU…"]

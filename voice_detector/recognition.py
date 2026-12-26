from __future__ import annotations

import ctypes
import logging
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .model_download import ModelDownloadCancelled, ModelDownloadError, ensure_model
from .paths import local_data_dir
from .text_processing import Segment

log = logging.getLogger(__name__)
os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")


class RecognitionError(RuntimeError):
    pass


@dataclass(slots=True)
class TranscriptionResult:
    segments: list[Segment]
    language: str


class WhisperEngine:
    """Лениво загружаемый локальный faster-whisper с кешем моделей."""

    def __init__(
        self,
        model_size: str,
        device: str,
        language: str,
        status: Callable[[str], None] | None = None,
        progress: Callable[[int], None] | None = None,
    ) -> None:
        self.model_size = model_size
        self.requested_device = device
        self.language = language
        self.status = status or (lambda message: None)
        self.progress = progress or (lambda value: None)
        self._model = None
        self._force_cpu = device == "cpu"
        self.resolved_device = "cpu"
        self.compute_type = "int8"

    @staticmethod
    def _cuda_available() -> bool:
        try:
            import ctranslate2
            if ctranslate2.get_cuda_device_count() <= 0:
                return False
            if os.name == "nt":
                for library in ("cublas64_12.dll", "cudnn64_9.dll"):
                    try:
                        ctypes.WinDLL(library)
                    except OSError as exc:
                        log.warning("CUDA недоступна: не удалось загрузить %s (%s)", library, exc)
                        return False
            return True
        except (ImportError, OSError):
            return False

    def _resolve_device(self) -> tuple[str, str]:
        if self._force_cpu:
            return "cpu", "int8"
        cuda = self.requested_device == "cuda" or (self.requested_device == "auto" and self._cuda_available())
        return ("cuda", "float16") if cuda else ("cpu", "int8")

    def load(self, cancel_event=None) -> None:
        if self._model is not None:
            return
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise RecognitionError("Библиотека faster-whisper не установлена.") from exc
        self.resolved_device, self.compute_type = self._resolve_device()
        if self.requested_device == "cuda" and not self._cuda_available():
            raise RecognitionError("CUDA недоступна. Выберите CPU или «Автоматически» в настройках.")
        cache = local_data_dir() / "models"
        cache.mkdir(parents=True, exist_ok=True)
        try:
            model_path = ensure_model(self.model_size, cache, self.status, self.progress, cancel_event)
        except ModelDownloadCancelled:
            raise
        except ModelDownloadError as exc:
            raise RecognitionError(str(exc)) from exc
        self.status(f"Загрузка модели {self.model_size} в память ({self.resolved_device})…")
        try:
            self._model = WhisperModel(
                str(model_path),
                device=self.resolved_device,
                compute_type=self.compute_type,
            )
        except Exception as exc:
            if self.requested_device == "auto" and self.resolved_device == "cuda":
                log.warning("Не удалось инициализировать CUDA (%s); выполняется откат на CPU", exc)
                self.status("CUDA не сработала, переключение на CPU…")
                self._force_cpu = True
                self.resolved_device, self.compute_type = "cpu", "int8"
                try:
                    self._model = WhisperModel(
                        str(model_path),
                        device="cpu",
                        compute_type="int8",
                    )
                except Exception as cpu_exc:
                    raise RecognitionError(self._load_error(cpu_exc)) from cpu_exc
            else:
                raise RecognitionError(self._load_error(exc)) from exc
        self.status(f"Модель {self.model_size} готова.")

    def _load_error(self, exc: Exception) -> str:
        message = str(exc)
        lower = message.lower()
        if "out of memory" in lower or "not enough memory" in lower:
            return "Недостаточно памяти для выбранной модели. Выберите модель меньше или устройство CPU."
        if "cuda" in lower or "cublas" in lower or "cudnn" in lower:
            return f"Не удалось использовать CUDA: {message}. Выберите CPU."
        return f"Не удалось загрузить модель: {message}"

    def _transcribe_once(self, source: np.ndarray | str, final: bool) -> TranscriptionResult:
        raw_segments, info = self._model.transcribe(
            source,
            language=None if self.language == "auto" else self.language,
            task="transcribe",
            beam_size=5 if final else 1,
            vad_filter=True,
            vad_parameters={"min_silence_duration_ms": 500},
            condition_on_previous_text=final,
            temperature=0.0,
        )
        segments = [
            Segment(item.text.strip(), float(item.start), float(item.end))
            for item in raw_segments
            if item.text.strip()
        ]
        return TranscriptionResult(segments, getattr(info, "language", self.language))

    @staticmethod
    def _is_cuda_error(exc: Exception) -> bool:
        message = str(exc).lower()
        return any(name in message for name in ("cuda", "cublas", "cudnn"))

    @staticmethod
    def _transcription_error(exc: Exception) -> RecognitionError:
        message = str(exc)
        lower = message.lower()
        if "out of memory" in lower:
            return RecognitionError("Недостаточно памяти во время распознавания. Выберите модель меньше.")
        if WhisperEngine._is_cuda_error(exc):
            return RecognitionError(f"Ошибка CUDA во время распознавания: {message}. Выберите CPU в настройках.")
        return RecognitionError(f"Ошибка локального распознавания: {message}")

    def transcribe(self, audio: np.ndarray | str | Path, final: bool = False) -> TranscriptionResult:
        self.load()
        if isinstance(audio, np.ndarray):
            source = np.ascontiguousarray(audio, dtype=np.float32)
        else:
            source = str(audio)
        try:
            return self._transcribe_once(source, final)
        except Exception as exc:
            if (
                self.requested_device == "auto"
                and self.resolved_device == "cuda"
                and self._is_cuda_error(exc)
            ):
                log.warning("Ошибка CUDA во время распознавания (%s); один повтор на CPU", exc)
                self.status("CUDA недоступна, переключение на CPU…")
                self._model = None
                self._force_cpu = True
                self.resolved_device, self.compute_type = "cpu", "int8"
                self.load()
                try:
                    return self._transcribe_once(source, final)
                except Exception as cpu_exc:
                    raise self._transcription_error(cpu_exc) from cpu_exc
            raise self._transcription_error(exc) from exc

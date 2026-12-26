from __future__ import annotations

import logging
import threading
import wave
from pathlib import Path

import numpy as np
import sounddevice as sd

from .paths import SAMPLE_RATE

log = logging.getLogger(__name__)


class AudioError(RuntimeError):
    pass


class AudioRecorder:
    """Асинхронная запись моно float32; callback не выполняет распознавание."""

    def __init__(self, device: int | None = None, sample_rate: int = SAMPLE_RATE) -> None:
        self.device = device
        self.sample_rate = sample_rate
        self._chunks: list[np.ndarray] = []
        self._lock = threading.Lock()
        self._stream: sd.InputStream | None = None

    def start(self) -> None:
        if self._stream is not None:
            raise AudioError("Запись уже запущена.")
        with self._lock:
            self._chunks.clear()
        try:
            self._stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=1,
                dtype="float32",
                device=self.device,
                blocksize=self.sample_rate // 10,
                callback=self._callback,
            )
            self._stream.start()
        except (sd.PortAudioError, OSError, ValueError) as exc:
            self._stream = None
            raise AudioError(f"Микрофон недоступен: {exc}") from exc

    def _callback(self, indata: np.ndarray, frames: int, time_info, status) -> None:
        if status:
            log.warning("Статус аудиопотока: %s", status)
        if frames:
            chunk = np.asarray(indata[:, 0], dtype=np.float32).copy()
            with self._lock:
                self._chunks.append(chunk)

    def snapshot(self) -> np.ndarray:
        with self._lock:
            if not self._chunks:
                return np.empty(0, dtype=np.float32)
            return np.concatenate(self._chunks).copy()

    def stop(self) -> np.ndarray:
        stream, self._stream = self._stream, None
        if stream is not None:
            try:
                stream.stop()
                stream.close()
            except (sd.PortAudioError, OSError) as exc:
                log.warning("Ошибка остановки микрофона: %s", exc)
        return self.snapshot()


def write_wav(path: Path, audio: np.ndarray, sample_rate: int = SAMPLE_RATE) -> None:
    pcm = (np.clip(audio, -1.0, 1.0) * 32767.0).astype("<i2")
    with wave.open(str(path), "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(sample_rate)
        stream.writeframes(pcm.tobytes())

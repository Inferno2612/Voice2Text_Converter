from __future__ import annotations

import logging
import tempfile
import threading
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, Signal

from .audio import AudioRecorder, write_wav
from .config import AppConfig
from .model_download import ModelDownloadCancelled
from .paths import SAMPLE_RATE
from .recognition import RecognitionError, WhisperEngine
from .text_processing import Segment, join_segments

log = logging.getLogger(__name__)


class DictationWorker(QObject):
    recording_started = Signal()
    partial_text = Signal(str)
    processing_started = Signal()
    final_text = Signal(str, str)
    no_speech = Signal(str)
    cancelled = Signal()
    error = Signal(str)
    status = Signal(str)
    download_progress = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self._recorder: AudioRecorder | None = None
        self._engine: WhisperEngine | None = None
        self._engine_key: tuple[str, str, str] | None = None

    @property
    def busy(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self, config: AppConfig) -> None:
        if self.busy:
            self.error.emit("Предыдущая обработка ещё не завершена.")
            return
        self._stop_event.clear()
        session_config = replace(config)
        self._thread = threading.Thread(target=self._run, args=(session_config,), name="dictation-worker", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop_event.set()

    def shutdown(self) -> None:
        self._stop_event.set()
        recorder = self._recorder
        if recorder is not None:
            recorder.stop()
        thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=12)
            if thread.is_alive():
                log.warning("Фоновая обработка не завершилась за 12 секунд; поток будет остановлен при выходе процесса")

    def _get_engine(self, config: AppConfig) -> WhisperEngine:
        key = (config.model, config.compute_device, config.language)
        if self._engine is None or self._engine_key != key:
            self._engine = WhisperEngine(
                config.model,
                config.compute_device,
                config.language,
                self.status.emit,
                self.download_progress.emit,
            )
            self._engine_key = key
        return self._engine

    def _run(self, config: AppConfig) -> None:
        recorder = AudioRecorder(config.microphone)
        self._recorder = recorder
        temporary: Path | None = None
        try:
            engine = self._get_engine(config)
            engine.load(self._stop_event)
            if self._stop_event.is_set():
                self.cancelled.emit()
                return
            recorder.start()
            self.recording_started.emit()
            self._streaming_loop(recorder, engine)
            audio = recorder.stop()
            self.processing_started.emit()
            if audio.size < SAMPLE_RATE // 3:
                self.no_speech.emit("Запись слишком короткая, речь не обнаружена.")
                return
            with tempfile.NamedTemporaryFile(prefix="voice-detector-", suffix=".wav", delete=False) as stream:
                temporary = Path(stream.name)
            write_wav(temporary, audio)
            result = engine.transcribe(temporary, final=True)
            text = join_segments(result.segments)
            if not text:
                self.no_speech.emit("Речь не обнаружена. Попробуйте говорить ближе к микрофону.")
                return
            log.info("Расшифровка завершена: %d символов, язык %s", len(text), result.language)
            self.final_text.emit(text, result.language)
        except ModelDownloadCancelled:
            self.cancelled.emit()
        except (RecognitionError, RuntimeError, OSError, ValueError) as exc:
            log.exception("Ошибка сеанса диктовки")
            self.error.emit(str(exc))
        except MemoryError:
            log.exception("Недостаточно памяти")
            self.error.emit("Недостаточно памяти. Закройте ресурсоёмкие приложения или выберите модель меньше.")
        finally:
            recorder.stop()
            self._recorder = None
            if temporary is not None:
                try:
                    temporary.unlink(missing_ok=True)
                except OSError as exc:
                    log.warning("Не удалось удалить временный WAV: %s", exc)

    def _streaming_loop(self, recorder: AudioRecorder, engine: WhisperEngine) -> None:
        offset = 0
        collected: list[Segment] = []
        last_attempt = time.monotonic()
        while not self._stop_event.wait(0.25):
            now = time.monotonic()
            if now - last_attempt < 3.0:
                continue
            audio = recorder.snapshot()
            duration = audio.size - offset
            if duration < SAMPLE_RATE * 2.5:
                continue
            chunk = audio[offset:].copy()
            chunk_offset = offset / SAMPLE_RATE
            offset = audio.size
            last_attempt = now
            result = engine.transcribe(chunk, final=False)
            for item in result.segments:
                collected.append(Segment(item.text, item.start + chunk_offset, item.end + chunk_offset))
            text = join_segments(collected)
            if text:
                self.partial_text.emit(text)

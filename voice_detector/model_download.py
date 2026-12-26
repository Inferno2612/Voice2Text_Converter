from __future__ import annotations

import hashlib
import logging
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from threading import Event
from typing import Callable

log = logging.getLogger(__name__)

BASE_URL = "https://modelscope.cn/models/himyworld/fasterwhisper/resolve/master"
REVISION = "ba7dccfa7337b3a2790580897e1917421028b16b"


class ModelDownloadError(RuntimeError):
    pass


class ModelDownloadCancelled(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class RemoteFile:
    size: int
    sha256: str


# Манифест ModelScope; small/model.bin дополнительно совпадает с ETag официального HF.
_MANIFEST: dict[str, dict[str, RemoteFile]] = {
    "small": {
        "config.json": RemoteFile(2370, "b55496ac7940a7ae47d2c01eab40edfd8701feec1229d9cce3b40014383fb828"),
        "model.bin": RemoteFile(483546902, "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671"),
        "tokenizer.json": RemoteFile(2203239, "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab"),
        "vocabulary.txt": RemoteFile(459861, "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913"),
    },
    "medium": {
        "config.json": RemoteFile(2257, "3622a2ddc41ec0e0fd4e68c13c6830f03b90c38d89aaad184de02c8c642cf807"),
        "model.bin": RemoteFile(1527906378, "9b45e1009dcc4ab601eff815b61d80e60ce3fd8c74c1a14f4a282258286b51ae"),
        "tokenizer.json": RemoteFile(2203239, "fb7b63191e9bb045082c79fd742a3106a12c99513ab30df4a0d47fa6cb6fd0ab"),
        "vocabulary.txt": RemoteFile(459861, "34ce3fe1c5041027b3f8d42912270993f986dbc4bb34cf27f951e34a1e453913"),
    },
    "large-v3": {
        "config.json": RemoteFile(2394, "a9306624f5ec14270a014b647e5c316b6e03a662c369758d1b90697a7b0655b9"),
        "model.bin": RemoteFile(3087284237, "69f74147e3334731bc3a76048724833325d2ec74642fb52620eda87352e3d4f1"),
        "preprocessor_config.json": RemoteFile(340, "7ccc62c6f2765af1f3b46c00c9b5894426835a05021c8b9c01eecb6dfb542711"),
        "tokenizer.json": RemoteFile(2480617, "6d8cbd7cd0d8d5815e478dac67b85a26bbe77c1f5e0c6d76d1ce2abc0e5f21ca"),
        "vocabulary.json": RemoteFile(1068114, "c69260f2ab26d659b7c398f9a2b2b48ed0df16c3b47d7326782fd9cba71690c1"),
    },
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def _valid(path: Path, expected: RemoteFile) -> bool:
    return path.is_file() and path.stat().st_size == expected.size and _sha256(path) == expected.sha256


def ensure_model(
    model_size: str,
    cache_dir: Path,
    status: Callable[[str], None],
    progress: Callable[[int], None] | None = None,
    cancel_event: Event | None = None,
) -> Path:
    """Скачивает проверяемый набор файлов и возвращает локальную папку модели."""
    if model_size not in _MANIFEST:
        raise ModelDownloadError(f"Неподдерживаемая модель: {model_size}")
    target = cache_dir / "modelscope" / model_size
    target.mkdir(parents=True, exist_ok=True)
    marker = target / ".verified"
    files = _MANIFEST[model_size]
    marker_matches = marker.exists() and marker.read_text(encoding="ascii").strip() == REVISION
    if marker_matches:
        if all((target / name).is_file() and (target / name).stat().st_size == item.size for name, item in files.items()):
            return target
    for name, expected in files.items():
        destination = target / name
        if destination.exists() and _valid(destination, expected):
            continue
        _download(model_size, name, destination, expected, status, progress, cancel_event)
    marker.write_text(REVISION + "\n", encoding="ascii")
    return target


def _download(
    model_size: str,
    name: str,
    destination: Path,
    expected: RemoteFile,
    status: Callable[[str], None],
    progress: Callable[[int], None] | None,
    cancel_event: Event | None,
) -> None:
    partial = destination.with_suffix(destination.suffix + ".part")
    existing = partial.stat().st_size if partial.exists() else 0
    if existing == expected.size and _valid(partial, expected):
        os.replace(partial, destination)
        return
    if existing >= expected.size:
        existing = 0
    digest = hashlib.sha256()
    if existing:
        with partial.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
    url = f"{BASE_URL}/{model_size}/{name}"
    request = urllib.request.Request(url, headers={"User-Agent": "VoiceDetector/0.1"})
    if existing:
        request.add_header("Range", f"bytes={existing}-")
    status(f"Скачивание {model_size}: {name} (0%)…")
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            append = bool(existing and getattr(response, "status", 200) == 206)
            if not append:
                existing = 0
                digest = hashlib.sha256()
            downloaded = existing
            last_update = 0.0
            with partial.open("ab" if append else "wb") as stream:
                while True:
                    if cancel_event is not None and cancel_event.is_set():
                        raise ModelDownloadCancelled("Загрузка модели отменена.")
                    chunk = response.read(1024 * 1024)
                    if not chunk:
                        break
                    stream.write(chunk)
                    digest.update(chunk)
                    downloaded += len(chunk)
                    now = time.monotonic()
                    if now - last_update >= 0.5:
                        percent = min(100, round(downloaded * 100 / expected.size))
                        status(f"Скачивание {model_size}: {name} — {percent}%")
                        if progress is not None:
                            progress(percent)
                        last_update = now
        if downloaded != expected.size or digest.hexdigest() != expected.sha256:
            raise ModelDownloadError(
                f"Файл {name} повреждён или скачан не полностью. Повторите запуск для продолжения загрузки."
            )
        os.replace(partial, destination)
        if progress is not None:
            progress(100)
        log.info("Файл модели проверен: %s/%s", model_size, name)
    except ModelDownloadCancelled:
        raise
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
        raise ModelDownloadError(
            f"Не удалось скачать {name}: {exc}. Проверьте интернет, VPN или файрвол и повторите."
        ) from exc

import hashlib
import io
from threading import Event

import pytest

from voice_detector import model_download
from voice_detector.model_download import ModelDownloadCancelled, RemoteFile, ensure_model


class Response(io.BytesIO):
    status = 200


def test_verified_model_download_and_cache_reuse(tmp_path, monkeypatch):
    payload = b"local model data"
    expected = RemoteFile(len(payload), hashlib.sha256(payload).hexdigest())
    monkeypatch.setitem(model_download._MANIFEST, "unit", {"model.bin": expected})
    calls = []
    monkeypatch.setattr(
        model_download.urllib.request,
        "urlopen",
        lambda request, timeout: calls.append(request.full_url) or Response(payload),
    )
    progress = []
    path = ensure_model("unit", tmp_path, lambda message: None, progress.append)
    assert (path / "model.bin").read_bytes() == payload
    assert progress[-1] == 100
    assert len(calls) == 1
    assert ensure_model("unit", tmp_path, lambda message: None) == path
    assert len(calls) == 1


def test_download_can_be_cancelled(tmp_path, monkeypatch):
    payload = b"cancel me"
    expected = RemoteFile(len(payload), hashlib.sha256(payload).hexdigest())
    monkeypatch.setitem(model_download._MANIFEST, "unit", {"model.bin": expected})
    monkeypatch.setattr(model_download.urllib.request, "urlopen", lambda request, timeout: Response(payload))
    cancelled = Event()
    cancelled.set()
    with pytest.raises(ModelDownloadCancelled):
        ensure_model("unit", tmp_path, lambda message: None, cancel_event=cancelled)

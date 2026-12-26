import wave

import numpy as np

from voice_detector.audio import write_wav


def test_wav_is_mono_16khz_and_nonempty(tmp_path):
    path = tmp_path / "sample.wav"
    audio = np.linspace(-0.5, 0.5, 1600, dtype=np.float32)
    write_wav(path, audio)
    with wave.open(str(path), "rb") as stream:
        assert stream.getnchannels() == 1
        assert stream.getframerate() == 16000
        assert stream.getsampwidth() == 2
        assert stream.getnframes() == 1600
        assert stream.readframes(10)

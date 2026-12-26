import uuid

from voice_detector.instance_guard import SingleInstanceGuard


def test_second_instance_is_rejected_and_lock_is_released():
    name = f"Local\\VoiceDetectorTest-{uuid.uuid4()}"
    first = SingleInstanceGuard(name)
    second = SingleInstanceGuard(name)
    try:
        assert first.acquired
        assert not second.acquired
    finally:
        second.release()
        first.release()
    third = SingleInstanceGuard(name)
    try:
        assert third.acquired
    finally:
        third.release()

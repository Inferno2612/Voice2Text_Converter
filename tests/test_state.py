import pytest

from voice_detector.state import DictationState, StateMachine


def test_recording_processing_ready_cycle():
    machine = StateMachine()
    machine.transition(DictationState.PROCESSING)
    machine.transition(DictationState.RECORDING)
    machine.transition(DictationState.PROCESSING)
    machine.transition(DictationState.READY)
    assert machine.state == DictationState.READY
    machine.transition(DictationState.IDLE)
    machine.transition(DictationState.PROCESSING)
    machine.transition(DictationState.IDLE)


def test_error_and_recovery():
    machine = StateMachine()
    machine.transition(DictationState.ERROR)
    machine.transition(DictationState.PROCESSING)
    machine.transition(DictationState.ERROR)
    assert machine.state == DictationState.ERROR


def test_invalid_transition_is_rejected():
    machine = StateMachine()
    with pytest.raises(ValueError):
        machine.transition(DictationState.READY)

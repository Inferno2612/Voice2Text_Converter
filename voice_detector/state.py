from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
from typing import Callable


class DictationState(Enum):
    IDLE = auto()
    RECORDING = auto()
    PROCESSING = auto()
    READY = auto()
    ERROR = auto()


_ALLOWED = {
    DictationState.IDLE: {DictationState.RECORDING, DictationState.PROCESSING, DictationState.ERROR},
    DictationState.RECORDING: {DictationState.PROCESSING, DictationState.ERROR, DictationState.IDLE},
    DictationState.PROCESSING: {DictationState.RECORDING, DictationState.READY, DictationState.ERROR, DictationState.IDLE},
    DictationState.READY: {DictationState.RECORDING, DictationState.PROCESSING, DictationState.ERROR, DictationState.IDLE},
    DictationState.ERROR: {DictationState.RECORDING, DictationState.PROCESSING, DictationState.IDLE},
}


@dataclass(slots=True)
class StateMachine:
    state: DictationState = DictationState.IDLE

    def can_transition(self, target: DictationState) -> bool:
        return target in _ALLOWED[self.state]

    def transition(self, target: DictationState) -> None:
        if target == self.state:
            return
        if not self.can_transition(target):
            raise ValueError(f"Недопустимый переход: {self.state.name} -> {target.name}")
        self.state = target

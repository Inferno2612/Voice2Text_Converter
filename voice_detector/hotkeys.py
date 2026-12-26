from __future__ import annotations

import logging
from collections.abc import Callable

log = logging.getLogger(__name__)

_ALIASES = {
    "control": "ctrl", "ctrl": "ctrl", "shift": "shift", "alt": "alt",
    "win": "windows", "cmd": "windows", "super": "windows", "return": "enter",
    "esc": "esc", "spacebar": "space",
}


def normalize_hotkey(value: str) -> str:
    parts = [part.strip().lower() for part in value.replace(" ", "").split("+") if part.strip()]
    # Space в конце восстанавливаем отдельно: strip выше не должен стереть клавишу.
    if "space" in value.lower() and "space" not in parts:
        parts.append("space")
    normalized = [_ALIASES.get(part, part) for part in parts]
    if not normalized or len(set(normalized)) != len(normalized) or any(not part for part in normalized):
        raise ValueError("Укажите корректное сочетание клавиш.")
    return "+".join(normalized)


class HotkeyError(RuntimeError):
    pass


class GlobalHotkey:
    """Обёртка keyboard: add_hotkey для toggle и собственный edge-detector для hold."""

    def __init__(self, on_press: Callable[[], None], on_release: Callable[[], None]) -> None:
        self.on_press = on_press
        self.on_release = on_release
        self.hotkey = ""
        self.mode = "toggle"
        self._keyboard = None
        self._handler = None
        self._hook = None
        self._target = ""
        self._modifiers: list[str] = []
        self._active = False

    def is_healthy(self) -> bool:
        """Проверяет потоки keyboard: при раннем входе Windows hook может завершиться."""
        if self._keyboard is None or not self.hotkey or (self._handler is None and self._hook is None):
            return False
        listener = getattr(self._keyboard, "_listener", None)
        listening_thread = getattr(listener, "listening_thread", None)
        processing_thread = getattr(listener, "processing_thread", None)
        return bool(
            getattr(listener, "listening", False)
            and listening_thread is not None
            and listening_thread.is_alive()
            and processing_thread is not None
            and processing_thread.is_alive()
        )

    def start(self, hotkey: str, mode: str) -> None:
        self.stop()
        try:
            import keyboard
            self._keyboard = keyboard
            listener = getattr(keyboard, "_listener", None)
            listening_thread = getattr(listener, "listening_thread", None)
            if listening_thread is not None and not listening_thread.is_alive():
                # GenericListener иначе не перезапустит завершившийся Windows hook.
                listener.listening = False
            self.hotkey = normalize_hotkey(hotkey)
            self.mode = mode
            if mode == "toggle":
                self._handler = keyboard.add_hotkey(self.hotkey, self.on_press, suppress=False)
            else:
                parts = self.hotkey.split("+")
                self._target = parts[-1]
                self._modifiers = parts[:-1]
                self._active = False
                self._hook = keyboard.hook(self._on_event)
        except (ImportError, OSError, ValueError, KeyError) as exc:
            self.stop()
            raise HotkeyError(f"Не удалось зарегистрировать хоткей «{hotkey}»: {exc}") from exc
        except Exception as exc:
            self.stop()
            raise HotkeyError(f"Хоткей «{hotkey}» занят или не поддерживается: {exc}") from exc

    def stop(self) -> None:
        keyboard, self._keyboard = self._keyboard, None
        if keyboard is not None:
            try:
                if self._handler is not None:
                    keyboard.remove_hotkey(self._handler)
                if self._hook is not None:
                    keyboard.unhook(self._hook)
            except (KeyError, ValueError, OSError) as exc:
                log.warning("Ошибка снятия хоткея: %s", exc)
        self._handler = None
        self._hook = None
        self._active = False

    def _on_event(self, event) -> None:
        try:
            if self._keyboard.normalize_name(event.name) != self._target:
                return
            if event.event_type == "down":
                if not self._active and all(self._keyboard.is_pressed(modifier) for modifier in self._modifiers):
                    self._active = True
                    self.on_press()
            elif event.event_type == "up" and self._active:
                self._active = False
                self.on_release()
        except Exception as exc:
            log.warning("Ошибка обработки удерживаемого хоткея: %s", exc)

from __future__ import annotations

import ctypes
import logging
import sys

log = logging.getLogger(__name__)


class SingleInstanceGuard:
    """Удерживает именованный mutex Windows до завершения процесса."""

    ERROR_ALREADY_EXISTS = 183

    def __init__(self, name: str = r"Local\VoiceDetectorSingleton") -> None:
        self.handle: int | None = None
        self.acquired = True
        if sys.platform != "win32":
            return
        try:
            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            create_mutex = kernel32.CreateMutexW
            create_mutex.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
            create_mutex.restype = ctypes.c_void_p
            close_handle = kernel32.CloseHandle
            close_handle.argtypes = [ctypes.c_void_p]
            close_handle.restype = ctypes.c_bool
            handle = create_mutex(None, False, name)
            error = ctypes.get_last_error()
            if not handle:
                raise OSError(f"CreateMutexW failed, code {error}")
            if error == self.ERROR_ALREADY_EXISTS:
                close_handle(handle)
                self.acquired = False
            else:
                self.handle = int(handle)
            self._close_handle = close_handle
        except OSError as exc:
            log.warning("Не удалось создать блокировку единственного экземпляра: %s", exc)
            self.acquired = True
            self.handle = None

    def release(self) -> None:
        if self.handle is not None:
            self._close_handle(self.handle)
            self.handle = None

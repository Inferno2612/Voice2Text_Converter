from __future__ import annotations

import ctypes
import logging
import sys
from collections.abc import Callable

log = logging.getLogger(__name__)

DWMWA_IMMERSIVE_DARK_MODE = 20
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWA_SYSTEMBACKDROP_TYPE = 38
DWMWCP_ROUND = 2
DWMSBT_NONE = 1
DWMSBT_TRANSIENTWINDOW = 3


def apply_dwm_effects(hwnd: int, dark: bool, enabled: bool, setter: Callable | None = None) -> bool:
    """Включает Acrylic через DWM; при любой ошибке оставляет обычный фон."""
    if setter is None:
        if sys.platform != "win32" or not hwnd:
            return False
        try:
            dwm = ctypes.WinDLL("dwmapi")
            function = dwm.DwmSetWindowAttribute
            function.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
            function.restype = ctypes.c_long

            def native_setter(window: int, attribute: int, value: int) -> int:
                data = ctypes.c_int(value)
                return int(function(ctypes.c_void_p(window), attribute, ctypes.byref(data), ctypes.sizeof(data)))

            setter = native_setter
        except (OSError, AttributeError) as exc:
            log.info("DWM-эффекты недоступны: %s", exc)
            return False
    try:
        setter(hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, DWMWCP_ROUND)
        setter(hwnd, DWMWA_IMMERSIVE_DARK_MODE, int(dark))
        result = setter(hwnd, DWMWA_SYSTEMBACKDROP_TYPE, DWMSBT_TRANSIENTWINDOW if enabled else DWMSBT_NONE)
        if result != 0:
            log.info("DWM отклонил эффект фона, код %s; используется полупрозрачный фон", result)
        return bool(enabled and result == 0)
    except (OSError, TypeError, ValueError) as exc:
        log.info("Не удалось применить DWM-эффекты: %s", exc)
        return False

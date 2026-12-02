"""Window placement in the Windows monitor work area."""
from __future__ import annotations

import ctypes
from ctypes import wintypes
from dataclasses import dataclass

PREFERRED_CLIENT = (1024, 1024)
MIN_CLIENT = (430, 460)
BASE_DPI = 96


@dataclass(frozen=True)
class Bounds:
    x: int
    y: int
    width: int
    height: int

    @classmethod
    def from_rect(cls, area: wintypes.RECT) -> Bounds:
        return cls(area.left, area.top, area.right - area.left, area.bottom - area.top)

    def fit(self, area: Bounds) -> Bounds:
        width, height = min(self.width, area.width), min(self.height, area.height)
        return Bounds(max(area.x, min(self.x, area.x + area.width - width)),
                      max(area.y, min(self.y, area.y + area.height - height)), width, height)


@dataclass(frozen=True)
class Display:
    work: Bounds
    dpi: int = BASE_DPI

    def pixels(self, value: float) -> int:
        return round(value * self.dpi / BASE_DPI)


@dataclass(frozen=True)
class Placement:
    bounds: Bounds
    dpi: int
    maximized: bool = False

    @classmethod
    def read(cls, value: object) -> Placement | None:
        if not isinstance(value, dict):
            return None
        fields = [value.get(key) for key in ("x", "y", "width", "height", "dpi")]
        if any(type(field) is not int for field in fields):
            return None
        x, y, width, height, dpi = fields
        if width <= 0 or height <= 0 or not 48 <= dpi <= 768:
            return None
        return cls(Bounds(x, y, width, height), dpi, value.get("maximized") is True)

    def settings(self) -> dict:
        return {**vars(self.bounds), "dpi": self.dpi, "maximized": self.maximized}


def initial_bounds(display: Display, frame: tuple[int, int], saved: Placement | None) -> Bounds:
    if saved is not None:
        bounds = saved.bounds
        scale = display.dpi / saved.dpi
        return Bounds(bounds.x, bounds.y, round(bounds.width * scale),
                      round(bounds.height * scale)).fit(display.work)
    work = display.work
    width = min(work.width, display.pixels(PREFERRED_CLIENT[0]) + frame[0])
    height = min(work.height, display.pixels(PREFERRED_CLIENT[1]) + frame[1])
    return Bounds(work.x + (work.width - width) // 2, work.y + (work.height - height) // 2, width, height)


class MonitorInfo(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("monitor", wintypes.RECT),
                ("work", wintypes.RECT), ("flags", wintypes.DWORD)]


_user32 = ctypes.windll.user32
_user32.MonitorFromRect.argtypes = (ctypes.POINTER(wintypes.RECT), wintypes.DWORD)
_user32.MonitorFromRect.restype = wintypes.HANDLE
_user32.MonitorFromPoint.argtypes = (wintypes.POINT, wintypes.DWORD)
_user32.MonitorFromPoint.restype = wintypes.HANDLE
_user32.MonitorFromWindow.argtypes = (wintypes.HWND, wintypes.DWORD)
_user32.MonitorFromWindow.restype = wintypes.HANDLE
_user32.GetMonitorInfoW.argtypes = (wintypes.HANDLE, ctypes.POINTER(MonitorInfo))
_user32.GetCursorPos.argtypes = (ctypes.POINTER(wintypes.POINT),)
_user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
_user32.GetWindowLongW.argtypes = (wintypes.HWND, ctypes.c_int)
_user32.SetWindowPos.argtypes = (wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
                                 ctypes.c_int, ctypes.c_int, wintypes.UINT)


def get_display(hwnd: int | None = None, *, near: Bounds | None = None) -> Display | None:
    nearest = 2
    if hwnd is not None:
        monitor = _user32.MonitorFromWindow(hwnd, nearest)
    elif near is not None:
        rect = wintypes.RECT(near.x, near.y, near.x + near.width, near.y + near.height)
        monitor = _user32.MonitorFromRect(ctypes.byref(rect), nearest)
    else:
        pointer = wintypes.POINT()
        _user32.GetCursorPos(ctypes.byref(pointer))
        monitor = _user32.MonitorFromPoint(pointer, nearest)
    info = MonitorInfo(ctypes.sizeof(MonitorInfo))
    if not monitor or not _user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
        return None
    dpi = BASE_DPI
    try:
        if hwnd is not None:
            _user32.GetDpiForWindow.argtypes = (wintypes.HWND,)
            dpi = _user32.GetDpiForWindow(hwnd) or BASE_DPI
        else:
            read_dpi = ctypes.windll.shcore.GetDpiForMonitor
            read_dpi.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.POINTER(wintypes.UINT), ctypes.POINTER(wintypes.UINT))
            x, y = wintypes.UINT(), wintypes.UINT()
            if read_dpi(monitor, 0, ctypes.byref(x), ctypes.byref(y)) == 0 and x.value:
                dpi = x.value
    except (AttributeError, OSError):
        pass
    return Display(Bounds.from_rect(info.work), dpi)


def frame_size(hwnd: int, display: Display) -> tuple[int, int]:
    rect = wintypes.RECT()
    try:
        adjust = _user32.AdjustWindowRectExForDpi
        adjust.argtypes = (ctypes.POINTER(wintypes.RECT), wintypes.DWORD,
                           wintypes.BOOL, wintypes.DWORD, wintypes.UINT)
        if adjust(ctypes.byref(rect), _user32.GetWindowLongW(hwnd, -16), False,
                  _user32.GetWindowLongW(hwnd, -20), display.dpi):
            return rect.right - rect.left, rect.bottom - rect.top
    except AttributeError:
        pass
    return display.pixels(16), display.pixels(39)


def get_bounds(hwnd: int) -> Bounds | None:
    rect = wintypes.RECT()
    return Bounds.from_rect(rect) if _user32.GetWindowRect(hwnd, ctypes.byref(rect)) else None


def set_bounds(hwnd: int, bounds: Bounds) -> None:
    _user32.SetWindowPos(hwnd, None, bounds.x, bounds.y, bounds.width, bounds.height, 0x0014)

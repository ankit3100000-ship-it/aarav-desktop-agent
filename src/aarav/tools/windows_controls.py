"""Sound volume, screen brightness and media keys, through Windows' own functions."""

import ctypes
import uuid
from ctypes import wintypes

_ole = ctypes.windll.ole32
_kernel = ctypes.WinDLL("kernel32", use_last_error=True)
_kernel.CreateFileW.restype = wintypes.HANDLE
_kernel.DeviceIoControl.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p,
    wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p,
]  # fmt: skip
_kernel.CloseHandle.argtypes = [wintypes.HANDLE]
MEDIA_KEYS = {"play_pause": 0xB3, "next": 0xB0, "previous": 0xB1}


def _guid(text: str):
    return (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)


def _call(thing: ctypes.c_void_p, number: int, *arguments) -> None:
    """Call a COM method by its place in the object's table. Raises OSError on failure."""
    table = ctypes.cast(thing, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    kinds = [type(a) if isinstance(a, ctypes._SimpleCData) else ctypes.c_void_p for a in arguments]
    method = ctypes.WINFUNCTYPE(ctypes.HRESULT, ctypes.c_void_p, *kinds)(table[number])
    method(thing, *arguments)


def _release(thing: ctypes.c_void_p) -> None:
    if thing:
        table = ctypes.cast(thing, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(table[2])(thing)


class _Speakers:
    """The volume control of the speakers in use now."""

    def __enter__(self) -> ctypes.c_void_p:
        _ole.CoInitializeEx(None, 2)  # harmless when Qt has already done it
        self._things = [ctypes.c_void_p() for _ in range(3)]
        finder, speakers, volume = self._things
        failed = _ole.CoCreateInstance(
            _guid("BCDE0395-E52F-467C-8E3D-C4579291692E"), None, 1,
            _guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), ctypes.byref(finder),
        )  # fmt: skip
        if failed:
            raise OSError("Windows gave no access to the speakers")
        _call(finder, 4, ctypes.c_int(0), ctypes.c_int(1), ctypes.byref(speakers))
        _call(
            speakers, 3, _guid("5CDF2C82-841E-4546-9722-0CF74078229A"), ctypes.c_ulong(1),
            ctypes.c_void_p(None), ctypes.byref(volume),
        )  # fmt: skip
        return volume

    def __exit__(self, *_: object) -> None:
        for thing in reversed(self._things):
            _release(thing)


def volume() -> tuple[int, bool]:
    """Percent, and whether the sound is switched off."""
    level, muted = ctypes.c_float(), ctypes.c_int()
    with _Speakers() as speakers:
        _call(speakers, 9, ctypes.byref(level))
        _call(speakers, 15, ctypes.byref(muted))
    return round(level.value * 100), bool(muted.value)


def set_volume(percent: int) -> None:
    with _Speakers() as speakers:
        _call(speakers, 7, ctypes.c_float(percent / 100), ctypes.c_void_p(None))


def set_muted(muted: bool) -> None:
    with _Speakers() as speakers:
        _call(speakers, 14, ctypes.c_int(muted), ctypes.c_void_p(None))


def _screen(code: int, send: bytes | None, room: int) -> bytes:
    screen = _kernel.CreateFileW(r"\\.\LCD", 0xC0000000, 3, None, 3, 0, None)
    if screen in (None, wintypes.HANDLE(-1).value):
        raise OSError("this screen has no brightness control")
    answer, size = ctypes.create_string_buffer(max(room, 1)), wintypes.DWORD()
    try:
        if not _kernel.DeviceIoControl(
            screen, code, send, len(send or b""), answer, room, ctypes.byref(size), None
        ):
            raise OSError(ctypes.get_last_error(), "brightness was refused")
    finally:
        _kernel.CloseHandle(screen)
    return answer.raw[: size.value]


def brightness() -> int:
    """Percent on the laptop's own screen."""
    answer = _screen(0x230498, None, 3)
    return answer[1] if answer[0] != 2 else answer[2]  # plugged in, or on battery


def set_brightness(percent: int) -> None:
    _screen(0x23049C, bytes([3, percent, percent]), 0)


def press(key: str) -> None:
    ctypes.windll.user32.keybd_event(MEDIA_KEYS[key], 0, 1, 0)
    ctypes.windll.user32.keybd_event(MEDIA_KEYS[key], 0, 3, 0)

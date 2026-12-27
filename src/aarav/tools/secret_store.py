"""Keeps one secret in the Windows Credential Manager, encrypted for this Windows user."""

import ctypes
from ctypes import wintypes

_GENERIC, _ON_THIS_PC = 1, 2


class _Credential(ctypes.Structure):
    _fields_ = [
        ("Flags", wintypes.DWORD),
        ("Type", wintypes.DWORD),
        ("TargetName", wintypes.LPWSTR),
        ("Comment", wintypes.LPWSTR),
        ("LastWritten", wintypes.FILETIME),
        ("BlobSize", wintypes.DWORD),
        ("Blob", ctypes.POINTER(ctypes.c_char)),
        ("Persist", wintypes.DWORD),
        ("AttributeCount", wintypes.DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", wintypes.LPWSTR),
        ("UserName", wintypes.LPWSTR),
    ]


_windows = ctypes.WinDLL("advapi32", use_last_error=True)
_windows.CredWriteW.argtypes = [ctypes.POINTER(_Credential), wintypes.DWORD]
_windows.CredReadW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(ctypes.POINTER(_Credential)),
]  # fmt: skip
_windows.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
_windows.CredFree.argtypes = [ctypes.c_void_p]


class SecretStore:
    def __init__(self, name: str = "AARAV Tavily key") -> None:
        self._name = name

    def read(self) -> str:
        """The secret, or "" when there is none."""
        found = ctypes.POINTER(_Credential)()
        if not _windows.CredReadW(self._name, _GENERIC, 0, ctypes.byref(found)):
            return ""
        try:
            entry = found.contents
            return ctypes.string_at(entry.Blob, entry.BlobSize).decode("utf-8", "ignore")
        finally:
            _windows.CredFree(found)

    def save(self, secret: str) -> None:
        data = secret.encode()
        blob = ctypes.create_string_buffer(data, len(data))
        entry = _Credential(
            Type=_GENERIC, TargetName=self._name, BlobSize=len(data), Persist=_ON_THIS_PC, UserName="AARAV",
            Blob=ctypes.cast(blob, ctypes.POINTER(ctypes.c_char)),
        )  # fmt: skip
        if not _windows.CredWriteW(ctypes.byref(entry), 0):
            raise OSError("Windows could not store the key.")

    def delete(self) -> None:
        _windows.CredDeleteW(self._name, _GENERIC, 0)

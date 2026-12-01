"""Secret storage helpers.

On Windows, secrets are protected with DPAPI (CryptProtectData) so they can only
be decrypted by the same user account on the same machine. On other platforms a
clearly-marked plain fallback keeps local development/tests working.
"""
from __future__ import annotations

import base64
import ctypes
import os
import sys
from ctypes import wintypes

DPAPI_PREFIX = "dpapi:v1:"
PLAIN_PREFIX = "plain:v1:"


class DATA_BLOB(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_byte)),
    ]


def _is_windows() -> bool:
    return os.name == "nt"


def _blob(data: bytes) -> DATA_BLOB:
    buf = (ctypes.c_byte * len(data)).from_buffer_copy(data)
    return DATA_BLOB(len(data), buf)


def _bytes(blob: DATA_BLOB) -> bytes:
    return bytes(ctypes.string_at(blob.pbData, blob.cbData))


def _crypt(data: bytes, protect: bool) -> bytes:
    dll = ctypes.WinDLL("crypt32.dll", use_last_error=True)
    func = dll.CryptProtectData if protect else dll.CryptUnprotectData
    func.argtypes = [
        ctypes.POINTER(DATA_BLOB),  # pDataIn
        ctypes.c_wchar_p,           # szDataDescr
        ctypes.POINTER(DATA_BLOB),  # pOptionalEntropy
        wintypes.HANDLE,            # pvReserved
        ctypes.c_void_p,            # pPromptStruct
        wintypes.DWORD,             # dwFlags
        ctypes.POINTER(DATA_BLOB),  # pDataOut
    ]
    func.restype = wintypes.BOOL
    src = _blob(data)
    out = DATA_BLOB()
    ok = func(ctypes.byref(src), "ClipForge", None, None, None, 0, ctypes.byref(out))
    if not ok:
        err = ctypes.get_last_error()
        raise OSError(f"DPAPI {'encrypt' if protect else 'decrypt'} failed (error {err})")
    try:
        return _bytes(out)
    finally:
        if out.pbData:
            ctypes.windll.kernel32.LocalFree(out.pbData)


def encrypt(secret: str) -> str:
    """Return a storable token for ``secret`` (empty string stays empty)."""
    if not secret:
        return ""
    if _is_windows():
        try:
            raw = _crypt(secret.encode("utf-8"), protect=True)
            return DPAPI_PREFIX + base64.b64encode(raw).decode("ascii")
        except OSError:
            # Never lose user configuration because DPAPI is unavailable.
            pass
    return PLAIN_PREFIX + base64.b64encode(secret.encode("utf-8")).decode("ascii")


def decrypt(token: str | None) -> str:
    """Reverse :func:`encrypt`. Legacy plaintext values are returned as-is."""
    if not token:
        return ""
    if token.startswith(DPAPI_PREFIX):
        if not _is_windows():
            return ""
        try:
            raw = base64.b64decode(token[len(DPAPI_PREFIX):], validate=True)
            return _crypt(raw, protect=False).decode("utf-8")
        except Exception:
            return ""
    if token.startswith(PLAIN_PREFIX):
        try:
            return base64.b64decode(token[len(PLAIN_PREFIX):], validate=True).decode("utf-8")
        except Exception:
            return ""
    # Legacy value saved before encryption existed.
    return token


def is_encrypted(token: str | None) -> bool:
    return bool(token and token.startswith(DPAPI_PREFIX))

from __future__ import annotations

import ctypes
import logging
import os
import sys
import threading
from pathlib import Path

from ..paths import app_data_dir

_log = logging.getLogger(__name__)

_ENTROPY = b"gotham.memory.v1"
_MAGIC = b"GTHM1"
_IS_WINDOWS = sys.platform == "win32"
_IS_MACOS = sys.platform == "darwin"

try:  # Apple platforms use AES-256-GCM with a per-user key held in a 0600 file.
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM as _AESGCM
except Exception:  # pragma: no cover - cryptography is a macOS-only requirement
    _AESGCM = None

AVAILABLE = _IS_WINDOWS or (_IS_MACOS and _AESGCM is not None)

if _IS_WINDOWS:
    from ctypes import wintypes

    class _Blob(ctypes.Structure):
        _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

    _crypt32 = ctypes.WinDLL("crypt32")
    _kernel32 = ctypes.WinDLL("kernel32")
    _kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    _kernel32.LocalFree.restype = ctypes.c_void_p

    def _blob(data: bytes) -> _Blob:
        buf = ctypes.create_string_buffer(data, len(data))
        b = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
        b._keep = buf
        return b

    def _dpapi(fn, data: bytes) -> bytes:
        src, ent, out = _blob(data), _blob(_ENTROPY), _Blob()
        if not fn(ctypes.byref(src), None, ctypes.byref(ent), None, None, 0x1, ctypes.byref(out)):
            raise OSError(ctypes.get_last_error() or "DPAPI failure")
        try:
            return ctypes.string_at(out.pbData, out.cbData)
        finally:
            _kernel32.LocalFree(out.pbData)


_key_lock = threading.Lock()
_key_cache: tuple[Path, bytes] | None = None


def _master_key() -> bytes:
    global _key_cache
    path = app_data_dir() / "vault.key"
    with _key_lock:
        if _key_cache is not None and _key_cache[0] == path:
            return _key_cache[1]
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            key = path.read_bytes()
            if len(key) == 32:
                _key_cache = (path, key)
                return key
        except FileNotFoundError:
            pass
        key = os.urandom(32)
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            key = path.read_bytes()
        else:
            try:
                os.write(fd, key)
            finally:
                os.close(fd)
            os.chmod(path, 0o600)
        if len(key) != 32:
            raise ValueError(f"invalid Gotham vault key at {path}")
        _key_cache = (path, key)
        return key


def protect(data: bytes) -> bytes:
    if _IS_WINDOWS:
        return _dpapi(lambda s, d, e, r, p, f, o: _crypt32.CryptProtectData(s, d, e, r, p, f, o), data)
    if _IS_MACOS and _AESGCM is not None:
        try:
            nonce = os.urandom(12)
            sealed = _AESGCM(_master_key()).encrypt(nonce, data, _ENTROPY)
            return _MAGIC + nonce + sealed
        except Exception as e:  # keep the app usable if the key cannot be created
            _log.warning("macOS encryption unavailable, storing data unencrypted: %s", e)
    return data


def unprotect(data: bytes) -> bytes:
    if data.startswith(_MAGIC):
        if _AESGCM is None:
            raise ValueError("this Gotham data is encrypted and requires the 'cryptography' package")
        nonce, sealed = data[len(_MAGIC):len(_MAGIC) + 12], data[len(_MAGIC) + 12:]
        return _AESGCM(_master_key()).decrypt(nonce, sealed, _ENTROPY)
    if _IS_WINDOWS:
        return _dpapi(lambda s, d, e, r, p, f, o: _crypt32.CryptUnprotectData(s, None, e, r, p, f, o), data)
    return data

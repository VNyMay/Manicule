import os
import re
import shutil
import sys
import tempfile
import threading
import time
from pathlib import Path

NAME = re.compile(r"^essay-(?:chrome|studio)-(?:(\d{1,10})-)?[a-z0-9_]+$")
LEGACY_AGE = 24 * 3600
STARTED = []
LOCK = threading.Lock()


def running(pid):
    if pid == os.getpid():
        return True
    if pid <= 0 or pid > 0xFFFFFFFF:
        return False
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.OpenProcess.restype = wintypes.HANDLE
        kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        kernel.GetExitCodeProcess.argtypes = (wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD))
        kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
        handle = kernel.OpenProcess(0x1000, False, pid)
        if not handle:
            return ctypes.get_last_error() != 87
        try:
            code = wintypes.DWORD()
            if not kernel.GetExitCodeProcess(handle, ctypes.byref(code)):
                return True
            return code.value == 259
        finally:
            kernel.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except OSError:
        return True
    return True


def sweep(folder=None):
    try:
        root = Path(folder or tempfile.gettempdir())
        now = time.time()
        for path in root.iterdir():
            try:
                found = NAME.match(path.name)
                if not found or path.is_symlink() or not path.is_dir():
                    continue
                if found.group(1) is None:
                    stale = now - path.stat().st_mtime > LEGACY_AGE
                else:
                    stale = not running(int(found.group(1)))
                if stale:
                    shutil.rmtree(path, ignore_errors=True)
            except Exception:
                continue
    except Exception:
        pass


def tidy():
    try:
        with LOCK:
            if STARTED:
                return
            STARTED.append(True)
        threading.Thread(target=sweep, daemon=True).start()
    except Exception:
        pass

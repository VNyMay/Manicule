import hashlib
import os
import sys
import threading
import time

YOUNG = 2 * 10**9
KNOWN = {}
LOCK = threading.Lock()


def changed_at(path, facts):
    if sys.platform != "win32":
        return facts.st_ctime_ns
    import ctypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileW.restype = ctypes.c_void_p
    kernel.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
    kernel.GetFileInformationByHandleEx.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel.CreateFileW(str(path), 0x80, 7, None, 3, 0x02000000, None)
    if handle in (None, ctypes.c_void_p(-1).value):
        return 0
    try:
        times = (ctypes.c_int64 * 5)()
        found = kernel.GetFileInformationByHandleEx(handle, 0, times, ctypes.sizeof(times))
        return max(0, times[3] - 116444736000000000) * 100 if found and times[3] else 0
    finally:
        kernel.CloseHandle(handle)


def facts_of(path):
    try:
        found = os.stat(path)
        changed = changed_at(path, found)
    except (OSError, ValueError):
        return None
    if time.time_ns() - changed < YOUNG:
        changed = 0
    return [found.st_size, found.st_mtime_ns, changed, found.st_ino]


def digest_of(path):
    digest = hashlib.sha1()
    with open(path, "rb") as data:
        while part := data.read(1 << 20):
            digest.update(part)
    return digest.hexdigest()


def identity(path):
    facts = facts_of(path)
    if facts is None:
        return None
    key = str(path)
    with LOCK:
        known = KNOWN.get(key)
    if known and facts[2] and known[:4] == facts:
        return known
    try:
        made = [*facts, digest_of(path)]
    except OSError:
        return None
    with LOCK:
        if len(KNOWN) > 4000:
            KNOWN.clear()
        KNOWN[key] = made
    return made


def same(path, known):
    now = identity(path)
    return now is None if known is None else now is not None and [now[0], now[4]] == [known[0], known[4]]


def quick_same(path, known):
    facts = facts_of(path)
    if known and facts and facts[2] and facts == known[:4]:
        return True
    return same(path, known)

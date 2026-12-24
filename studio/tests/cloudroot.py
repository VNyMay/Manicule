import ctypes
import sys
import threading
import time
import uuid
from ctypes import wintypes
from pathlib import Path

READY = sys.platform == "win32"


class Registration(ctypes.Structure):
    _fields_ = [
        ("size", ctypes.c_uint32),
        ("name", ctypes.c_wchar_p),
        ("version", ctypes.c_wchar_p),
        ("root", ctypes.c_char_p),
        ("root_length", ctypes.c_uint32),
        ("file", ctypes.c_char_p),
        ("file_length", ctypes.c_uint32),
        ("guid", ctypes.c_ubyte * 16),
    ]


class Policies(ctypes.Structure):
    _fields_ = [
        ("size", ctypes.c_uint32),
        ("hydration", ctypes.c_uint16),
        ("hydration_more", ctypes.c_uint16),
        ("population", ctypes.c_uint16),
        ("population_more", ctypes.c_uint16),
    ] + [(name, ctypes.c_uint32) for name in ("in_sync", "hard_link", "manage")]


class Asked(ctypes.Structure):
    _fields_ = [
        ("size", ctypes.c_uint32),
        ("connection", ctypes.c_int64),
        ("context", ctypes.c_void_p),
        ("volume_guid", ctypes.c_wchar_p),
        ("volume_name", ctypes.c_wchar_p),
        ("volume_serial", ctypes.c_uint32),
        ("root_id", ctypes.c_int64),
        ("root", ctypes.c_void_p),
        ("root_length", ctypes.c_uint32),
        ("file_id", ctypes.c_int64),
        ("file_size", ctypes.c_int64),
        ("file", ctypes.c_void_p),
        ("file_length", ctypes.c_uint32),
        ("path", ctypes.c_wchar_p),
        ("transfer", ctypes.c_int64),
        ("priority", ctypes.c_ubyte),
        ("vector", ctypes.c_void_p),
        ("process", ctypes.c_void_p),
        ("request", ctypes.c_int64),
    ]


class Range(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("flags", ctypes.c_uint64), ("offset", ctypes.c_int64), ("length", ctypes.c_int64)]


class Operation(ctypes.Structure):
    _fields_ = [
        ("size", ctypes.c_uint32),
        ("kind", ctypes.c_uint32),
        ("connection", ctypes.c_int64),
        ("transfer", ctypes.c_int64),
        ("vector", ctypes.c_void_p),
        ("status", ctypes.c_void_p),
        ("request", ctypes.c_int64),
    ]


class Sent(ctypes.Structure):
    _fields_ = [
        ("size", ctypes.c_uint64),
        ("flags", ctypes.c_uint32),
        ("status", ctypes.c_uint32),
        ("data", ctypes.c_char_p),
        ("offset", ctypes.c_int64),
        ("length", ctypes.c_int64),
    ]


ANSWER = ctypes.CFUNCTYPE(None, ctypes.POINTER(Asked), ctypes.POINTER(Range)) if READY else None


class Handler(ctypes.Structure):
    _fields_ = [("kind", ctypes.c_uint32), ("answer", ctypes.c_void_p)]


class CloudRoot:
    def __init__(self, path, name="OneDrive"):
        self.path, self.name = str(path), name
        self.library = ctypes.WinDLL("cldapi")
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.kernel.CreateFileW.restype = ctypes.c_void_p
        self.kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
        self.kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        self.library.CfUpdateSyncProviderStatus.argtypes = [ctypes.c_int64, ctypes.c_uint32]
        self.library.CfDisconnectSyncRoot.argtypes = [ctypes.c_int64]
        self.fetched, self.kept, self.delay, self.key = [], {}, 0, None

    def __enter__(self):
        about = Registration(ctypes.sizeof(Registration), self.name, "1", b"root", 4, b"file", 4, (ctypes.c_ubyte * 16)(*uuid.uuid4().bytes))
        rules = Policies(ctypes.sizeof(Policies), 2, 0, 3, 0, 0xF, 0, 0)
        self.sure(self.library.CfRegisterSyncRoot(self.path, ctypes.byref(about), ctypes.byref(rules), 0))
        self.connect()
        return self

    def __exit__(self, *args):
        self.disconnect()
        self.sure(self.library.CfUnregisterSyncRoot(self.path))

    def sure(self, code):
        if code:
            raise OSError(f"The test cloud answered {code & 0xFFFFFFFF:#x}")

    def connect(self):
        self.answer = ANSWER(self.send)
        self.table = (Handler * 2)(Handler(0, ctypes.cast(self.answer, ctypes.c_void_p)), Handler(0xFFFFFFFF, None))
        key = ctypes.c_int64()
        self.sure(self.library.CfConnectSyncRoot(self.path, self.table, None, 0, ctypes.byref(key)))
        self.key = key.value
        self.status(1)

    def disconnect(self):
        if self.key is not None:
            self.library.CfDisconnectSyncRoot(self.key)
            self.key = None

    def status(self, value):
        self.sure(self.library.CfUpdateSyncProviderStatus(self.key, value))

    def send(self, asked, wanted):
        info, span = asked.contents, wanted.contents
        name = ctypes.string_at(info.file, info.file_length).decode("utf-8")
        self.fetched.append(name)
        work = (info.connection, info.transfer, info.request, name, span.offset, span.length)
        threading.Thread(target=self.deliver, args=work, daemon=True).start()

    def deliver(self, connection, transfer, request, name, offset, length):
        time.sleep(self.delay)
        data = self.kept[name][offset : offset + length]
        operation = Operation(ctypes.sizeof(Operation), 0, connection, transfer, None, None, request)
        sent = Sent(ctypes.sizeof(Sent), 0, 0, data, offset, len(data))
        self.library.CfExecute(ctypes.byref(operation), ctypes.byref(sent))

    def convert(self, path, flags):
        path = Path(path)
        name = path.relative_to(self.path).as_posix().encode("utf-8")
        handle = self.kernel.CreateFileW(str(path), 0xC0000000, 7, None, 3, 0x02200000, None)
        try:
            self.sure(self.library.CfConvertToPlaceholder(ctypes.c_void_p(handle), name, len(name), flags, None, None))
        finally:
            self.kernel.CloseHandle(handle)

    def upload(self, path):
        self.convert(path, 1)

    def leave_online(self, path):
        self.kept[Path(path).relative_to(self.path).as_posix()] = Path(path).read_bytes()
        self.convert(path, 3)

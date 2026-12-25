import atexit
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from .setup import browser, browser_flags
from .temps import tidy

TIMEOUT = 90


def memory():
    try:
        if sys.platform == "win32":
            import ctypes

            class Status(ctypes.Structure):
                _fields_ = [("size", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(name, ctypes.c_ulonglong) for name in ("total", "free", "page", "page_free", "virtual", "virtual_free", "extended")]

            status = Status()
            status.size = ctypes.sizeof(Status)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
            return status.total
        return os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (AttributeError, OSError, ValueError):
        return 0


IDLE = 45 if 0 < memory() < 9 * 1024**3 else 180
RESTING = []
WATCHING = []
JOB = {}
HEAVY, PIECE = 8_000_000, 1 << 20


def tie_to_app(process):
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        if "handle" not in JOB:

            class Limits(ctypes.Structure):
                _fields_ = [
                    ("PerProcessUserTimeLimit", ctypes.c_int64),
                    ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD),
                    ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t),
                    ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t),
                    ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD),
                ]

            class Counters(ctypes.Structure):
                _fields_ = [(name, ctypes.c_uint64) for name in ("R", "W", "O", "RT", "WT", "OT")]

            class Extended(ctypes.Structure):
                _fields_ = [
                    ("BasicLimitInformation", Limits),
                    ("IoInfo", Counters),
                    ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t),
                    ("PeakJobMemoryUsed", ctypes.c_size_t),
                ]

            kernel.CreateJobObjectW.restype = wintypes.HANDLE
            handle = kernel.CreateJobObjectW(None, None)
            info = Extended()
            info.BasicLimitInformation.LimitFlags = 0x2000
            kernel.SetInformationJobObject(handle, 9, ctypes.byref(info), ctypes.sizeof(info))
            JOB["handle"] = handle
        kernel.AssignProcessToJobObject(wintypes.HANDLE(JOB["handle"]), wintypes.HANDLE(int(process._handle)))


class Session:
    def __init__(self):
        self.process = None
        self.socket = None
        self.profile = None
        self.counter = 0
        self.target = None
        self.events = []
        self.lock = threading.Lock()
        self.used = 0
        self.size = 0

    def alive(self):
        return self.process is not None and self.process.poll() is None and self.socket is not None

    def start(self, extra=()):
        from websockets.sync.client import connect

        tidy()
        self.profile = Path(tempfile.mkdtemp(prefix=f"essay-chrome-{os.getpid()}-"))
        flags = [flag for flag in browser_flags() if flag != "--headless"]
        self.process = subprocess.Popen(
            [
                browser(),
                "--headless",
                *flags,
                "--remote-debugging-port=0",
                f"--user-data-dir={self.profile}",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-extensions",
                "--disable-background-networking",
                "--disable-component-update",
                "--disable-breakpad",
                "--disable-sync",
                "--mute-audio",
                "--renderer-process-limit=1",
                "--disable-features=SpareRendererForSitePerProcess,Translate,OptimizationHints,MediaRouter,BackForwardCache",
                "--allow-file-access-from-files",
                *extra,
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        tie_to_app(self.process)
        marker = self.profile / "DevToolsActivePort"
        deadline = time.time() + 15
        found = []
        while time.time() < deadline:
            try:
                found = marker.read_text(encoding="utf-8").split()
            except OSError:
                found = []
            if len(found) >= 2:
                break
            time.sleep(0.03)
        if len(found) < 2:
            raise RuntimeError("Chrome did not start")
        port, path = found[:2]
        self.socket = connect(f"ws://127.0.0.1:{port}{path}", max_size=None, open_timeout=10)
        created = self.send("Target.createTarget", {"url": "about:blank"}, session=False)
        attached = self.send(
            "Target.attachToTarget", {"targetId": created["targetId"], "flatten": True}, session=False
        )
        self.target = attached["sessionId"]
        self.send("Page.enable")
        self.send("Runtime.enable")

    def send(self, method, params=None, session=True):
        self.counter += 1
        ident = self.counter
        message = {"id": ident, "method": method, "params": params or {}}
        if session and self.target:
            message["sessionId"] = self.target
        self.socket.send(json.dumps(message))
        deadline = time.time() + TIMEOUT
        while time.time() < deadline:
            reply = json.loads(self.socket.recv(timeout=TIMEOUT))
            if reply.get("id") == ident:
                if "error" in reply:
                    raise RuntimeError(f"{method}: {reply['error'].get('message')}")
                return reply.get("result", {})
            if "method" in reply:
                self.events.append(reply["method"])
        raise RuntimeError(f"{method} timed out")

    def wait(self, name):
        deadline = time.time() + TIMEOUT
        while time.time() < deadline:
            if name in self.events:
                self.events.remove(name)
                return
            reply = json.loads(self.socket.recv(timeout=TIMEOUT))
            if "method" in reply:
                self.events.append(reply["method"])
        raise RuntimeError(f"{name} timed out")

    def print_pdf(self, uri, pdf, light=False):
        self.events.clear()
        self.send("Page.navigate", {"url": uri})
        self.wait("Page.loadEventFired")
        self.send("Runtime.evaluate", {"expression": "document.fonts.ready.then(() => window.fitPages && fitPages())", "awaitPromise": True})
        result = self.send(
            "Page.printToPDF",
            {
                "preferCSSPageSize": True,
                "printBackground": True,
                "displayHeaderFooter": False,
                "generateDocumentOutline": not light,
                "generateTaggedPDF": not light,
                "transferMode": "ReturnAsStream" if self.size > HEAVY else "ReturnAsBase64",
            },
        )
        with open(pdf, "wb") as file:
            if "stream" in result:
                self.pour(result["stream"], file)
            else:
                file.write(base64.b64decode(result["data"]))
            self.size = file.tell()

    def pour(self, handle, file):
        while True:
            piece = self.send("IO.read", {"handle": handle, "size": PIECE})
            file.write(base64.b64decode(piece["data"]))
            if piece["eof"]:
                break
        self.send("IO.close", {"handle": handle})

    def stop(self):
        try:
            if self.socket is not None:
                self.socket.close()
        except Exception:
            pass
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self.process = self.socket = self.target = None
        if self.profile is not None:
            for attempt in range(10):
                shutil.rmtree(self.profile, ignore_errors=True)
                if not self.profile.exists():
                    break
                time.sleep(0.1)
            self.profile = None


SESSION = Session()
atexit.register(SESSION.stop)


def rested():
    if SESSION.alive() and time.time() - SESSION.used >= IDLE and SESSION.lock.acquire(blocking=False):
        try:
            if time.time() - SESSION.used >= IDLE:
                SESSION.stop()
        finally:
            SESSION.lock.release()
    for used, stop in RESTING:
        if time.time() - used() >= IDLE:
            stop()


def rest():
    while True:
        time.sleep(20)
        rested()


def watch():
    if not WATCHING:
        WATCHING.append(True)
        threading.Thread(target=rest, daemon=True).start()


def ready():
    if not SESSION.alive():
        SESSION.stop()
        SESSION.start()
    SESSION.used = time.time()
    watch()


def warm():
    def start():
        with SESSION.lock:
            try:
                ready()
            except Exception:
                SESSION.stop()

    if not SESSION.alive() and not SESSION.lock.locked():
        threading.Thread(target=start, daemon=True).start()


def print_pdf(page, pdf, light=False):
    with SESSION.lock:
        for attempt in range(2):
            try:
                ready()
                SESSION.print_pdf(page.as_uri(), pdf, light)
                SESSION.used = time.time()
                return
            except Exception:
                SESSION.stop()
                if attempt:
                    raise

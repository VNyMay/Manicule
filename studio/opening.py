import importlib.util
import json
import os
import random
import re
import socket
import subprocess
import sys
import zlib
from pathlib import Path

STUDIO = Path(__file__).resolve().parent
ASSET = re.compile(r'(?<= )((?:href|src)="[\w/.-]+\.(?:css|js))(?=")')
FOREVER = "max-age=31536000, immutable"


def mark():
    seen = zlib.crc32((STUDIO / "version.txt").read_bytes())
    for folder in (STUDIO, STUDIO / "vendor", STUDIO / "mani", STUDIO / "previews"):
        if folder.is_dir():
            with os.scandir(folder) as items:
                for item in sorted(items, key=lambda entry: entry.name):
                    if item.is_file():
                        facts = item.stat()
                        seen = zlib.crc32(f"{item.name}|{facts.st_size}|{facts.st_mtime_ns}".encode(), seen)
    return f"{seen:08x}"


def stamped(page, now):
    return ASSET.sub(rf"\g<1>?v={now}", page)


def door(port, host="127.0.0.1"):
    entry = socket.socket()
    try:
        entry.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE if sys.platform == "win32" else socket.SO_REUSEADDR, 1)
        entry.bind((host, port))
        entry.listen(256)
    except OSError:
        entry.close()
        return None
    return entry


def usual_door(memory):
    now = mark()
    try:
        kept = json.loads(memory.read_text(encoding="utf-8"))
        entry = door(int(kept["port"])) if kept["app"] == now else None
    except (OSError, ValueError, KeyError, TypeError, OverflowError):
        entry = None
    if entry:
        return entry
    for port in random.SystemRandom().sample(range(20000, 45000), 40):
        entry = door(port)
        if entry:
            try:
                memory.write_text(json.dumps({"port": port, "app": now}), encoding="utf-8")
            except OSError:
                pass
            return entry
    return door(0)


def address(entry):
    return f"http://127.0.0.1:{entry.getsockname()[1]}/"


def native(url):
    if sys.platform != "win32" or (os.environ.get("MANICULE_WINDOW") or os.environ.get("ESSAY_BUILDER_WINDOW")) == "chrome":
        return None
    try:
        if importlib.util.find_spec("webview") is None:
            return None
    except (ImportError, ValueError):
        return None
    runner = Path(sys.executable).with_name("pythonw.exe")
    command = [str(runner if runner.exists() else sys.executable), str(STUDIO / "native.py"), url]
    return subprocess.Popen(command, stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)

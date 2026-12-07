import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent

sys.path.insert(0, str(ROOT / "engine"))

from lib import temps  # noqa: E402


def dead_pid():
    child = subprocess.Popen([sys.executable, "-c", "pass"])
    child.wait()
    return child.pid


def folder(root, name, age=0):
    path = root / name
    (path / "Default").mkdir(parents=True)
    (path / "Default" / "Cookies").write_bytes(b"x" * 64)
    if age:
        stamp = time.time() - age
        os.utime(path, (stamp, stamp))
    return path


def test_running(root):
    failures = []
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        if not temps.running(child.pid):
            failures.append("a live child process should count as running")
    finally:
        child.kill()
        child.wait()
    if not temps.running(os.getpid()):
        failures.append("this process should count as running")
    if temps.running(dead_pid()):
        failures.append("a finished process should not count as running")
    return failures


def test_sweep(root):
    failures = []
    dead = dead_pid()
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        gone = [
            folder(root, f"essay-chrome-{dead}-ab12cd34"),
            folder(root, f"essay-studio-{dead}-zz_9yy8x"),
            folder(root, "essay-chrome-k3j4h5g6", age=48 * 3600),
            folder(root, "essay-studio-q1w2e3r4", age=25 * 3600),
        ]
        kept = [
            folder(root, f"essay-chrome-{os.getpid()}-ab12cd34"),
            folder(root, f"essay-studio-{os.getpid()}-ab12cd34"),
            folder(root, f"essay-chrome-{child.pid}-ab12cd34"),
            folder(root, "essay-chrome-m5n6b7v8"),
            folder(root, "essay-studio-p0o9i8u7", age=2 * 3600),
            folder(root, f"essay-docx-{dead}-ab12cd34"),
            folder(root, "other-folder", age=48 * 3600),
        ]
        loose = root / f"essay-chrome-{dead}-file0000"
        loose.write_text("x", encoding="utf-8")
        temps.sweep(root)
    finally:
        child.kill()
        child.wait()
    failures += [f"{path.name} should be removed" for path in gone if path.exists()]
    failures += [f"{path.name} should be kept" for path in kept if not path.exists()]
    if not loose.exists():
        failures.append("a file with a matching name should be left alone")
    temps.sweep(root / "missing")
    return failures


TESTS = [test_running, test_sweep]


def main():
    failures, passed = [], 0
    for test in TESTS:
        with tempfile.TemporaryDirectory() as temp:
            found = test(Path(temp))
        if found:
            failures += [f"{test.__name__}: {line}" for line in found]
            print(f"FAIL {test.__name__}")
        else:
            passed += 1
            print(f"ok   {test.__name__}")
    print(f"{passed}/{len(TESTS)} passed")
    if failures:
        print("\n".join(failures))
        sys.exit(1)
    print("OK: stale Chrome and studio temp folders are swept, live and recent ones stay")


if __name__ == "__main__":
    main()

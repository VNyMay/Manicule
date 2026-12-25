import json
import os
import subprocess
import sys
import threading
import time
import tkinter as tk
import urllib.error
import urllib.request
from pathlib import Path
from tkinter import messagebox

ROOT = Path(__file__).resolve().parent
STUDIO = ROOT / "studio"
ENGINE = ROOT / "engine"
INSTALLED = (ROOT / "installed.flag").is_file()
sys.path.insert(0, str(STUDIO))
NOTES = []
if INSTALLED and not (os.environ.get("MANICULE_DATA") or os.environ.get("ESSAY_BUILDER_DATA")):
    from storage import migrate

    LOCAL = Path(os.environ.get("LOCALAPPDATA") or Path.home())
    found, note = migrate(LOCAL / "Essay Builder", LOCAL / "Manicule")
    NOTES += [note] if note else []
    os.environ["MANICULE_DATA"] = str(found)
if INSTALLED:
    os.environ["PATH"] = str(ROOT / "node") + os.pathsep + os.environ.get("PATH", "")
DATA = Path(os.environ.get("MANICULE_DATA") or os.environ.get("ESSAY_BUILDER_DATA") or STUDIO)
DATA.mkdir(parents=True, exist_ok=True)
LOG = DATA / "studio.log"
LOCK = DATA / "running.json"
DOOR = DATA / "port.json"
LOG_LIMIT = 1_000_000
CONFIG = DATA / "launcher.json"

if sys.platform == "win32":
    import ctypes

    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("VNyMay.Manicule")
    except (AttributeError, OSError):
        pass
    original = subprocess.Popen.__init__

    def quiet(self, *args, **kwargs):
        kwargs["creationflags"] = kwargs.get("creationflags", 0) | 0x08000000
        original(self, *args, **kwargs)

    subprocess.Popen.__init__ = quiet

if LOG.is_file() and LOG.stat().st_size > LOG_LIMIT:
    try:
        LOG.write_bytes(LOG.read_bytes()[-LOG_LIMIT // 4 :])
    except OSError:
        pass
sys.stdout = sys.stderr = LOG.open("a", encoding="utf-8", errors="replace")
for note in NOTES:
    print(note, flush=True)
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(STUDIO))

import opening  # noqa: E402


def alive(port, patience):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=patience) as answer:
            return json.loads(answer.read()) == {"ok": True}
    except (OSError, ValueError):
        return False


def running():
    for memory, patience, ready in ((LOCK, 1.5, True), (DOOR, 10, False)):
        try:
            port = int(json.loads(memory.read_text(encoding="utf-8"))["port"])
        except (OSError, ValueError, KeyError, TypeError):
            continue
        free = opening.door(port)
        if free:
            free.close()
        elif alive(port, patience):
            return port, ready
    return None, False


def let_go():
    try:
        if json.loads(LOCK.read_text(encoding="utf-8")).get("pid") == os.getpid():
            LOCK.unlink()
    except (OSError, ValueError, AttributeError):
        pass


def second_window(url):
    window = opening.native(url)
    try:
        if window and window.wait(3) == 0:
            return
    except subprocess.TimeoutExpired:
        return
    import serve

    serve.launch(url)


def send(port, route, body):
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{route}",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        urllib.request.urlopen(request, timeout=30).read()
    except urllib.error.HTTPError as error:
        return json.loads(error.read()).get("error", "This document could not be opened")
    return ""


def make_shortcut():
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    runner = pythonw if pythonw.exists() else Path(sys.executable)
    script = (
        "$d=[Environment]::GetFolderPath('Desktop');"
        "$s=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $d 'Manicule.lnk'));"
        "$s.TargetPath='{target}';$s.Arguments='\"{launcher}\"';"
        "$s.WorkingDirectory='{root}';$s.IconLocation='{icon}';$s.Save()"
    ).format(
        target=runner,
        launcher=ROOT / "Manicule.pyw",
        root=ROOT,
        icon=STUDIO / "icon.ico",
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True)


def offer_shortcut(root):
    config = json.loads(CONFIG.read_text(encoding="utf-8")) if CONFIG.exists() else {}
    if config.get("asked") or sys.platform != "win32" or INSTALLED:
        return
    config["asked"] = True
    CONFIG.write_text(json.dumps(config), encoding="utf-8")
    if messagebox.askyesno("Manicule", "Add Manicule to your desktop?", parent=root):
        make_shortcut()


def refresh_rate():
    if sys.platform != "win32":
        return 60
    try:
        import ctypes

        screen = ctypes.windll.user32.GetDC(0)
        rate = ctypes.windll.gdi32.GetDeviceCaps(screen, 116)
        ctypes.windll.user32.ReleaseDC(0, screen)
    except (AttributeError, OSError):
        return 60
    return rate if rate > 1 else 60


class Note:
    def __init__(self, canvas, item):
        self.canvas = canvas
        self.item = item

    text = "Starting"

    def config(self, text):
        Note.text = text
        if self.canvas.itemcget(self.item, "text"):
            self.canvas.itemconfig(self.item, text=text)


def fade(start, end, amount):
    amount = max(0.0, min(1.0, amount))
    return "#" + "".join(f"{round(a + (b - a) * amount):02x}" for a, b in zip(start, end))


def splash():
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass
    root = tk.Tk()
    if sys.platform != "win32":
        try:
            root.iconphoto(True, tk.PhotoImage(file=str(STUDIO / "icon.png")))
        except tk.TclError:
            pass
    root.overrideredirect(True)
    root.attributes("-topmost", True)
    scale = max(1.0, root.winfo_fpixels("1i") / 96)
    width, height = round(560 * scale), round(340 * scale)
    x = (root.winfo_screenwidth() - width) // 2
    y = (root.winfo_screenheight() - height) // 2
    root.geometry(f"{width}x{height}+{x}+{y}")
    canvas = tk.Canvas(root, width=width, height=height, highlightthickness=0, bd=0, bg="#1f2660")
    canvas.pack()
    film = {"shown": None, "sky": (0x2B, 0x35, 0x82)}
    try:
        from PIL import Image, ImageTk
        from reel import Reel

        film["intro"] = Reel(STUDIO / "launch.webp")
        film["loop"] = Reel(STUDIO / "launch-loop.webp")
        film["item"] = canvas.create_image(0, 0, anchor="nw")

        def show(reel, index, frame):
            if film["shown"] == (reel, index):
                return
            if frame.size == (width * 2, height * 2):
                frame = frame.reduce(2)
            elif frame.size != (width, height):
                frame = frame.resize((width, height), Image.LANCZOS, reducing_gap=2.0)
            film["sky"] = frame.getpixel((width // 2, round(268 * scale)))
            film["photo"] = ImageTk.PhotoImage(frame)
            canvas.itemconfig(film["item"], image=film["photo"])
            film["shown"] = (reel, index)

        def play(elapsed):
            intro = film["intro"]
            if not intro.done(elapsed * 1000):
                show("intro", *intro.at(elapsed * 1000))
                return
            show("loop", *film["loop"].at((elapsed * 1000 - intro.length), loop=True))

        film["play"] = play
        play(0)
    except Exception:
        canvas.create_text(width // 2, round(150 * scale), text="Manicule", font=("Segoe UI", 18, "bold"), fill="white")
    if sys.platform == "win32":
        try:
            import ctypes

            root.update_idletasks()
            frame = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
            ctypes.windll.dwmapi.DwmSetWindowAttribute(frame, 33, ctypes.byref(ctypes.c_int(2)), 4)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(frame, 34, ctypes.byref(ctypes.c_int(0x4C1F19)), 4)
        except Exception:
            pass
    note = canvas.create_text(width // 2, round(268 * scale), text="", font=("Segoe UI", 9), fill="#c3c8e6")
    started = time.time()
    root.film_done = lambda: "intro" not in film or film["intro"].done((time.time() - started) * 1000)
    period = 1 / refresh_rate()
    shown = {"beat": -1}

    def tick():
        elapsed = time.time() - started
        beat = int(elapsed / period)
        if beat == shown["beat"]:
            root.after(1, tick)
            return
        shown["beat"] = beat
        if "play" in film:
            film["play"](elapsed)
        if elapsed >= 1.25:
            canvas.itemconfig(note, text=Note.text, fill=fade(film["sky"][:3], (0xC3, 0xC8, 0xE6), 1 - (1 - (elapsed - 1.25) / 0.35) ** 3))
        root.after(1, tick)

    tick()
    return root, Note(canvas, note)


def main():
    essay = sys.argv[1] if len(sys.argv) > 1 else None
    port, ready = running()
    if port:
        wrong = send(port, "/api/open", {"path": str(Path(essay).resolve())}) if essay else ""
        if wrong:
            root = tk.Tk()
            root.withdraw()
            messagebox.showerror("Manicule", wrong, parent=root)
        elif ready:
            second_window(f"http://127.0.0.1:{port}/")
        return
    root, status = splash()
    outcome = {"note": "Starting"}

    def start():
        early = None
        try:
            door = opening.usual_door(DOOR)
            early = opening.native(opening.address(door)) if INSTALLED else None
            import serve
            from lib import setup

            outcome["note"] = "Preparing, the first start can take a minute"
            outcome["setup"] = setup.runtime.NOTE
            setup.ensure()
            outcome.pop("setup")
            outcome["note"] = "Opening"
            server, url = serve.create(essay, door=door)
            LOCK.write_text(json.dumps({"port": server.server_address[1], "pid": os.getpid()}), encoding="utf-8")
            outcome["server"] = server
            outcome["worker"] = threading.Thread(target=server.serve_forever, daemon=True)
            outcome["worker"].start()
            serve.launch(url, early)
            serve.shown()
        except BaseException as error:
            if early:
                early.kill()
            outcome["error"] = f"{type(error).__name__}: {error}"
        outcome["done"] = True

    def poll():
        live = outcome.get("setup")
        status.config(text=live["text"] if live and live["text"] else outcome["note"])
        if outcome.get("done") and root.film_done():
            root.quit()
        else:
            root.after(150, poll)

    threading.Thread(target=start, daemon=True).start()
    root.after(150, poll)
    root.mainloop()
    if "error" in outcome:
        messagebox.showerror("Manicule", outcome["error"], parent=root)
        return
    root.withdraw()
    offer_shortcut(root)
    root.destroy()
    import serve

    try:
        outcome["worker"].join()
        outcome["server"].server_close()
        serve.anchor.drain()
        serve.DRAWN.keep()
        serve.BACKUP.finish()
    finally:
        let_go()
        serve.shutil.rmtree(serve.STATE.work, ignore_errors=True)


if __name__ == "__main__":
    main()

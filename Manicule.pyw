import json
import os
import subprocess
import sys
import threading
import time
import tkinter as tk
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

sys.stdout = sys.stderr = LOG.open("a", encoding="utf-8", errors="replace")
for note in NOTES:
    print(note, flush=True)
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(STUDIO))


def alive(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=1.5):
            return True
    except OSError:
        return False


def running():
    if not LOCK.exists():
        return None
    try:
        port = json.loads(LOCK.read_text(encoding="utf-8"))["port"]
    except (ValueError, KeyError):
        return None
    return port if alive(port) else None


def send(port, route, body):
    request = urllib.request.Request(
        f"http://127.0.0.1:{port}{route}",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    urllib.request.urlopen(request, timeout=10).read()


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
    width, height = round(380 * scale), round(240 * scale)
    x = (root.winfo_screenwidth() - width) // 2
    y = (root.winfo_screenheight() - height) // 2
    root.geometry(f"{width}x{height}+{x}+{y}")
    canvas = tk.Canvas(root, width=width, height=height, highlightthickness=0, bd=0, bg="#6271bb")
    canvas.pack()
    film = {"shown": -1}
    try:
        from PIL import Image, ImageTk

        film["reel"] = Image.open(STUDIO / "launch.webp")
        film["count"] = getattr(film["reel"], "n_frames", 1)
        film["item"] = canvas.create_image(0, 0, anchor="nw")

        def show(index):
            if index == film["shown"]:
                return
            film["reel"].seek(index)
            frame = film["reel"].convert("RGB")
            if frame.size != (width, height):
                frame = frame.resize((width, height), Image.LANCZOS)
            film["photo"] = ImageTk.PhotoImage(frame)
            canvas.itemconfig(film["item"], image=film["photo"])
            film["shown"] = index

        film["show"] = show
        show(0)
    except Exception:
        canvas.create_text(width // 2, round(150 * scale), text="Manicule", font=("Segoe UI", 18, "bold"), fill="white")
    if sys.platform == "win32":
        try:
            import ctypes

            root.update_idletasks()
            frame = ctypes.windll.user32.GetParent(root.winfo_id()) or root.winfo_id()
            ctypes.windll.dwmapi.DwmSetWindowAttribute(frame, 33, ctypes.byref(ctypes.c_int(2)), 4)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(frame, 34, ctypes.byref(ctypes.c_int(0xA85D4F)), 4)
        except Exception:
            pass
    left, right, line = round(160 * scale), round(220 * scale), round(204 * scale)
    thick = max(3, round(3 * scale))
    track = canvas.create_line(left, line, right, line, width=thick, capstyle="round", fill="#7f8bc9", state="hidden")
    moving = canvas.create_line(left, line, left, line, width=thick, capstyle="round", fill="#ffffff", state="hidden")
    note = canvas.create_text(width // 2, round(222 * scale), text="", font=("Segoe UI", 9), fill="#dfe3f5")
    started = time.time()
    root.film_done = lambda: time.time() - started >= film.get("count", 0) / 60 + 0.1
    reach = right - left
    block = reach * 0.34
    period = 1 / refresh_rate()
    shown = {"beat": -1}

    def tick():
        beat = int((time.time() - started) / period)
        if beat == shown["beat"]:
            root.after(1, tick)
            return
        shown["beat"] = beat
        if "show" in film:
            film["show"](min(film["count"] - 1, int((time.time() - started) * 60)))
        if not root.film_done():
            root.after(1, tick)
            return
        canvas.itemconfig(track, state="normal")
        canvas.itemconfig(note, text=Note.text)
        phase = ((time.time() - started) * 0.85) % 1.0
        eased = phase * phase * (3 - 2 * phase)
        head = left + (reach + block) * eased
        tail = head - block
        canvas.coords(moving, max(left, tail), line, min(right, head), line)
        canvas.itemconfig(moving, state="normal" if head > left and tail < right else "hidden")
        root.after(1, tick)

    tick()
    return root, Note(canvas, note)


def main():
    essay = sys.argv[1] if len(sys.argv) > 1 else None
    import serve

    port = running()
    if port:
        if essay:
            send(port, "/api/open", {"path": str(Path(essay).resolve())})
        serve.launch(f"http://127.0.0.1:{port}/")
        return
    root, status = splash()
    outcome = {"note": "Starting"}

    def start():
        try:
            from lib import setup

            outcome["note"] = "Preparing, the first start can take a minute"
            outcome["setup"] = setup.runtime.NOTE
            setup.ensure()
            outcome.pop("setup")
            outcome["note"] = "Opening"
            server, url = serve.create(essay)
            LOCK.write_text(json.dumps({"port": server.server_address[1]}), encoding="utf-8")
            outcome["worker"] = threading.Thread(target=server.serve_forever, daemon=True)
            outcome["worker"].start()
            serve.launch(url)
            time.sleep(1.2)
        except BaseException as error:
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
    try:
        outcome["worker"].join()
    finally:
        LOCK.unlink(missing_ok=True)
        serve.shutil.rmtree(serve.STATE.work, ignore_errors=True)


if __name__ == "__main__":
    main()

import json
import time

CODES = {" ": ("Space", 32), "Enter": ("Enter", 13), "Escape": ("Escape", 27), "Delete": ("Delete", 46), "Backspace": ("Backspace", 8), ".": ("Period", 190), ",": ("Comma", 188), "/": ("Slash", 191), "\\": ("Backslash", 220), "Tab": ("Tab", 9), "ContextMenu": ("ContextMenu", 93)}
CODES |= {name: (name, code) for code, name in enumerate(("PageUp", "PageDown", "End", "Home", "ArrowLeft", "ArrowUp", "ArrowRight", "ArrowDown"), 33)}
CODES |= {f"F{number}": (f"F{number}", 111 + number) for number in range(1, 13)}
CTRL = 2
SHIFT = 8


def key(app, name, mods=0):
    code, vk = CODES.get(name) or (f"Key{name.upper()}" if name.isalpha() else f"Digit{name}" if name.isdigit() else "", ord(name.upper()) if len(name) == 1 else 0)
    text = {" ": " ", "Enter": "\r"}.get(name, name if len(name) == 1 else "")
    shown = name.upper() if mods & 8 and len(name) == 1 and name.isalpha() else name
    base = {"key": shown, "code": code, "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk, "modifiers": mods}
    down = dict(base, type="keyDown")
    if text and not mods:
        down["text"] = text
    app.browser.send("Input.dispatchKeyEvent", down)
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))


def write(app, text, pause=0.06):
    for char in text:
        key(app, char)
        time.sleep(pause)


def spot(app, finder):
    return app.js(f"(() => {{ const node = {finder}; if (!node) return null; const box = node.getBoundingClientRect(); return [box.left + box.width / 2, box.top + box.height / 2]; }})()")


def click(app, finder, button="left"):
    app.js(f"(() => {{ const node = {finder}; if (!node) return 0; const box = node.getBoundingClientRect(); if (box.top < 0 || box.bottom > innerHeight) node.scrollIntoView({{ block: 'center', behavior: 'instant' }}); return 0; }})()")
    time.sleep(0.3)
    where = spot(app, finder)
    if not where:
        raise AssertionError(f"nothing to click: {finder}")
    x, y = where
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    time.sleep(0.05)
    for kind in ("mousePressed", "mouseReleased"):
        app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": button, "buttons": 1 if button == "left" else 2, "clickCount": 1})
    return where


def menu_item(label):
    return f"[...document.querySelectorAll('.menu:not(.leaving) button')].find((item) => item.textContent.trim() === {json.dumps(label)})"


def window(app, width, height, scale=1):
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": scale, "mobile": False})
    time.sleep(0.9)


def normal_window(app):
    window(app, 1280, 760, 1)


SIZES = ((1700, 1000, 1.5), (1280, 720, 1))

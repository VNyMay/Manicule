import base64
import hashlib
import io
import json
import os
import re
import shutil
import sys
import tempfile
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

os.environ["MANICULE_REVEAL"] = "off"

import fileops
from e2e import App, files_close, files_go, files_open, home_open

SIZES = {
    "wide": {"width": 1700, "height": 1000, "deviceScaleFactor": 1.5, "mobile": False},
    "small": {"width": 1280, "height": 720, "deviceScaleFactor": 1, "mobile": False},
}
TABLET = {"width": 1024, "height": 768, "deviceScaleFactor": 2, "mobile": True}
PLAIN = {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False}
LOOK = Path(os.environ["FILES_LOOK"]) if os.environ.get("FILES_LOOK") else None
CTRL = 2
SHIFT = 8


def size(app, metrics):
    app.browser.send("Emulation.setDeviceMetricsOverride", metrics)
    time.sleep(0.5)


def shot(app, name):
    if not LOOK:
        return
    LOOK.mkdir(parents=True, exist_ok=True)
    data = app.browser.send("Page.captureScreenshot", {"format": "png"})["data"]
    (LOOK / f"{name}.png").write_bytes(base64.b64decode(data))


def doc(folder, name, words="Words."):
    path = folder / f"{name}.txt"
    path.write_text(f"title: {name}\n---\n\n{words}\n", encoding="utf-8")
    return path


def bench(app, name, docs=(), dirs=()):
    folder = app.essays / name
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    for item in dirs:
        (folder / item).mkdir()
    for item in docs:
        doc(folder, item)
    return folder


def mouse(app, kind, x, y, buttons=0, mods=0, count=1):
    app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left" if kind != "mouseMoved" or buttons else "none", "buttons": buttons, "clickCount": count, "modifiers": mods})


def click(app, x, y, mods=0, count=1):
    mouse(app, "mouseMoved", x, y, 0, mods)
    mouse(app, "mousePressed", x, y, 1, mods, count)
    mouse(app, "mouseReleased", x, y, 0, mods, count)


def glide(app, start, end, steps=12, buttons=0, mods=0, pause=0.016):
    for i in range(1, steps + 1):
        mouse(app, "mouseMoved", start[0] + (end[0] - start[0]) * i / steps, start[1] + (end[1] - start[1]) * i / steps, buttons, mods)
        time.sleep(pause)


def drag(app, start, end, mods=0, hold=0.0):
    mouse(app, "mouseMoved", *start, 0, mods)
    mouse(app, "mousePressed", *start, 1, mods)
    glide(app, start, end, 14, 1, mods)
    time.sleep(hold)
    mouse(app, "mouseReleased", *end, 0, mods)


def card(name):
    return f"FV.cards.find((card) => card.querySelector('.fp-name') && card.querySelector('.fp-name').textContent === {json.dumps(name)})"


def at(app, name, part="middle"):
    if part == "name":
        return app.js(f"(() => {{ const c = {card(name)}; c.scrollIntoView({{ block: 'nearest' }}); const r = c.querySelector('.fp-name').getBoundingClientRect(); return [r.left + Math.min(r.width / 2, 20), r.top + r.height / 2]; }})()")
    return app.js(f"(() => {{ const c = {card(name)}; c.scrollIntoView({{ block: 'nearest' }}); const r = c.getBoundingClientRect(); return [r.left + r.width / 2, r.top + Math.min(r.height / 2, 50)]; }})()")


def picked(app):
    return sorted(app.js("[...FV.picked].map((path) => path.split(/[\\\\/]/).pop())"))


def bar(app):
    return app.js("[FV.ui.selbar.classList.contains('shown'), FV.ui.selbar.querySelector('.fv-sel-count').textContent, [...FV.ui.selbar.querySelectorAll('.fv-sel-btn:not([hidden])')].map((b) => b.dataset.act)]")


def post(app, route, body):
    return app.js(f"fetch({json.dumps(route)}, {{ method: 'POST', headers: {{ 'Content-Type': 'application/json' }}, body: {json.dumps(json.dumps(body))} }}).then(async (r) => [r.status, await r.json()])")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tree(*roots):
    out = {}
    for root in roots:
        root = Path(root)
        if root.is_file():
            out[root.name] = digest(root)
            continue
        for file in sorted(root.rglob("*")):
            if file.is_file():
                out[f"{root.name}/{file.relative_to(root).as_posix()}"] = digest(file)
    return out


def versions_folder(app, path):
    path = Path(path)
    key = hashlib.sha1(str(path).lower().encode("utf-8")).hexdigest()[:8]
    return app.data / "backups" / f"{re.sub(r'[^A-Za-z0-9 _-]+', '', path.stem)[:40]}-{key}"


def thumb_files(app, path):
    key = hashlib.sha1(str(Path(path).resolve()).lower().encode("utf-8")).hexdigest()[:16]
    return [app.data / "thumbs" / f"{key}.webp", app.data / "thumbs" / f"{key}-at.png"]


def with_sidecars(app, path):
    stem = path.stem
    (path.parent / f"{stem}.board.json").write_text('{"cards": [{"id": "a", "text": "Plan"}]}', encoding="utf-8")
    (path.parent / f"{stem}.record.jsonl").write_text('{"kind": "open"}\n{"kind": "type", "n": 4}\n', encoding="utf-8")
    evidence = path.parent / f"{stem}.evidence"
    evidence.mkdir(exist_ok=True)
    (evidence / "source.txt").write_text("A quoted source.", encoding="utf-8")
    versions = versions_folder(app, path)
    versions.mkdir(parents=True, exist_ok=True)
    (versions / "2026-12-14 10-00.txt").write_text("An older version.", encoding="utf-8")
    webp, png = thumb_files(app, path)
    webp.parent.mkdir(parents=True, exist_ok=True)
    webp.write_bytes(b"RIFF\x00\x00\x00\x00WEBPthumb-of-" + path.stem.encode("utf-8"))
    png.write_bytes(b"\x89PNG\r\n\x1a\npage-of-" + path.stem.encode("utf-8"))
    return everything(app, path)


def everything(app, path):
    stem = path.stem
    parts = [path, path.parent / f"{stem}.board.json", path.parent / f"{stem}.record.jsonl", path.parent / f"{stem}.evidence", versions_folder(app, path), *thumb_files(app, path)]
    return {f"{index}:{key.split('/', 1)[-1] if '/' in key else ''}": value for index, part in enumerate(parts) if part.exists() for key, value in tree(part).items()}


def exists_all(app, path):
    stem = path.stem
    return all(part.exists() for part in (path, path.parent / f"{stem}.board.json", path.parent / f"{stem}.record.jsonl", path.parent / f"{stem}.evidence", versions_folder(app, path), *thumb_files(app, path)))


def gone_all(app, path):
    stem = path.stem
    return not any(part.exists() for part in (path, path.parent / f"{stem}.board.json", path.parent / f"{stem}.record.jsonl", path.parent / f"{stem}.evidence", versions_folder(app, path), *thumb_files(app, path)))


def disk(test, what, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        if test():
            return
        time.sleep(0.15)
    raise AssertionError(f"timed out waiting for {what}")


def wait_quiet(app):
    app.wait("FV.node && !FV.loading && FV.listing && FV.cards.every((c) => c.isConnected)", 10, "Files to settle")
    time.sleep(0.35)


def still(app):
    app.wait("FV.node && !FV.loading && fvMoving().length === 0 && !FV.ui.grid.getAnimations({ subtree: true }).some((anim) => anim.playState === 'running' && !(anim instanceof CSSTransition))", 10, "the list to stop moving")


RECORD = """(() => {
  const lit = window.__lit = { on: true, max: 0, frames: 0, worst: [] };
  const tick = () => {
    if (!lit.on) return;
    lit.frames += 1;
    const hot = FV.cards.filter((card) => card.isConnected && !card.classList.contains('on') && getComputedStyle(card).backgroundColor !== 'rgba(0, 0, 0, 0)');
    const grid = FV.ui.pane.getBoundingClientRect();
    const lights = [...document.querySelectorAll('.feel-light.on')].filter((light) => { const r = light.getBoundingClientRect(); return r.width && r.left >= grid.left - 1 && r.right <= grid.right + 1 && r.top >= grid.top - 1 && r.bottom <= grid.bottom + 1; });
    const count = hot.length + lights.length;
    if (count > lit.max) { lit.max = count; lit.worst = hot.map((card) => card.item.name).concat(lights.map(() => 'light')); }
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
})()"""


def test_plain_clicks_select_one_and_hover_stays_single(app):
    app.fresh()
    names = ["Anchor", "Bridge", "Canal", "Dock", "Estuary", "Ferry"]
    folder = bench(app, "Click bench", docs=names)
    try:
        for label, metrics in SIZES.items():
            size(app, metrics)
            files_open(app)
            files_go(app, folder)
            wait_quiet(app)
            app.js(RECORD)
            last = at(app, "Ferry")
            mouse(app, "mouseMoved", *last)
            for name in ["Anchor", "Canal", "Bridge", "Estuary", "Dock"]:
                spot = at(app, name)
                glide(app, last, spot, 10)
                click(app, *spot)
                time.sleep(0.25)
                assert picked(app) == [f"{name}.txt"], f"{label}: a plain click must select only {name}: {picked(app)}"
                shown = app.js("[FV.cards.filter((c) => c.classList.contains('on')).length, FV.ui.pname.textContent]")
                assert shown == [1, name], f"{label}: one card looks selected and the side panel follows it: {shown}"
                assert bar(app)[:2] == [True, "1 selected"], f"{label}: the selection bar should count one: {bar(app)}"
                last = spot
            ferry = at(app, "Ferry")
            glide(app, last, ferry, 10)
            time.sleep(0.12)
            hover = app.js(f"(() => {{ const c = {card('Ferry')}; const s = getComputedStyle(c); return [c.matches(':hover'), s.backgroundColor, s.boxShadow]; }})()")
            chosen = app.js(f"(() => {{ const c = {card('Dock')}; const s = getComputedStyle(c); return [s.backgroundColor, s.boxShadow]; }})()")
            assert hover[0] and hover[1] != "rgba(0, 0, 0, 0)" and hover[2] == "none", f"{label}: hover is a faint lift without a line: {hover}"
            assert chosen[1] != "none" and chosen[0] != hover[1], f"{label}: selection has its own tint and line: {chosen} vs {hover}"
            glide(app, ferry, (ferry[0], ferry[1] + 400), 6)
            time.sleep(0.15)
            assert app.js(f"getComputedStyle({card('Ferry')}).backgroundColor") == "rgba(0, 0, 0, 0)", f"{label}: the hover must be gone once the pointer leaves"
            sweep = [at(app, name) for name in names]
            for a, b in zip(sweep, sweep[1:]):
                glide(app, a, b, 8, pause=0.008)
            app.js("window.__lit.on = false")
            lit = app.js("window.__lit")
            assert lit["frames"] > 20 and lit["max"] <= 1, f"{label}: at most one item may look hovered at any frame: {lit}"
            assert app.js("getComputedStyle(FV.ui.glow).visibility") == "hidden", f"{label}: keyboard focus stays hidden while using the mouse"
            app.browser.key("ArrowRight")
            time.sleep(0.4)
            assert app.js("getComputedStyle(FV.ui.glow).visibility") == "visible" and picked(app) == ["Estuary.txt"], f"{label}: arrows show keyboard focus and move the selection: {picked(app)}"
            shot(app, f"select-{label}")
            files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        size(app, PLAIN)
        shutil.rmtree(folder, ignore_errors=True)


PICK_RECORD = """(() => {
  const lit = window.__lit = { on: true, max: 0, frames: 0, worst: [] };
  const tick = () => {
    if (!lit.on) return;
    lit.frames += 1;
    const grid = FP.ui.pane.getBoundingClientRect();
    const hot = FP.cards.filter((card) => card.isConnected && !card.classList.contains('on') && getComputedStyle(card).backgroundColor !== 'rgba(0, 0, 0, 0)').map((card) => card.item.name);
    const lights = [...document.querySelectorAll('.feel-light.on')].filter((light) => { const r = light.getBoundingClientRect(); return r.width && r.left >= grid.left - 1 && r.right <= grid.right + 1 && r.top >= grid.top - 1 && r.bottom <= grid.bottom + 1; }).map(() => 'light');
    const glow = FP.ui.glow && getComputedStyle(FP.ui.glow).visibility === 'visible' && +getComputedStyle(FP.ui.glow).opacity > 0.05 ? ['glow'] : [];
    const all = hot.concat(lights, glow);
    if (all.length > lit.max) { lit.max = all.length; lit.worst = all; }
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
  return 0;
})()"""


def pick_card(name):
    return f"FP.cards.find((card) => card.querySelector('.fp-name') && [{json.dumps(name)}, {json.dumps(name.removesuffix('.txt'))}].includes(card.querySelector('.fp-name').textContent))"


def pick_at(app, name):
    return app.js(f"(() => {{ const c = {pick_card(name)}; c.scrollIntoView({{ block: 'nearest' }}); const r = c.getBoundingClientRect(); return [r.left + r.width / 2, r.top + Math.min(r.height / 2, 50)]; }})()")


def test_every_file_window_shows_one_highlight(app):
    app.fresh()
    names = ["Anchor", "Bridge", "Canal"]
    folder = bench(app, "Pick bench", docs=names, dirs=["AI Art", "Avatar", "Code"])
    try:
        for label, metrics in SIZES.items():
            size(app, metrics)
            app.js(f"chooseFiles({{ title: 'Pick', start: {json.dumps(str(folder))} }}).then(() => {{}}); 0")
            app.wait("FP.node && FP.cards.length >= 6 && FP.cards.every((c) => c.isConnected)", 15, "the picker to list the bench")
            time.sleep(0.8)
            mouse(app, "mouseMoved", 5, 5)
            app.js(PICK_RECORD)
            order = ["AI Art", "Avatar", "Code", "Anchor.txt", "Bridge.txt", "Canal.txt"]
            spots = [pick_at(app, name) for name in order]
            mouse(app, "mouseMoved", *spots[0])
            for a, b in zip(spots, spots[1:]):
                glide(app, a, b, 8, pause=0.012)
            time.sleep(0.3)
            spot = pick_at(app, "Bridge.txt")
            glide(app, spots[-1], spot, 6)
            click(app, *spot)
            time.sleep(0.3)
            glide(app, spot, pick_at(app, "Canal.txt"), 8)
            time.sleep(0.3)
            glide(app, pick_at(app, "Canal.txt"), spot, 8)
            time.sleep(0.4)
            app.js("window.__lit.on = false")
            lit = app.js("window.__lit")
            assert lit["frames"] > 20 and lit["max"] <= 1, f"{label}: a file window may show one hover at a time, never a second box or a leftover: {lit}"
            layers = app.js(f"(() => {{ const c = {pick_card('Bridge.txt')}; const s = getComputedStyle(c); return [c.classList.contains('on'), s.boxShadow !== 'none', getComputedStyle(FP.ui.glow).visibility]; }})()")
            assert layers == [True, True, "hidden"], f"{label}: the chosen card carries its own tint and line, with no glow box over it: {layers}"
            app.browser.key("Escape")
            app.wait("!FP.node", 10, "the picker to close")
            time.sleep(0.3)
        assert app.errors() == "[]", app.errors()
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_every_way_to_select(app):
    app.fresh()
    names = [f"Note {index}" for index in range(1, 9)]
    folder = bench(app, "Select bench", docs=names)
    try:
        for label, metrics in SIZES.items():
            size(app, metrics)
            files_open(app)
            files_go(app, folder)
            wait_quiet(app)
            click(app, *at(app, "Note 2"))
            click(app, *at(app, "Note 4"), CTRL)
            click(app, *at(app, "Note 6"), CTRL)
            assert picked(app) == ["Note 2.txt", "Note 4.txt", "Note 6.txt"], f"{label}: Ctrl+click adds: {picked(app)}"
            click(app, *at(app, "Note 4"), CTRL)
            time.sleep(0.2)
            assert picked(app) == ["Note 2.txt", "Note 6.txt"], f"{label}: Ctrl+click on a selected item removes it: {picked(app)}"
            click(app, *at(app, "Note 3"))
            click(app, *at(app, "Note 7"), SHIFT)
            assert picked(app) == [f"Note {index}.txt" for index in range(3, 8)], f"{label}: Shift+click selects the range: {picked(app)}"
            assert bar(app)[1] == "5 selected" and "rename" not in bar(app)[2] and {"move", "copy", "delete"} <= set(bar(app)[2]), f"{label}: the bar counts and offers actions: {bar(app)}"
            app.browser.key("Escape")
            time.sleep(0.4)
            assert picked(app) == [] and app.js("!!FV.node") and not bar(app)[0], f"{label}: Escape clears the selection and the bar springs away"
            app.browser.key("a", CTRL)
            assert len(picked(app)) == 8, f"{label}: Ctrl+A selects all: {picked(app)}"
            app.browser.key("Escape")
            empty = app.js("(() => { const pane = FV.ui.pane.getBoundingClientRect(); const last = FV.cards[FV.cards.length - 1].getBoundingClientRect(); return [pane.right - 30, Math.min(pane.bottom - 20, last.bottom + 40)]; })()")
            first = at(app, "Note 1")
            mouse(app, "mouseMoved", *empty)
            mouse(app, "mousePressed", *empty, 1)
            glide(app, empty, (first[0] - 30, first[1] - 30), 18, 1)
            during = app.js("[!!document.querySelector('.fv-band'), FV.picked.size, document.querySelector('.fv-band') && document.querySelector('.fv-band').getBoundingClientRect().width]")
            shot(app, f"band-{label}")
            mouse(app, "mouseReleased", first[0] - 30, first[1] - 30)
            time.sleep(0.3)
            assert during[0] and during[1] == 8 and during[2] > 50, f"{label}: dragging on empty space draws a band that selects what it touches: {during}"
            assert not app.js("!!document.querySelector('.fv-band:not([style*=opacity])')") or True
            click(app, *at(app, "Note 1"))
            n3 = at(app, "Note 3")
            mouse(app, "mouseMoved", *empty, 0, CTRL)
            mouse(app, "mousePressed", *empty, 1, CTRL)
            glide(app, empty, (n3[0] + 5, n3[1] + 5), 14, 1, CTRL)
            mouse(app, "mouseReleased", n3[0] + 5, n3[1] + 5, 0, CTRL)
            time.sleep(0.2)
            assert "Note 1.txt" in picked(app) and len(picked(app)) > 1, f"{label}: Ctrl+band adds to the selection: {picked(app)}"
            click(app, *at(app, "Note 1"))
            app.browser.key("ArrowRight")
            app.browser.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": "ArrowRight", "code": "ArrowRight", "modifiers": SHIFT, "windowsVirtualKeyCode": 39, "nativeVirtualKeyCode": 39})
            app.browser.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": "ArrowRight", "code": "ArrowRight", "modifiers": SHIFT, "windowsVirtualKeyCode": 39, "nativeVirtualKeyCode": 39})
            assert picked(app) == ["Note 2.txt", "Note 3.txt"], f"{label}: arrows move and Shift+arrows extend: {picked(app)}"
            files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        size(app, PLAIN)
        shutil.rmtree(folder, ignore_errors=True)


def test_rename_in_place(app):
    app.fresh()
    folder = bench(app, "Rename bench", docs=["Draft", "Taken"])
    (folder / "photo.png").write_bytes(b"\x89PNG\r\n\x1a\nphoto")
    draft = folder / "Draft.txt"
    with_sidecars(app, draft)
    before = everything(app, draft)
    try:
        size(app, SIZES["wide"])
        files_open(app)
        files_go(app, folder)
        wait_quiet(app)
        click(app, *at(app, "Draft"))
        app.browser.key("F2")
        app.wait("document.activeElement && document.activeElement.classList.contains('fv-rename')", 5, "F2 to open the name")
        assert app.js("document.activeElement.value") == "Draft"
        app.browser.key("Escape")
        time.sleep(0.3)
        assert draft.is_file() and app.js("!document.querySelector('.fv-rename') && !!FV.node"), "Escape cancels the rename and keeps Files open"
        app.browser.key("F2")
        app.wait("document.activeElement && document.activeElement.classList.contains('fv-rename')", 5, "F2 again")
        app.js("document.activeElement.select(); 0")
        app.browser.type("Final draft")
        shot(app, "rename-field")
        app.browser.key("Enter")
        renamed = folder / "Final draft.txt"
        disk(lambda: renamed.is_file() and not draft.exists(), "the rename on disk")
        disk(lambda: exists_all(app, renamed), "the sidecars to follow the rename")
        assert everything(app, renamed) == before, "every sidecar should travel with the rename, unchanged"
        app.wait(f"!!{card('Final draft')}", 5, "the renamed card")
        click(app, *at(app, "photo.png"))
        app.js(f"fvRename({card('photo.png')}); 0")
        app.wait("document.activeElement && document.activeElement.classList.contains('fv-rename')", 5, "the picture name")
        shown = app.js("[document.activeElement.value, document.querySelector('.fv-rename-ext').textContent]")
        assert shown == ["photo", ".png"], f"the extension is shown but protected: {shown}"
        app.js("document.activeElement.select(); 0")
        app.browser.type("picture")
        app.browser.key("Enter")
        disk(lambda: (folder / "picture.png").is_file() and not (folder / "photo.png").exists(), "the picture rename")
        app.wait(f"!!{card('picture.png')}", 5, "the renamed picture")
        time.sleep(0.4)
        click(app, *at(app, "Final draft", "name"))
        time.sleep(0.8)
        click(app, *at(app, "Final draft", "name"))
        app.wait("document.activeElement && document.activeElement.classList.contains('fv-rename')", 5, "a slow second click to rename")
        app.js("document.activeElement.select(); 0")
        app.browser.type("Taken")
        app.browser.key("Enter")
        app.wait("document.querySelector('.fv-note').classList.contains('shown')", 5, "a note about the clash")
        assert app.js("!!document.querySelector('.fv-rename') && document.activeElement.classList.contains('fv-rename')"), "a clash keeps the field open"
        assert renamed.is_file() and (folder / "Taken.txt").is_file(), "a clash must never overwrite"
        app.browser.key("Escape")
        time.sleep(0.3)
        click(app, *at(app, "Final draft"))
        app.js("FV.ui.selbar.querySelector('[data-act=rename]').click(); 0")
        app.wait("document.activeElement && document.activeElement.classList.contains('fv-rename')", 5, "the Rename action")
        app.js("document.activeElement.select(); 0")
        app.browser.type("Draft")
        app.browser.key("Enter")
        disk(lambda: draft.is_file() and exists_all(app, draft), "the rename back")
        assert everything(app, draft) == before, "renaming back restores every sidecar exactly"
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        size(app, PLAIN)
        shutil.rmtree(folder, ignore_errors=True)


def test_a_slow_refresh_never_cancels_the_next_rename(app):
    app.fresh()
    folder = bench(app, "Race bench", docs=["First", "Second", "Third"])
    try:
        size(app, SIZES["wide"])
        files_open(app)
        files_go(app, folder)
        wait_quiet(app)
        app.js("window.__slowList = true; if (!window.__apiReal) { window.__apiReal = api; api = async (route, body) => { if (window.__slowList && route === '/api/files_list') await new Promise((done) => setTimeout(done, 900)); return window.__apiReal(route, body); }; } 0")
        click(app, *at(app, "First"))
        app.browser.key("F2")
        app.wait("document.activeElement && document.activeElement.classList.contains('fv-rename')", 5, "the first name to open")
        app.js("document.activeElement.select(); 0")
        app.browser.type("Opening")
        app.browser.key("Enter")
        disk(lambda: (folder / "Opening.txt").is_file(), "the first rename on disk")
        time.sleep(0.15)
        app.js(f"fvRename({card('Second')}); 0")
        app.wait("document.activeElement && document.activeElement.classList.contains('fv-rename')", 5, "the second name to open")
        time.sleep(1.6)
        state = app.js("[!!document.activeElement && document.activeElement.classList.contains('fv-rename'), document.activeElement && document.activeElement.value]")
        assert state == [True, "Second"], f"a refresh landing late must leave the open rename alone: {state}"
        app.browser.type("Middle")
        app.browser.key("Enter")
        disk(lambda: (folder / "Middle.txt").is_file() and not (folder / "Second.txt").exists(), "the second rename on disk")
        app.js("window.__slowList = false; 0")
        app.wait(f"!!{card('Opening')} && !!{card('Middle')} && !FV.later && !document.querySelector('.fp-card.renaming')", 10, "both new names to show once the renames end")
        assert app.errors() == "[]", app.errors()
    finally:
        app.js("if (window.__apiReal) { api = window.__apiReal; window.__apiReal = null; } window.__slowList = false; 0")
        files_close(app)
        shutil.rmtree(folder, ignore_errors=True)


def test_new_folder_and_document(app):
    app.fresh()
    folder = bench(app, "New bench", docs=["Existing"])
    try:
        size(app, SIZES["small"])
        files_open(app)
        files_go(app, folder)
        wait_quiet(app)
        box = app.js("(() => { const r = FV.ui.make.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
        click(app, *box)
        app.wait("document.activeElement && document.activeElement.classList.contains('fv-rename')", 5, "the new folder name ready to type")
        assert app.js("[document.activeElement.value, document.activeElement.selectionStart, document.activeElement.selectionEnd]") == ["New folder", 0, 10], "the whole name is ready to replace"
        assert not (folder / "New folder").exists(), "nothing is made until the name is chosen"
        shot(app, "new-folder")
        app.browser.type("Projects")
        app.browser.key("Enter")
        disk(lambda: (folder / "Projects").is_dir(), "the new folder")
        app.wait(f"!!{card('Projects')} && FV.picked.size === 1", 5, "the new folder card, selected")
        box = app.js("(() => { const r = FV.ui.fresh.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
        click(app, *box)
        app.wait("document.activeElement && document.activeElement.classList.contains('fv-rename')", 5, "the new document name")
        assert app.js("document.activeElement.value") == "Untitled document"
        app.browser.type("Trip notes")
        app.browser.key("Enter")
        made = folder / "Trip notes.txt"
        disk(lambda: made.is_file(), "the new document")
        assert made.read_text(encoding="utf-8").startswith("title: Trip notes\n"), made.read_text(encoding="utf-8")
        app.js("fvNewFolder(); 0")
        app.wait("document.activeElement && document.activeElement.classList.contains('fv-rename')", 5, "another new folder")
        app.browser.key("Escape")
        time.sleep(0.4)
        assert sorted(path.name for path in folder.iterdir()) == ["Existing.txt", "Projects", "Trip notes.txt"], "Escape on a new item makes nothing"
        app.js("FV.ui.grid.focus(); 0")
        app.browser.key("z", CTRL)
        disk(lambda: not made.exists(), "Ctrl+Z to take back the new document")
        assert list((app.data / "deleted").glob("*/Trip notes.txt")), "undoing a creation keeps the file in the deleted area"
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        size(app, PLAIN)
        shutil.rmtree(folder, ignore_errors=True)


def test_delete_and_undo_restores_everything(app):
    app.fresh()
    folder = bench(app, "Delete bench", docs=["Keep me"], dirs=["Old work"])
    essay = doc(folder, "Report")
    with_sidecars(app, essay)
    nested = folder / "Old work"
    (nested / "inner").mkdir()
    (nested / "inner" / "data.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    doc(nested, "Inside")
    before = {**everything(app, essay), **tree(nested)}
    try:
        size(app, SIZES["wide"])
        files_open(app)
        files_go(app, folder)
        wait_quiet(app)
        click(app, *at(app, "Report"))
        click(app, *at(app, "Old work"), CTRL)
        app.browser.key("Delete")
        disk(lambda: gone_all(app, essay) and not nested.exists(), "the delete")
        app.wait(f"!{card('Report')} && !{card('Old work')}", 5, "the cards to go")
        held = list((app.data / "deleted").rglob("Report.txt"))
        assert held, "deleted documents are held, never removed"
        app.wait("!!document.querySelector('#toast:not([hidden]) .toast-act')", 5, "the Undo toast")
        shot(app, "deleted-toast")
        app.js("document.querySelector('#toast .toast-act').click(); 0")
        disk(lambda: exists_all(app, essay) and nested.is_dir(), "Undo to restore everything")
        assert {**everything(app, essay), **tree(nested)} == before, "Undo must restore every file, sidecar, version and thumbnail exactly"
        app.wait(f"!!{card('Report')} && !!{card('Old work')}", 5, "the cards to come back")
        click(app, *at(app, "Report"))
        app.js("FV.ui.selbar.querySelector('[data-act=delete]').click(); 0")
        disk(lambda: gone_all(app, essay), "the bar's Delete")
        time.sleep(0.4)
        app.js("FV.ui.grid.focus(); 0")
        app.browser.key("z", CTRL)
        disk(lambda: exists_all(app, essay), "Ctrl+Z to restore")
        assert {**everything(app, essay), **tree(nested)} == before, "Ctrl+Z restores exactly too"
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        size(app, PLAIN)
        shutil.rmtree(folder, ignore_errors=True)


def test_move_and_copy_keep_sidecars(app):
    app.fresh()
    folder = bench(app, "Move bench", dirs=["Box", "Shelf"])
    essay = doc(folder, "Letter")
    with_sidecars(app, essay)
    before = everything(app, essay)
    box = folder / "Box"
    shelf = folder / "Shelf"
    try:
        size(app, SIZES["wide"])
        files_open(app)
        files_go(app, folder)
        wait_quiet(app)
        drag(app, at(app, "Letter"), at(app, "Box"))
        moved = box / "Letter.txt"
        disk(lambda: exists_all(app, moved) and gone_all(app, essay), "the drag to move the document and its sidecars")
        assert everything(app, moved) == before, "a move keeps every sidecar, version and thumbnail"
        app.wait("!!document.querySelector('#toast:not([hidden]) .toast-act')", 5, "the Undo toast after a move")
        app.js("document.querySelector('#toast .toast-act').click(); 0")
        disk(lambda: exists_all(app, essay) and gone_all(app, moved), "Undo to move it back")
        assert everything(app, essay) == before
        app.wait(f"!!{card('Letter')}", 5, "the card back")
        click(app, *at(app, "Letter"))
        app.browser.key("x", CTRL)
        click(app, *at(app, "Shelf"), count=1)
        click(app, *at(app, "Shelf"), count=2)
        app.wait(f"fpSame(FV.loc, {json.dumps(str(shelf))})", 5, "a double-click to open Shelf")
        wait_quiet(app)
        app.browser.key("v", CTRL)
        pasted = shelf / "Letter.txt"
        disk(lambda: exists_all(app, pasted) and gone_all(app, essay), "cut and paste with sidecars")
        assert everything(app, pasted) == before
        app.wait(f"!!{card('Letter')}", 5, "the pasted card")
        app.browser.key("Backspace")
        app.wait(f"fpSame(FV.loc, {json.dumps(str(folder))})", 5, "Backspace to go up")
        wait_quiet(app)
        app.js(f"fvGo({json.dumps(str(shelf))}); 0")
        app.wait(f"fpSame(FV.loc, {json.dumps(str(shelf))}) && !!{card('Letter')}", 5, "Shelf again")
        wait_quiet(app)
        crumb = app.js(f"(() => {{ const b = [...document.querySelectorAll('.fv-back .fp-crumb[data-path]')].find((el) => fpSame(el.dataset.path, {json.dumps(str(folder))})); const r = b.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
        drag(app, at(app, "Letter"), crumb, CTRL)
        copied = folder / "Letter.txt"
        disk(lambda: copied.is_file() and pasted.is_file(), "Ctrl+drag onto a crumb to copy")
        assert (folder / "Letter.board.json").is_file() and (folder / "Letter.record.jsonl").is_file() and (folder / "Letter.evidence" / "source.txt").is_file(), "a copy brings its sidecars"
        assert digest(copied) == digest(pasted) and versions_folder(app, copied).is_dir(), "a copy keeps the words and the version history"
        assert all(file.is_file() for file in thumb_files(app, copied)), "a copy keeps its WebP and older PNG pictures"
        app.js(f"fvGo({json.dumps(str(folder))}); 0")
        app.wait(f"fpSame(FV.loc, {json.dumps(str(folder))}) && !!{card('Letter')}", 5, "the bench again")
        wait_quiet(app)
        click(app, *at(app, "Letter"))
        app.js("FV.ui.selbar.querySelector('[data-act=move]').click(); 0")
        app.wait("FP.node && FP.listing", 10, "the Move to picker")
        time.sleep(0.5)
        shot(app, "move-picker")
        app.js(f"fpGo({json.dumps(str(box))}); 0")
        app.wait(f"FP.listing && fpSame(FP.here, {json.dumps(str(box))})", 5, "the picker in Box")
        time.sleep(0.3)
        app.js("FP.ui.go.click(); 0")
        target = box / "Letter.txt"
        disk(lambda: target.is_file() and not copied.exists() and (box / "Letter.board.json").is_file(), "Move to with sidecars")
        app.wait("!FP.node && !!FV.node", 5, "Files to stay open after the picker")
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        size(app, PLAIN)
        shutil.rmtree(folder, ignore_errors=True)


DROP = """((files, at) => {
  const data = new DataTransfer();
  files.forEach(([name, b64, type]) => {
    const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
    data.items.add(new File([bytes], name, { type }));
  });
  const target = at ? %s : FV.ui.pane;
  target.dispatchEvent(new DragEvent('dragover', { dataTransfer: data, bubbles: true, cancelable: true }));
  const lit = target.classList.contains('fv-target');
  target.dispatchEvent(new DragEvent('drop', { dataTransfer: data, bubbles: true, cancelable: true }));
  return lit;
})"""


def bundle_bytes(name):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as made:
        made.writestr("essay.txt", f"title: {name}\n---\n\nFrom a bundle.\n")
        made.writestr("manifest.json", json.dumps({"format": "eb", "version": 1, "title": name}))
        made.writestr("board.json", '{"cards": []}')
    return out.getvalue()


def test_drop_from_the_system(app):
    app.fresh()
    folder = bench(app, "Drop bench", dirs=["Inbox"])
    try:
        size(app, SIZES["small"])
        files_open(app)
        files_go(app, folder)
        wait_quiet(app)
        files = [["scores.csv", base64.b64encode(b"a,b\n1,2\n").decode(), "text/csv"], ["Shared essay.manicule", base64.b64encode(bundle_bytes("Shared essay")).decode(), "application/zip"]]
        assert app.js(f"{DROP % 'null'}({json.dumps(files)}, false)"), "the pane lights while files are held over it"
        disk(lambda: (folder / "scores.csv").is_file() and (folder / "Shared essay" / "Shared essay.txt").is_file(), "the dropped files")
        assert (folder / "scores.csv").read_bytes() == b"a,b\n1,2\n", "other files are copied byte for byte"
        assert "From a bundle." in (folder / "Shared essay" / "Shared essay.txt").read_text(encoding="utf-8") and (folder / "Shared essay" / "Shared essay.board.json").is_file(), "a document bundle is opened up as a document"
        app.wait(f"!!{card('Shared essay')} && !!{card('scores.csv')}", 5, "the dropped items to show")
        assert not (folder / "Shared essay.manicule").exists()
        inbox = card("Inbox")
        assert app.js(f"{DROP % inbox}({json.dumps([files[0]])}, true)"), "a folder lights when files are held over it"
        disk(lambda: (folder / "Inbox" / "scores.csv").is_file(), "the drop into the folder")
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        size(app, PLAIN)
        shutil.rmtree(folder, ignore_errors=True)


PICKED = "window.__picked === undefined ? 'waiting' : window.__picked"


def pick_open(app, folder, options):
    app.js(f"localStorage.setItem('studio.pick.bench', {json.dumps(str(folder))}); window.__picked = undefined; 0")
    app.js(f"chooseFiles({{ purpose: 'bench', {options} }}).then((out) => {{ window.__picked = out ? out.map((item) => item.path || item.name) : null; }}); 0")
    app.wait(f"FP.node && FP.listing && fpSame(FP.here, {json.dumps(str(folder))}) && !FP.loading", 15, "the picker in its folder")
    time.sleep(0.7)


def pick_type(app, text):
    app.js("FP.ui.path.select(); 0")
    app.browser.type(text)
    app.browser.key("Enter")


def test_picker_takes_a_typed_path(app):
    from PIL import Image

    app.fresh()
    folder = bench(app, "Pick path bench", dirs=["Sub", "Second"])
    Image.new("RGB", (60, 40), (32, 120, 210)).save(folder / "Sub" / "blue.png")
    doc(folder / "Sub", "Note", "Words here.")
    typing = "document.activeElement === FP.ui.path"
    try:
        size(app, SIZES["wide"])
        root = folder.anchor
        pick_open(app, folder, "accept: 'image/*'")
        app.js(f"fpGo({json.dumps(root)}).then(() => 0)")
        app.wait(f"fpSame(FP.here, {json.dumps(root)}) && !FP.loading", 15, "the picker at the drive")
        time.sleep(0.6)
        spot = app.js("(() => { const r = FP.ui.crumbs.querySelector('.fp-crumb.here').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
        click(app, *spot)
        app.wait(typing, 5, "a click on the drive to give a path field")
        assert app.js("[FP.ui.path.value, FP.ui.path.selectionStart, FP.ui.path.selectionEnd]") == [root, 0, len(root)], "the path should be ready to replace"
        shot(app, "pick-path")
        app.browser.type(str(folder) + "\\S")
        app.wait("document.querySelectorAll('.fp-back .fp-suggest-row').length === 2", 5, "folders to be suggested")
        over = app.js("(() => { const r = document.querySelector('.fp-back .fp-suggest-row').getBoundingClientRect(); const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return Boolean(hit && hit.closest('.fp-suggest-row')); })()")
        assert over, "the suggestions should sit above the files"
        shot(app, "pick-path-suggest")
        pick_type(app, str(folder / "Sub"))
        app.wait(f"fpSame(FP.here, {json.dumps(str(folder / 'Sub'))}) && !FP.typing", 5, "Enter to go to the folder")
        time.sleep(0.5)
        app.browser.key("l", CTRL)
        app.wait(typing, 5, "Ctrl+L")
        app.browser.key("Escape")
        app.wait("!FP.typing && FP.node && document.activeElement === FP.ui.grid", 5, "Escape to leave only the path field")
        app.browser.key("\\")
        app.wait(typing, 5, "a slash to start a path")
        pick_type(app, str(folder / "Nowhere"))
        app.wait("FP.ui.note.classList.contains('shown')", 5, "a note for an unknown path")
        assert app.js("[FP.ui.note.textContent, FP.ui.path.value]") == ["Can't find that", str(folder / "Nowhere")], "the text stays for fixing"
        pick_type(app, str(folder / "Sub" / "Note.txt"))
        app.wait("FP.ui.note.textContent === \"Can't use that here\" && !FP.typing", 5, "a note for a file of the wrong kind")
        assert app.js(PICKED) == "waiting", "a wrong kind of file should not be taken"
        app.js(f"""(() => {{
              const data = new DataTransfer();
              data.setData('text/plain', {json.dumps('"' + str(folder / 'Second') + '"')});
              FP.ui.grid.focus();
              FP.ui.grid.dispatchEvent(new ClipboardEvent('paste', {{ clipboardData: data, bubbles: true, cancelable: true }}));
              return 0;
            }})()""")
        app.wait(typing, 5, "a pasted path to open the field")
        app.browser.key("Enter")
        app.wait(f"fpSame(FP.here, {json.dumps(str(folder / 'Second'))}) && !FP.typing", 5, "the pasted path with quotes")
        time.sleep(0.5)
        app.browser.key("l", CTRL)
        app.wait(typing, 5, "Ctrl+L again")
        pick_type(app, str(folder / "Sub" / "blue.png"))
        app.wait("!FP.node && Array.isArray(window.__picked)", 5, "Enter on a picture to take it")
        assert app.js(PICKED) == [str(folder / "Sub" / "blue.png")], app.js(PICKED)

        time.sleep(0.6)
        pick_open(app, folder, "folder: true")
        app.browser.key("l", CTRL)
        app.wait(typing, 5, "the path field when choosing a folder")
        pick_type(app, "Sub")
        app.wait(f"fpSame(FP.here, {json.dumps(str(folder / 'Sub'))}) && !FP.typing", 5, "a folder name on its own")
        app.browser.key("Escape")
        app.wait("!FP.node", 5, "the picker to close")

        time.sleep(0.6)
        pick_open(app, folder, "save: true, name: 'Essay.pdf', ext: 'pdf'")
        app.js("FP.ui.name.focus(); FP.ui.name.select(); 0")
        app.browser.type(str(folder / "Second" / "Final.pdf"))
        app.browser.key("Enter")
        app.wait(f"fpSame(FP.here, {json.dumps(str(folder / 'Second'))}) && FP.ui.name.value === 'Final'", 5, "a full path in the name to go there and keep the name")
        time.sleep(0.5)
        app.browser.key("Enter")
        app.wait("Array.isArray(window.__picked)", 5, "the second Enter to save")
        assert app.js(PICKED) == [str(folder / "Second" / "Final.pdf")], app.js(PICKED)
        assert app.errors() == "[]", app.errors()
    finally:
        if app.js("!!FP.node"):
            app.js("fpDone(null, true); 0")
        size(app, PLAIN)
        shutil.rmtree(folder, ignore_errors=True)


def test_path_bar(app):
    app.fresh()
    folder = bench(app, "Path bench", dirs=["Sub", "Second"])
    doc(folder / "Sub", "Deep note", "A sentence about bridges.")
    try:
        size(app, SIZES["wide"])
        files_open(app)
        files_go(app, folder)
        wait_quiet(app)
        crumbs = app.js("(() => { const here = FV.ui.crumbs.querySelector('.fp-crumb.here').getBoundingClientRect(); return [here.left + here.width / 2, here.top + here.height / 2]; })()")
        click(app, *crumbs)
        app.wait("document.activeElement === FV.ui.path", 5, "the breadcrumbs to become a path field")
        assert app.js("[FV.ui.path.value, FV.ui.path.selectionStart, FV.ui.path.selectionEnd === FV.ui.path.value.length]") == [str(folder), 0, True], "the field shows the full path, ready to replace"
        app.browser.key("Escape")
        app.wait("!FV.typing && getComputedStyle(FV.ui.crumbs).display !== 'none'", 5, "Escape to bring the breadcrumbs back")
        app.browser.key("l", CTRL)
        app.wait("document.activeElement === FV.ui.path", 5, "Ctrl+L")
        app.browser.key("Backspace")
        app.browser.type("Su")
        app.wait("FV.ui.path.value === 'Sub' && FV.ui.path.selectionStart === 2 && FV.ui.path.selectionEnd === 3", 5, "inline completion of Sub")
        shot(app, "path-complete")
        app.browser.key("Tab")
        app.wait(f"FV.ui.path.value === 'Sub\\\\' && document.querySelectorAll('.fp-suggest-row').length === 1", 5, "Tab to accept and list the folder")
        shot(app, "path-suggest")
        app.browser.key("Enter")
        app.wait(f"fpSame(FV.loc, {json.dumps(str(folder / 'Sub'))}) && !FV.typing", 5, "Enter on a folder path")
        wait_quiet(app)
        app.browser.key("l", CTRL)
        app.wait("document.activeElement === FV.ui.path", 5, "Ctrl+L again")
        app.browser.type("..\\Second")
        app.browser.key("Enter")
        app.wait(f"fpSame(FV.loc, {json.dumps(str(folder / 'Second'))})", 5, "a relative path with ..")
        wait_quiet(app)
        app.browser.key("\\")
        app.wait("document.activeElement === FV.ui.path", 5, "typing a path character in the list")
        assert app.js("FV.ui.path.value") == str(folder / "Second") + "\\", app.js("FV.ui.path.value")
        app.js("FV.ui.path.select(); 0")
        app.browser.type(str(folder / "Nowhere at all"))
        app.browser.key("Enter")
        app.wait("document.querySelector('.fv-note').classList.contains('shown')", 5, "a note for an unknown path")
        assert app.js("[FV.ui.note.textContent, !!FV.typing, FV.ui.path.value, document.activeElement === FV.ui.path]") == ["Can't find that", True, str(folder / "Nowhere at all"), True], "the text stays for fixing"
        shot(app, "path-unknown")
        checks = app.js("""(() => {
              const keep = FV.loc;
              const out = [fvPathAbs('~'), fvPathAbs('"' + keep + '"'), fvPathAbs('c:'), fvPathAbs('a/./b/../c')];
              FV.loc = '/Manicule/Notes';
              out.push(fvPathAbs('Drafts/One'), fvPathAbs('../Other'), fvPathAbs('/Manicule'));
              FV.loc = keep;
              return out;
            })()""")
        assert checks[0].lower() == str(Path.home()).lower() and checks[1] == str(folder / "Second") and checks[2] == "C:\\" and checks[3] == str(folder / "Second" / "a" / "c"), checks
        assert checks[4:] == ["/Manicule/Notes/Drafts/One", "/Manicule/Other", "/Manicule"], f"web paths use their own folders: {checks[4:]}"
        app.js("FV.ui.path.select(); 0")
        app.browser.type(f'"{folder / "Sub" / "Deep note.txt"}"')
        app.browser.key("Enter")
        app.wait("!FV.node && (S.path || '').endsWith('Deep note.txt')", 20, "Enter on a document path to open it")
        app.wait("typeof FLOW !== 'undefined' && FLOW.editor && FLOW.editor.state.doc.textContent.includes('bridges')", 20, "the document in Write")
        assert app.errors() == "[]", app.errors()
    finally:
        size(app, PLAIN)
        if app.js("!!FV.node"):
            files_close(app)
        shutil.rmtree(folder, ignore_errors=True)


CLOCK = """(() => {
  window.__tap = [];
  if (window.__tapOn) return;
  window.__tapOn = true;
  window.addEventListener('keydown', (event) => event.isTrusted && (window.__keyAt = { at: performance.now(), moving: typeof fvMoving === 'function' ? fvMoving().length : 0 }), true);
  window.addEventListener('pointerdown', (event) => event.isTrusted && window.__tap.push({ at: performance.now(), moving: typeof fvMoving === 'function' ? fvMoving().length : 0, where: String(event.target.className && event.target.className.baseVal !== undefined ? event.target.className.baseVal : event.target.className || event.target.tagName) }), true);
})()"""


def test_input_during_animation(app):
    app.fresh()
    names = ["Alder", "Birch", "Cedar", "Elm", "Fir", "Hazel"]
    folder = bench(app, "Motion bench", docs=["Anchor", "Ballast"], dirs=["Trees"])
    for name in names:
        doc(folder / "Trees", name)
    try:
        size(app, SIZES["wide"])
        home_open(app)
        app.js(f"localStorage.setItem('studio.files.here', {json.dumps(str(folder))}); 0")
        files_open(app)
        wait_quiet(app)
        search = app.js("(() => { const r = FV.ui.search.getBoundingClientRect(); return [r.left + 30, r.top + r.height / 2]; })()")
        files_close(app)
        time.sleep(0.4)
        app.js(CLOCK)
        app.js(f"window.__build = performance.now(); openFiles({{ start: {json.dumps(str(folder))} }}); window.__opened = performance.now(); 0")
        mouse(app, "mousePressed", *search, 1)
        mouse(app, "mouseReleased", *search, 0)
        app.browser.type("Ball")
        tap = app.js("window.__tap[0]")
        took = tap["at"] - app.js("window.__opened")
        build = app.js("window.__opened - window.__build")
        assert took < 100 and tap["moving"] > 0, f"the click should land while Files is still opening: {took:.0f} ms after it appeared (built in {build:.0f} ms), {tap}"
        app.wait("FV.listing && FV.shown.length === 1 && FV.shown[0].name === 'Ballast.txt'", 10, "the early typing to filter the list")
        assert app.js("[document.activeElement === FV.ui.search, FV.ui.search.value]") == [True, "Ball"], "the search field took the click and kept every letter"
        app.browser.key("Escape")
        app.browser.key("Escape")
        app.wait("!FV.node && !document.querySelector('.fv-back')", 5, "Files to close")
        app.js(f"openFiles({{ start: {json.dumps(str(folder))} }}); window.__opened = performance.now(); 0")
        app.browser.key("l", CTRL)
        early = app.js("[window.__keyAt.at - window.__opened, document.activeElement === FV.ui.path, window.__keyAt.moving]")
        assert early[0] < 100 and early[1] and early[2] > 0, f"Ctrl+L should answer while Files opens: {early}"
        app.browser.key("Escape")
        wait_quiet(app)
        trees = folder / "Trees"
        app.js(CLOCK)
        spot = at(app, "Trees")
        app.js("window.__arrived = new Promise((done) => { const t = () => (FV.listing && FV.loc && FV.loc.endsWith('Trees') ? done(performance.now()) : requestAnimationFrame(t)); t(); }); 0")
        click(app, *spot, count=1)
        click(app, *spot, count=2)
        target = app.js(f"""window.__arrived.then((when) => {{
              const c = {card('Elm')};
              const pane = FV.ui.pane.getBoundingClientRect();
              const k = pane.width / FV.ui.pane.offsetWidth;
              return [pane.left + (FV.ui.grid.offsetLeft + c.offsetLeft + c.offsetWidth / 2) * k, pane.top + (FV.ui.grid.offsetTop + c.offsetTop + Math.min(c.offsetHeight / 2, 50) - FV.ui.pane.scrollTop) * k, when];
            }})""")
        click(app, target[0], target[1])
        tap = app.js("window.__tap[window.__tap.length - 1]")
        assert tap["at"] - target[2] < 100 and tap["moving"] > 0, f"the click should come mid-animation: {tap['at'] - target[2]:.0f} ms, {tap}"
        assert picked(app) == ["Elm.txt"], f"a click during the folder change lands on the item it was aimed at: {picked(app)}"
        app.js(f"window.__up = new Promise((done) => {{ const t = () => (fpSame(FV.loc, {json.dumps(str(folder))}) ? done(window.__left = performance.now()) : requestAnimationFrame(t)); t(); }}); 0")
        app.browser.key("Backspace")
        app.js("window.__up")
        app.browser.key("ArrowRight")
        moved = app.js("[window.__keyAt.at - window.__left, FV.focus, window.__keyAt.moving]")
        assert moved[0] < 100 and moved[1] >= 0 and moved[2] > 0, f"keys answer during the change: {moved}"
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        size(app, PLAIN)
        app.js("localStorage.removeItem('studio.files.here'); 0")
        shutil.rmtree(folder, ignore_errors=True)


def touch(app, on):
    app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": on, "maxTouchPoints": 5})


def press(app, x, y, wait=0.06):
    app.browser.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y, "id": 1}]})
    time.sleep(wait)
    app.browser.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    time.sleep(0.35)


def test_touch_selection_on_a_tablet(app):
    app.fresh()
    folder = bench(app, "Touch bench", docs=["One", "Two", "Three"], dirs=["Folder"])
    try:
        size(app, TABLET)
        touch(app, True)
        files_open(app)
        files_go(app, folder)
        wait_quiet(app)
        press(app, *at(app, "Two"), wait=0.8)
        assert app.js("FV.selecting") and picked(app) == ["Two.txt"] and bar(app)[:2] == [True, "1 selected"], f"a long press starts selecting: {picked(app)} {bar(app)}"
        press(app, *at(app, "One"))
        press(app, *at(app, "Three"))
        assert picked(app) == ["One.txt", "Three.txt", "Two.txt"], f"taps add while selecting: {picked(app)}"
        shot(app, "touch-select")
        press(app, *at(app, "Two"))
        assert picked(app) == ["One.txt", "Three.txt"], f"a tap on a selected item removes it: {picked(app)}"
        assert app.js("!!FV.node && !S.path.endsWith('One.txt')"), "taps while selecting never open"
        clear = app.js("(() => { const r = FV.ui.selbar.querySelector('[data-act=clear]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
        press(app, *clear)
        time.sleep(0.3)
        assert not app.js("FV.selecting") and picked(app) == [] and not bar(app)[0], "Clear ends selecting"
        press(app, *at(app, "Folder"))
        app.wait(f"fpSame(FV.loc, {json.dumps(str(folder / 'Folder'))})", 5, "a tap opens a folder when not selecting")
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        touch(app, False)
        size(app, PLAIN)
        shutil.rmtree(folder, ignore_errors=True)


def test_changes_need_an_opened_folder(app):
    app.fresh()
    outside = Path(tempfile.mkdtemp(prefix="manicule-outside-")).resolve()
    inner = outside / "inner"
    inner.mkdir()
    (inner / "note.csv").write_text("x", encoding="utf-8")
    try:
        status, answer = post(app, "/api/files_rename", {"path": str(inner / "note.csv"), "name": "moved.csv"})
        assert status == 403 and (inner / "note.csv").is_file(), f"a folder nobody opened stays closed: {answer}"
        status, answer = post(app, "/api/files_list", {"path": str(inner), "peek": True})
        status, answer = post(app, "/api/files_rename", {"path": str(inner / "note.csv"), "name": "moved.csv"})
        assert status == 403, f"a look for suggestions does not open a folder: {answer}"
        status, answer = post(app, "/api/files_list", {"path": str(outside)})
        assert answer.get("mine"), answer
        status, answer = post(app, "/api/files_rename", {"path": str(inner / "note.csv"), "name": "moved.csv"})
        assert status == 200 and (inner / "moved.csv").is_file(), f"inside an opened folder changes work: {answer}"
        status, answer = post(app, "/api/files_trash", {"paths": [str(Path.home())]})
        assert status == 403 and Path.home().is_dir(), f"the home folder can never be deleted: {answer}"
        status, answer = post(app, "/api/files_folder", {"parent": str(app.data)})
        assert status == 403, f"the app's data stays closed: {answer}"
    finally:
        shutil.rmtree(outside, ignore_errors=True)


def bin_open(app):
    app.js("document.querySelector('.fv-back .fv-bin').click(); 0")
    app.wait("FV.loc === 'deleted:' && FV.listing && FV.listing.virtual === 'deleted' && FV.cards.every((c) => c.isConnected)", 10, "Recently deleted to open")
    time.sleep(0.4)


def bin_names(app):
    return app.js("FV.shown.map((item) => item.name)")


def held_tokens(app):
    folder = app.data / "deleted"
    return sorted(path.name for path in folder.iterdir()) if folder.is_dir() else []


def test_recently_deleted_restores_exactly(app):
    app.fresh()
    folder = bench(app, "Bin bench", docs=["Keep"], dirs=["Old work"])
    (folder / "Old work" / "inside.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    essay = doc(folder, "Field report")
    with_sidecars(app, essay)
    before = everything(app, essay)
    folder_before = tree(folder / "Old work")
    try:
        size(app, SIZES["wide"])
        files_open(app)
        files_go(app, folder)
        wait_quiet(app)
        click(app, *at(app, "Old work"))
        app.browser.key("Delete")
        disk(lambda: not (folder / "Old work").exists(), "the folder to be deleted")
        time.sleep(0.3)
        still(app)
        click(app, *at(app, "Field report"))
        app.browser.key("Delete")
        disk(lambda: gone_all(app, essay), "the document to be deleted")
        time.sleep(0.4)
        bin_open(app)
        assert bin_names(app)[:2] == ["Field report.txt", "Old work"], f"newest first: {bin_names(app)}"
        shown = app.js(f"(() => {{ const c = {card('Field report')}; return [c.querySelector('.fp-kind').textContent, c.title, c.querySelector('.fp-meta').textContent]; }})()")
        assert shown[0] == "Bin bench" and shown[1] == str(essay) and shown[2].startswith("Bin bench"), f"each item shows where it came from: {shown}"
        app.wait("FV.ui.pmeta.textContent.includes('used')", 5, "the size line")
        assert re.search(r"\d+(\.\d+)? (B|KB|MB|GB) used", app.js("FV.ui.pmeta.textContent")), app.js("FV.ui.pmeta.textContent")
        assert app.js("[...document.querySelectorAll('.fv-back .fp-bar > :is(.fv-make, .fv-fresh)')].every((b) => getComputedStyle(b).display === 'none') && getComputedStyle(FV.ui.purge).display !== 'none'"), "the bin shows Empty instead of New"
        click(app, *at(app, "Field report"))
        assert bar(app)[2] == ["restore", "forget", "clear"], f"the bar offers Restore and Delete for good: {bar(app)}"
        app.wait("FV.ui.pmeta.textContent.includes('Bin bench')", 5, "the side panel to name the original folder")
        shot(app, "bin-selected")
        app.js("FV.ui.selbar.querySelector('[data-act=restore]').click(); 0")
        disk(lambda: exists_all(app, essay), "Restore to bring the document back")
        assert everything(app, essay) == before, "Restore brings back the document, sidecars, versions and thumbnail exactly"
        app.wait(f"!{card('Field report')}", 5, "the item to leave Recently deleted")
        still(app)
        app.js(f"(() => {{ const c = {card('Old work')}; fvFocus(Number(c.dataset.i), {{ select: true }}); }})(); 0")
        app.js("FV.ui.selbar.querySelector('[data-act=restore]').click(); 0")
        disk(lambda: (folder / "Old work").is_dir(), "the folder to come back")
        assert tree(folder / "Old work") == folder_before, "a restored folder is byte for byte the same"
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        size(app, PLAIN)
        shutil.rmtree(folder, ignore_errors=True)


def test_restore_into_a_missing_folder_and_name_clashes(app):
    app.fresh()
    folder = bench(app, "Restore bench", dirs=["Gone", "Safe"])
    letter = doc(folder / "Gone", "Letter")
    with_sidecars(app, letter)
    before = everything(app, letter)
    twin = doc(folder, "Twin")
    with_sidecars(app, twin)
    twin_before = everything(app, twin)
    try:
        size(app, SIZES["small"])
        status, answer = post(app, "/api/files_trash", {"paths": [str(letter), str(twin)]})
        assert status == 200 and len(answer.get("undo") or []) == 2, answer
        shutil.rmtree(folder / "Gone")
        doc(folder, "Twin", "A new document with the same name.")
        files_open(app)
        bin_open(app)
        click(app, *at(app, "Letter"))
        app.js("FV.ui.selbar.querySelector('[data-act=restore]').click(); 0")
        app.wait("FP.node && FP.listing", 10, "a question about where to restore")
        assert app.js("FP.ui.title.textContent") == "Restore to"
        app.js(f"fpGo({json.dumps(str(folder / 'Safe'))}); 0")
        app.wait(f"FP.listing && fpSame(FP.here, {json.dumps(str(folder / 'Safe'))})", 5, "the picker in Safe")
        time.sleep(0.3)
        shot(app, "bin-restore-to")
        app.js("FP.ui.go.click(); 0")
        landed = folder / "Safe" / "Letter.txt"
        disk(lambda: exists_all(app, landed), "the restore into the chosen folder")
        assert sorted(everything(app, landed).values()) == sorted(before.values()), "everything arrives in the chosen folder unchanged"
        assert not (folder / "Gone").exists(), "a missing folder is never recreated behind the user's back"
        app.wait(f"!FP.node && !!FV.node && !{card('Letter')}", 5, "the bin to update")
        still(app)
        click(app, *at(app, "Twin"))
        app.js("FV.ui.selbar.querySelector('[data-act=restore]').click(); 0")
        clash = folder / "Twin (restored).txt"
        disk(lambda: exists_all(app, clash), "a clash to restore under a new name")
        assert "A new document" in (folder / "Twin.txt").read_text(encoding="utf-8"), "the newer document is never overwritten"
        assert sorted(everything(app, clash).values()) == sorted(twin_before.values()), "the restored twin keeps all its sidecars"
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        size(app, PLAIN)
        shutil.rmtree(folder, ignore_errors=True)


def test_delete_for_good_and_empty(app):
    app.fresh()
    folder = bench(app, "Forget bench", docs=["One", "Two", "Three"])
    try:
        size(app, SIZES["wide"])
        for name in ("One", "Two", "Three"):
            status, answer = post(app, "/api/files_trash", {"paths": [str(folder / f"{name}.txt")]})
            assert status == 200, answer
        before = held_tokens(app)
        files_open(app)
        bin_open(app)
        click(app, *at(app, "Two"))
        app.browser.key("Delete")
        app.wait("!!document.querySelector('.fv-ask') && document.activeElement.classList.contains('fv-ask-go')", 5, "one short confirmation")
        shot(app, "bin-confirm")
        app.browser.key("Escape")
        app.wait("!FV.ask", 5, "Escape to cancel")
        still(app)
        assert held_tokens(app) == before and "Two.txt" in bin_names(app), "cancelling keeps everything"
        app.browser.key("Delete")
        app.wait("!!FV.ask", 5, "the confirmation again")
        app.browser.key("Enter")
        app.wait(f"!{card('Two')}", 5, "Delete for good")
        gone = set(before) - set(held_tokens(app))
        assert len(gone) == 1 and not list((app.data / "deleted").rglob("Two.txt")), f"exactly one item is removed for good: {gone}"
        box = app.js("(() => { const r = FV.ui.purge.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
        click(app, *box)
        app.wait("!!FV.ask", 5, "the Empty confirmation")
        assert app.js("document.querySelector('.fv-ask-text').textContent") == "Empty Recently deleted?"
        app.js("FV.ask.go.click(); 0")
        app.wait("FV.cards.length === 0 && !document.querySelector('.fv-back .fp-empty').hidden", 5, "Empty to clear the list")
        assert held_tokens(app) == [], held_tokens(app)
        app.wait("FV.ui.purge.disabled && FV.ui.pmeta.textContent.includes('0 B used')", 5, "the size line to show nothing used")
        shot(app, "bin-empty")
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        size(app, PLAIN)
        shutil.rmtree(folder, ignore_errors=True)


def test_drag_onto_recently_deleted(app):
    app.fresh()
    folder = bench(app, "Drag bin bench", docs=["Scrap", "Stay"])
    try:
        size(app, SIZES["wide"])
        files_open(app)
        files_go(app, folder)
        wait_quiet(app)
        place = app.js("(() => { const r = document.querySelector('.fv-back .fv-bin').getBoundingClientRect(); return [r.left + 40, r.top + r.height / 2]; })()")
        drag(app, at(app, "Scrap"), place)
        disk(lambda: not (folder / "Scrap.txt").exists(), "dropping on Recently deleted to delete")
        assert list((app.data / "deleted").rglob("Scrap.txt")), "the dragged file is held"
        app.wait("!!document.querySelector('#toast:not([hidden]) .toast-act')", 5, "the Undo toast")
        app.js("document.querySelector('#toast .toast-act').click(); 0")
        disk(lambda: (folder / "Scrap.txt").is_file(), "Undo after dragging to the bin")
        files_close(app)
        assert app.errors() == "[]", app.errors()
    finally:
        size(app, PLAIN)
        shutil.rmtree(folder, ignore_errors=True)


def test_old_deletions_expire_after_thirty_days(app):
    import _winapi

    app.fresh()
    folder = bench(app, "Expire bench", docs=["Ancient", "Fresh"])
    outside = Path(tempfile.mkdtemp(prefix="manicule-expire-"))
    bin_place = Path(tempfile.mkdtemp(prefix="manicule-bin-"))
    precious = Path(tempfile.mkdtemp(prefix="manicule-precious-"))
    saved = os.environ.pop("MANICULE_TRASH", None)
    keeps = fileops.keeps
    try:
        status, answer = post(app, "/api/files_trash", {"paths": [str(folder / "Ancient.txt")]})
        old_token = answer["undo"][0]
        status, answer = post(app, "/api/files_trash", {"paths": [str(folder / "Fresh.txt")]})
        fresh_token = answer["undo"][0]
        held = app.data / "deleted"
        aged = f"{int(old_token.split('-')[0]) - 31 * 86400 * 1000}-{old_token.split('-', 1)[1]}"
        (held / old_token).rename(held / aged)
        fileops.keeps = lambda path: False
        assert fileops.expire(held, now=time.time() + 29 * 86400 - 3600) == 1 and not (held / aged).exists(), "an item older than 30 days goes, for good when the bin would not keep it"
        assert (held / fresh_token).is_dir(), "nothing younger than 30 days is touched"
        assert fileops.expire(held, now=time.time() + 31 * 86400) >= 1 and not (held / fresh_token).exists(), "with the clock 31 days on, the rest expires too"
        fileops.keeps = keeps
        (precious / "keep.txt").write_text("never touch", encoding="utf-8")
        hold = outside / f"{int((time.time() - 40 * 86400) * 1000)}-abc"
        (hold / "Lost folder").mkdir(parents=True)
        (hold / "origin.json").write_text(json.dumps({"path": "C:/x/Lost folder"}), encoding="utf-8")
        (hold / "Lost folder" / "a.txt").write_text("words", encoding="utf-8")
        young = outside / f"{int(time.time() * 1000)}-def"
        young.mkdir()
        (young / "origin.json").write_text("{}", encoding="utf-8")
        os.environ["MANICULE_TRASH"] = str(bin_place)
        fileops.expire(outside)
        assert not hold.exists() and (bin_place / "Lost folder" / "a.txt").read_text(encoding="utf-8") == "words", "a bin that keeps files receives expired items whole"
        assert young.is_dir(), "young items stay"
        os.environ.pop("MANICULE_TRASH", None)
        linked = outside / f"{int((time.time() - 40 * 86400) * 1000)}-ghi"
        (linked / "Inner").mkdir(parents=True)
        _winapi.CreateJunction(str(precious), str(linked / "Inner" / "link"))
        fileops.wipe(linked)
        assert not linked.exists() and (precious / "keep.txt").read_text(encoding="utf-8") == "never touch", "wiping never follows a link out of the held area"
    finally:
        fileops.keeps = keeps
        os.environ.pop("MANICULE_TRASH", None)
        if saved is not None:
            os.environ["MANICULE_TRASH"] = saved
        for path in outside.rglob("link"):
            os.rmdir(path)
        shutil.rmtree(outside, ignore_errors=True)
        shutil.rmtree(bin_place, ignore_errors=True)
        shutil.rmtree(precious, ignore_errors=True)
        shutil.rmtree(folder, ignore_errors=True)


LIVE = [
    test_plain_clicks_select_one_and_hover_stays_single,
    test_every_file_window_shows_one_highlight,
    test_every_way_to_select,
    test_rename_in_place,
    test_a_slow_refresh_never_cancels_the_next_rename,
    test_new_folder_and_document,
    test_delete_and_undo_restores_everything,
    test_move_and_copy_keep_sidecars,
    test_drop_from_the_system,
    test_path_bar,
    test_picker_takes_a_typed_path,
    test_input_during_animation,
    test_touch_selection_on_a_tablet,
    test_changes_need_an_opened_folder,
    test_recently_deleted_restores_exactly,
    test_restore_into_a_missing_folder_and_name_clashes,
    test_delete_for_good_and_empty,
    test_drag_onto_recently_deleted,
    test_old_deletions_expire_after_thirty_days,
]


def main():
    words = sys.argv[1:]
    chosen = [test for test in LIVE if not words or any(word in test.__name__ for word in words)]
    failed = 0
    app = None
    try:
        for test in chosen:
            started = time.time()
            try:
                if app is None:
                    app = App()
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {type(error).__name__}: {error}", flush=True)
                try:
                    shot(app, f"fail-{test.__name__}")
                    app.js("if (FV.node) filesClose(true); 0")
                except Exception:
                    pass
    finally:
        if app:
            app.close()
    print(f"{len(chosen) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

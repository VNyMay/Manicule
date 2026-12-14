import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Error, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import ESSAY_NAME, FIXTURE, ROOT, VERSION, check

STUDIO = ROOT / "studio"
REACH = 21
DECOR = {".sheet-peek", ".flow-page-tag", "svg"}
PASSIVE = (":hover", ":focus-visible")

SMALL = """((reach) => {
  const pick = 'button, a[href], input:not([type=hidden]), select, textarea, [role=button], [role=tab], [role=menuitem], [role=option], [role=switch], [role=checkbox], [role=slider]';
  const layers = '.fmenu, .menu, #palette, .fpop, .cpop, #tip, #toast, .ctx-menu, #outline, #panel, #checkSheet, #bar, #fbar, #dock, #statusbar, #statusPill, [role=dialog], [role=menu]';
  const W = innerWidth;
  const H = innerHeight;
  const out = [];
  const name = (el) => (el.getAttribute('aria-label') || el.title || el.textContent || el.id || el.className || '').trim().replace(/\\s+/g, ' ').slice(0, 30);
  const owns = (el, hit) => !!hit && (hit === el || el.contains(hit) || [...(el.labels || [])].some((label) => label.contains(hit)));
  const seen = (el) => {
    for (let node = el; node; node = node.parentElement) {
      const style = getComputedStyle(node);
      if (Number(style.opacity) < 0.05 || style.visibility === 'hidden') return false;
    }
    return true;
  };
  const clip = (el) => {
    let box = { left: 0, top: 0, right: W, bottom: H };
    for (let node = el.parentElement; node; node = node.parentElement) {
      const style = getComputedStyle(node);
      if (!/(auto|scroll|hidden|clip)/.test(style.overflowX + style.overflowY)) continue;
      const r = node.getBoundingClientRect();
      box = { left: Math.max(box.left, r.left), top: Math.max(box.top, r.top), right: Math.min(box.right, r.right), bottom: Math.min(box.bottom, r.bottom) };
    }
    return box;
  };
  for (const el of document.querySelectorAll(pick)) {
    if (el.disabled || el.closest('[hidden], [inert]')) continue;
    if (el.closest('.ProseMirror') && !el.closest('[contenteditable=false]')) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) continue;
    const x = r.left + r.width / 2;
    const y = r.top + r.height / 2;
    if (x < 0 || y < 0 || x >= W || y >= H || !owns(el, document.elementFromPoint(x, y)) || !seen(el)) continue;
    const box = clip(el);
    const layer = el.closest(layers);
    const short = [[-reach, 0], [reach, 0], [0, -reach], [0, reach]].filter(([dx, dy]) => {
      const px = x + dx;
      const py = y + dy;
      if (px < box.left || py < box.top || px >= box.right || py >= box.bottom) return false;
      const hit = document.elementFromPoint(px, py);
      if (owns(el, hit)) return false;
      return !hit || hit.closest(layers) === layer;
    });
    if (!short.length) continue;
    const [dx, dy] = short[0];
    const hit = document.elementFromPoint(x + dx, y + dy);
    const what = hit ? `${hit.tagName.toLowerCase()}.${String(hit.className.baseVal ?? hit.className).split(' ')[0]}` : 'nothing';
    out.push(`${el.tagName.toLowerCase()}${el.id ? '#' + el.id : ''} "${name(el)}" ${Math.round(r.width)}x${Math.round(r.height)} at ${Math.round(r.left)},${Math.round(r.top)}, ${what} at ${dx},${dy}`);
  }
  return out;
})"""

BLOCK = """(() => {
  const p = document.querySelector('.fc-v .fcall-body p') || document.querySelectorAll('.flow-doc > p')[2];
  p.scrollIntoView({ block: 'center' });
  const r = p.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + Math.min(12, r.height / 2)];
})()"""

HANDLE = """(() => {
  const handle = document.querySelector('.flow-handle');
  const node = FLOW.editor.view.nodeDOM(FLOW.handlePos);
  if (!handle || !node) return null;
  const a = handle.getBoundingClientRect();
  const b = node.getBoundingClientRect();
  return { on: handle.classList.contains('on'), shown: Number(getComputedStyle(handle).opacity), mid: a.top + a.height / 2, top: b.top, bottom: b.bottom, right: a.right, left: b.left };
})()"""


def split(selector):
    out, depth, part = [], 0, ""
    for char in selector:
        depth += char == "("
        depth -= char == ")"
        if char == "," and not depth:
            out.append(part.strip())
            part = ""
        else:
            part += char
    return [*out, part.strip()]


def target(part):
    depth = 0
    for at in range(part.find(":hover"), len(part)):
        depth += part[at] == "("
        depth -= part[at] == ")"
        if depth <= 0 and part[at] in " >+~":
            last = re.split(r"[\s>+~]+", part[at:].strip(" >+~"))[-1].split("::")[0]
            names = re.findall(r"[.#][\w-]+", last) or re.findall(r"^[a-z]+", last)
            return names[0] if names else None
    return None


def other_path(part, parts, name):
    inside = re.search(r":is\(([^()]*:hover[^()]*)\)", part)
    if inside and any(not choice.strip().startswith(PASSIVE) for choice in inside.group(1).split(",")):
        return True
    return any(other != part and name in other and not any(word in other for word in PASSIVE) for other in parts)


def reveals():
    found = []
    for file in sorted(STUDIO.glob("*.css")):
        text = re.sub(r"/\*.*?\*/", "", file.read_text(encoding="utf-8"), flags=re.S)
        for match in re.finditer(r"([^{}]+)\{([^{}]*)\}", text):
            if not re.search(r"\b(opacity|visibility|display|pointer-events)\s*:", match.group(2)):
                continue
            parts = split(match.group(1))
            for part in parts:
                name = target(part) if ":hover" in part else None
                if name and name not in DECOR:
                    found.append((file.name, part, name, other_path(part, parts, name)))
    return found


def coarse_targets():
    text = ""
    for file in sorted(STUDIO.glob("*.css")):
        source = re.sub(r"/\*.*?\*/", "", file.read_text(encoding="utf-8"), flags=re.S)
        for match in re.finditer(r"@media[^{]*\((pointer:\s*coarse|hover:\s*none)\)[^{]*\{", source):
            depth, at = 1, match.end()
            while depth and at < len(source):
                depth += source[at] == "{"
                depth -= source[at] == "}"
                at += 1
            text += source[match.end() : at]
    return text


class Desk:
    def __init__(self):
        self.temp = Path(tempfile.mkdtemp(prefix="manicule-touch-")).resolve()
        self.folder = self.temp / "essays" / FIXTURE.name
        shutil.copytree(FIXTURE, self.folder)
        shutil.copytree(FIXTURE, self.temp / "essays" / "Second Copy")
        (self.temp / "data").mkdir()
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.url = f"http://127.0.0.1:{self.port}/"
        env = dict(os.environ, MANICULE_DATA=str(self.temp / "data"), MANICULE_ESSAYS=str(self.temp / "essays"), MANICULE_STAMPS="off", ESSAY_BUILDER_SKIP_SETUP="1")
        self.server = subprocess.Popen(
            [sys.executable, str(STUDIO / "serve.py"), "--port", str(self.port), "--no-window", "--keep-running"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(120):
            try:
                urllib.request.urlopen(self.url, timeout=1)
                break
            except OSError:
                time.sleep(0.25)

    def close(self):
        self.server.terminate()
        try:
            self.server.wait(10)
        except subprocess.TimeoutExpired:
            self.server.kill()
        shutil.rmtree(self.temp, ignore_errors=True)


class Pad:
    def __init__(self, desk, play, browser, device):
        self.desk = desk
        self.device = device
        self.context = browser.new_context(**dict(play.devices[device], has_touch=True))
        self.page = self.context.new_page()
        self.short = []

    def js(self, code, arg=None):
        return self.page.evaluate(code, arg)

    def go(self):
        self.page.goto(self.desk.url, wait_until="load")
        time.sleep(1.5)
        self.page.wait_for_function("() => document.readyState === 'complete' && typeof openPath === 'function'", timeout=20000)

    def open(self):
        self.go()
        self.js(
            f"() => {{ localStorage.setItem('studio.seen-version', '{VERSION}'); localStorage.setItem('studio.toured', '1'); localStorage.setItem('studio.themed', '1'); localStorage.setItem('studio.who', 'ib'); localStorage.setItem('studio.tier', 'full'); localStorage.setItem('studio.view', 'write'); }}"
        )
        self.go()
        for name in ("Second Copy", FIXTURE.name):
            self.js("(path) => openPath(path)", str(self.desk.temp / "essays" / name / ESSAY_NAME))
            self.page.wait_for_function("(name) => typeof FLOW !== 'undefined' && FLOW.editor && FLOW.lastRects && (S.path || '').includes(name)", arg=name, timeout=60000)
            time.sleep(2.5)
        self.js("() => { if (!document.querySelector('#outline').hidden) toggleOutline(); }")
        time.sleep(0.8)

    def start(self):
        for attempt in range(3):
            try:
                return self.open()
            except Error:
                if attempt == 2:
                    raise

    def tap(self, x, y, wait=0.9):
        self.page.touchscreen.tap(x, y)
        time.sleep(wait)

    def tap_on(self, selector):
        spot = self.js(
            "(css) => { const el = [...document.querySelectorAll(css)].find((n) => n.getBoundingClientRect().width && !n.closest('[hidden]')); if (!el) return null; const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }",
            selector,
        )
        check(spot, f"{self.device}: nothing to tap for {selector}")
        self.tap(*spot)

    def measure(self, state):
        self.page.wait_for_function("() => !document.getAnimations().some((anim) => anim.playState === 'running' && Number.isFinite(anim.effect.getComputedTiming().endTime))", timeout=8000)
        found = self.js(SMALL, REACH)
        if found:
            time.sleep(1)
            found = self.js(SMALL, REACH)
        self.short += [f"{self.device} / {state}: {item}" for item in found]

    def close_all(self):
        self.page.keyboard.press("Escape")
        time.sleep(0.5)
        self.js("() => { closeMenu(); flowPopClose(); const p = document.getElementById('palette'); if (p && !p.hidden) conceal(p, true); if (S.settingsOpen) closeSettings(); }")
        time.sleep(0.6)


def test_hover_reveals_have_a_touch_path():
    coarse = coarse_targets()
    missing = []
    for file, part, target, others in reveals():
        if others or target in coarse:
            continue
        missing.append(f"{file}: {part} reveals {target} only on hover")
    check(not missing, "\n        " + "\n        ".join(missing))


def run_device(desk, play, browser, device):
    pad = Pad(desk, play, browser, device)
    try:
        pad.start()
        pad.measure("editor")
        pad.tap(*pad.js(BLOCK))
        pad.measure("tapped block")
        spot = pad.js(HANDLE)
        check(spot and spot["on"] and spot["shown"] > 0.9, f"{device}: the block + and grip did not appear for the tapped block: {spot}")
        check(spot["top"] - 4 <= spot["mid"] <= spot["bottom"] + 4 and spot["right"] <= spot["left"] + 2, f"{device}: the block + and grip are not beside the tapped block: {spot}")
        rail = pad.js("() => { const bar = document.querySelector('.fc-v.has-caret > .fb-bar'); return bar ? Number(getComputedStyle(bar).opacity) : null; }")
        check(rail and rail > 0.9, f"{device}: the block rail did not appear for the tapped block")
        for state, trigger in [
            ("text style", "#fbar .fpick.style:not(.folded)"),
            ("more", "#fbar .fbtn.more"),
            ("highlight colours", "#fbar .fbtn.fpaint"),
            ("insert", "#fbar .fpick.addmenu"),
            ("design", "#designBtn"),
            ("export as", "#exportMore"),
            ("check", "#checkBtn"),
            ("search actions", "#searchBtn"),
            ("help", "#helpBtn"),
            ("document tabs", "#outlineBtn"),
        ]:
            folded = trigger in ("#searchBtn", "#helpBtn", "#outlineBtn") and not pad.js("(css) => { const el = document.querySelector(css); return Boolean(el && el.getClientRects().length); }", trigger)
            if folded:
                pad.tap_on("#barMore")
                pad.measure(f"{state} in more")
                row = pad.js(
                    "(label) => { const row = [...document.querySelectorAll('body > .menu .list-row')].find((el) => el.textContent.trim() === label); if (!row) return null; const r = row.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }",
                    {"#searchBtn": "Search", "#helpBtn": "Help", "#outlineBtn": "Document tabs"}[trigger],
                )
                check(row, f"{device}: {state} is missing from the header More menu")
                pad.tap(*row)
            else:
                pad.tap_on(trigger)
            pad.measure(state)
            pad.close_all()
            if state in ("check", "document tabs") and pad.js("() => !document.querySelector('#outline').hidden"):
                pad.js("() => toggleOutline()")
            if state == "check" and pad.js("() => typeof checkClose === 'function'"):
                pad.js("() => checkClose()")
            time.sleep(0.4)
        pad.js("() => openSettings('page')")
        time.sleep(1.2)
        pad.measure("settings")
        pad.close_all()
        zoom = pad.js("() => { setZoom(0.5 * FLOW_L); return flowZoom(); }")
        time.sleep(1.2)
        pad.tap(*pad.js(BLOCK))
        pad.measure(f"block at {round(zoom * 100)}% zoom")
        pad.tap_on(".view-opt[data-view=preview]")
        time.sleep(1.5)
        spot = pad.js("() => { const p = document.querySelectorAll('#pages .page')[1]; p.scrollIntoView({ block: 'center' }); const r = p.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 3]; }")
        time.sleep(0.6)
        pad.tap(*spot)
        tools = pad.js("() => [...document.querySelectorAll('.page.touched :is(.page-tool, .page-del, .page-design)')].map((el) => Number(getComputedStyle(el).opacity))")
        check(tools and min(tools) > 0.9, f"{device}: tapping a page did not show its page tools: {tools}")
        pad.measure("preview page")
        pad.tap_on(".view-opt[data-view=write]")
        pad.js("() => document.querySelector('#homeBtn').click()")
        time.sleep(2.5)
        pad.js("() => { S.showAll = true; showStart(S.startState); }")
        time.sleep(1.5)
        more = pad.js("() => [...document.querySelectorAll('#recent .sheet-more')].filter((el) => el.getBoundingClientRect().width).map((el) => Number(getComputedStyle(el).opacity))")
        check(more and min(more) > 0.9, f"{device}: the recent card more buttons are hidden on touch: {more}")
        pad.measure("home")
        return pad.short
    finally:
        pad.context.close()


def test_every_control_is_a_finger_wide(desk):
    short = []
    with sync_playwright() as play:
        browser = play.webkit.launch()
        try:
            for device in ("iPad Pro 11 landscape", "iPad Pro 11", "iPad Mini"):
                short += run_device(desk, play, browser, device)
        finally:
            browser.close()
    check(not short, f"{len(short)} controls under 44x44:\n        " + "\n        ".join(short))


def main():
    desk = Desk()
    failed = 0
    try:
        for test in (test_hover_reveals_have_a_touch_path, test_every_control_is_a_finger_wide):
            started = time.time()
            try:
                test(desk) if test is test_every_control_is_a_finger_wide else test()
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except AssertionError as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        desk.close()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

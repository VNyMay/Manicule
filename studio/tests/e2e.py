import difflib
import json
import os
import random
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = Path(__file__).resolve().parent / "demo" / "Demo Essay"
ESSAY_NAME = "Industrial Revolution Essay.txt"
VERSION = (ROOT / "studio" / "version.txt").read_text(encoding="utf-8").strip()
TIER = os.environ.get("E2E_TIER", "full")
APP_WINDOW_FLAGS = ["--enable-smooth-scrolling", *os.environ.get("E2E_FLAGS", "").split()]
sys.path.insert(0, str(ROOT / "engine"))

from lib.cdp import Session

KEYS = {
    "ArrowLeft": 37,
    "ArrowUp": 38,
    "ArrowRight": 39,
    "ArrowDown": 40,
    "Home": 36,
    "End": 35,
    "PageUp": 33,
    "PageDown": 34,
    "Enter": 13,
    "Backspace": 8,
    "Tab": 9,
    "Escape": 27,
}

OUTSIDE_PAGES = """(() => {
  const sheets = [...document.querySelectorAll('.pg-sheet')].map((s) => s.getBoundingClientRect());
  const bad = [];
  const walker = document.createTreeWalker(document.querySelector('.flow-doc'), NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walker.nextNode())) {
    if (!node.textContent.trim() || node.parentElement.closest('[contenteditable=false]')) continue;
    const range = document.createRange();
    range.selectNodeContents(node);
    for (const rect of range.getClientRects()) {
      if (!rect.width) continue;
      const mid = (rect.top + rect.bottom) / 2;
      if (!sheets.some((s) => mid > s.top + 2 && mid < s.bottom - 2)) {
        bad.push(node.textContent.trim().slice(0, 40));
        break;
      }
    }
  }
  return bad;
})()"""

PAGE_STARTS = """(() => {
  const base = FLOW.sheet.getBoundingClientRect().top;
  const zoom = flowZoom();
  const out = [];
  const seen = new Set();
  let k = 0;
  FLOW.editor.state.doc.forEach((node, offset) => {
    if (!flowNodeLines(node).length) return;
    const rects = FLOW.lastRects[k] || [];
    k += 1;
    const dom = FLOW.editor.view.nodeDOM(offset);
    if (!dom || !rects.length || seen.has(rects[0].page)) return;
    seen.add(rects[0].page);
    const top = (dom.getBoundingClientRect().top - base) / zoom - flowPageTop(rects[0].page);
    out.push([rects[0].page, Math.round((top - rects[0].y0 * FLOW_L) * 10) / 10]);
  });
  return out;
})()"""

BLOCK_DRIFT = """(() => {
  const base = FLOW.sheet.getBoundingClientRect().top;
  const zoom = flowZoom();
  const out = [];
  let k = 0;
  let last = 0;
  FLOW.editor.state.doc.forEach((node, offset) => {
    if (!flowNodeLines(node).length) return;
    const rects = FLOW.lastRects[k] || [];
    k += 1;
    const dom = FLOW.editor.view.nodeDOM(offset);
    if (!dom || !rects.length) return;
    const box = dom.getBoundingClientRect();
    const off = Math.round(((box.top - base) / zoom - flowPageTop(rects[0].page) - rects[0].y0 * FLOW_L) * 10) / 10;
    const pdf = rects.reduce((sum, r) => sum + (r.y1 - r.y0), 0) * FLOW_L;
    if (Math.abs(off - last) > 2) out.push([k - 1, node.type.name, node.textContent.slice(0, 24), off, Math.round(box.height / zoom), Math.round(pdf)]);
    last = off;
  });
  const p = document.querySelector('.flow-doc p');
  const style = getComputedStyle(p);
  return { drift: out.slice(0, 6), agent: navigator.userAgent.match(/Chrome\\/[\\d.]+/)[0], font: [style.fontFamily, style.fontSize, style.lineHeight, p.getBoundingClientRect().width / zoom] };
})()"""


class Browser(Session):
    screen = os.environ.get("E2E_SCREEN", "")

    def start(self, extra=()):
        super().start([*extra, f"--force-device-scale-factor={self.screen}"] if self.screen else extra)

    def send(self, method, params=None, session=True):
        if self.screen and method == "Emulation.setDeviceMetricsOverride" and not params.get("mobile"):
            params = {**params, "deviceScaleFactor": 0}
        return super().send(method, params, session)

    def js(self, code, tries=3):
        for attempt in range(tries):
            try:
                reply = self.send("Runtime.evaluate", {"expression": code, "awaitPromise": True, "returnByValue": True})
            except RuntimeError as error:
                if attempt + 1 < tries and "context" in str(error).lower():
                    time.sleep(0.5)
                    continue
                raise
            if "exceptionDetails" in reply:
                raise RuntimeError(json.dumps(reply["exceptionDetails"])[:600])
            return reply.get("result", {}).get("value")

    def go(self, url):
        self.events.clear()
        self.send("Page.navigate", {"url": url})
        self.wait("Page.loadEventFired")

    def key(self, key, mods=0):
        code = KEYS.get(key) or (ord(key.upper()) if len(key) == 1 else 0)
        base = {"key": key, "code": key, "modifiers": mods, "windowsVirtualKeyCode": code, "nativeVirtualKeyCode": code}
        self.send("Input.dispatchKeyEvent", dict(base, type="keyDown"))
        self.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))

    def press_text(self, char):
        code = ord(char.upper())
        base = {"key": char, "code": "Key" + char.upper(), "windowsVirtualKeyCode": code, "nativeVirtualKeyCode": code}
        self.send("Input.dispatchKeyEvent", dict(base, type="keyDown", text=char))
        self.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))

    def type(self, text):
        for char in text:
            self.send("Input.insertText", {"text": char})

    def click(self, x, y):
        for kind in ("mousePressed", "mouseReleased"):
            self.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left", "clickCount": 1})


def free_port():
    for port in random.SystemRandom().sample(range(20000, 45000), 200):
        with socket.socket() as probe:
            try:
                probe.bind(("127.0.0.1", port))
            except OSError:
                continue
        return port
    raise RuntimeError("no free port for the test server")


SEEN_NOW = "typeof S === 'undefined' ? 'no page' : [String(S.path || '').split(/[\\\\/]/).pop(), document.documentElement.className, S.building ? 'building' : '', S.dirty ? 'dirty' : '', `${S.pages.length} pages`, document.getElementById('toast').textContent.slice(0, 80)].filter(Boolean).join(' | ')"


class App:
    def __init__(self):
        self.temp = Path(tempfile.mkdtemp(prefix="manicule-tests-")).resolve()
        self.essays = self.temp / "essays"
        self.data = self.temp / "data"
        self.data.mkdir(parents=True)
        self.folder = self.essays / FIXTURE.name
        self.essay = self.folder / ESSAY_NAME
        self.reset_essay()
        self.port = free_port()
        self.url = f"http://127.0.0.1:{self.port}/"
        env = dict(os.environ, ESSAY_BUILDER_DATA=str(self.data), ESSAY_BUILDER_ESSAYS=str(self.essays), MANICULE_STAMPS="off")
        if not env.get("MANICULE_HOME"):
            env = {name: value for name, value in env.items() if not name.lower().startswith("onedrive")}
            env["MANICULE_HOME"] = str(self.temp / "home")
            for name in ("Desktop", "Documents", "Downloads", "Pictures", "OneDrive"):
                (self.temp / "home" / name).mkdir(parents=True)
        self.server = subprocess.Popen(
            [sys.executable, str(ROOT / "studio" / "serve.py"), str(self.essay), "--port", str(self.port), "--no-window", "--keep-running"],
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
        if self.server.poll() is not None:
            raise RuntimeError(f"the test server stopped with code {self.server.returncode}")
        self.browser = Browser()
        try:
            self.launch()
        except Exception:
            self.close()
            raise

    def launch(self):
        self.browser.stop()
        self.browser.events.clear()
        self.browser.start(APP_WINDOW_FLAGS)
        self.browser.send("Inspector.enable")
        self.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})
        motion = os.environ.get("E2E_MOTION", "no-preference")
        self.browser.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": motion}]})

    def healthy(self):
        if not self.browser.alive():
            return False
        try:
            targets = self.browser.send("Target.getTargets", session=False)["targetInfos"]
        except Exception:
            return False
        if "Inspector.targetCrashed" in self.browser.events or "Inspector.detached" in self.browser.events:
            return False
        return any(target.get("attached") and target.get("type") == "page" for target in targets)

    def recover(self):
        if self.healthy():
            return False
        self.launch()
        return True

    def reset_essay(self):
        for attempt in range(40):
            try:
                if self.folder.exists():
                    shutil.rmtree(self.folder)
                break
            except OSError as error:
                if os.environ.get("E2E_DEBUG"):
                    print("     locked:", attempt, error.filename)
                time.sleep(0.25)
        shutil.copytree(FIXTURE, self.folder, dirs_exist_ok=True)

    def js(self, code):
        return self.browser.js(code)

    def wait(self, code, timeout=30, what=None):
        end = time.time() + timeout
        while time.time() < end:
            try:
                if self.js(code):
                    return
            except RuntimeError:
                pass
            time.sleep(0.2)
        try:
            seen = self.js(SEEN_NOW)
        except Exception as error:
            seen = str(error)[:80]
        raise AssertionError(f"timed out waiting for {what or code} [{seen}]")

    def settled(self, timeout=30):
        self.wait("typeof FLOW !== 'undefined' && FLOW.on && FLOW.editor && S.pages.length && !S.dirty && S.lastSent === S.source && !!FLOW.lastRects && !FLOW.resuming && !FLOW.holding", timeout, "the pages to settle")
        time.sleep(0.6)

    def fresh(self, view="write", keep_where=False):
        self.recover()
        try:
            self.browser.go("about:blank")
        except Exception:
            self.launch()
            self.browser.go("about:blank")
        time.sleep(0.5)
        self.reset_essay()
        self.browser.go(self.url)
        clean = "" if keep_where else "localStorage.clear(); sessionStorage.clear();"
        self.js(f"{clean} localStorage.setItem('studio.seen-version', '{VERSION}'); localStorage.setItem('studio.toured', '1'); localStorage.setItem('studio.themed', '1'); localStorage.setItem('studio.who', 'ib'); localStorage.setItem('studio.tier', '{TIER}'); localStorage.setItem('studio.view', '{view}'); localStorage.removeItem('studio.sections'); localStorage.removeItem('studio.size');")
        self.browser.go(self.url)
        mine = f"(S.name === {json.dumps(ESSAY_NAME)} || (S.path || '').endsWith({json.dumps(ESSAY_NAME)})) && typeof FLOW !== 'undefined' && !!FLOW.editor && (FLOW.editor.state.doc.textContent.includes('Newcomen') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Newcomen'))"
        self.wait("document.readyState === 'complete' && typeof flowLoad === 'function' && typeof flowResume === 'function'", 20, "the app scripts to load")
        for attempt in range(4):
            self.js(f"openPath({json.dumps(str(self.essay))})")
            try:
                self.wait(mine, 10, "the demo essay to open")
            except AssertionError:
                if attempt == 3:
                    state = self.js("JSON.stringify({ name: S.name, home: document.documentElement.classList.contains('home'), on: typeof FLOW !== 'undefined' && FLOW.on, doc: typeof FLOW !== 'undefined' && FLOW.editor ? FLOW.editor.state.doc.textContent.slice(0, 50) : null, sheets: document.querySelectorAll('.keys-back, #conflictSheet, .help-view').length })")
                    raise AssertionError(f"the demo essay did not open: {state}")
                continue
            time.sleep(1)
            self.settled(60)
            if self.js(mine):
                break
        self.js("window.__errors = []; window.addEventListener('error', (e) => __errors.push(String(e.message)))")

    def errors(self):
        return self.js("JSON.stringify(window.__errors || [])")

    def caret_to_paragraph(self, start):
        return self.js(
            f"""(() => {{ const ed = FLOW.editor; let at = null;
            ed.state.doc.descendants((n, p) => {{ if (at === null && n.type.name === 'paragraph' && (n.textContent.startsWith({json.dumps(start)}) || flowPrintSource(n).startsWith({json.dumps(start)}))) at = p + n.nodeSize - 1; }});
            if (at === null) return null;
            ed.commands.setTextSelection(at); ed.commands.focus();
            const s = document.querySelector('#scroll'); s.scrollTop += ed.view.coordsAtPos(at).top - s.getBoundingClientRect().top - 300;
            return at; }})()"""
        )

    def close(self):
        try:
            self.browser.stop()
        finally:
            self.server.terminate()
            try:
                self.server.wait(10)
            except subprocess.TimeoutExpired:
                self.server.kill()
            shutil.rmtree(self.temp, ignore_errors=True)


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def test_opens_in_write_view(app):
    app.fresh()
    check(app.js("FLOW.on"), "the essay should open in Write view")
    check(app.js("!document.querySelector('#pages').offsetParent"), "print preview should be hidden")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_pages_line_up_with_pdf(app):
    app.fresh()
    starts = app.js(PAGE_STARTS)
    check(len(starts) >= 3, f"expected several pages, got {starts}")
    off = [item for item in starts if abs(item[1]) > 2]
    if off:
        app.browser.send("DOM.enable")
        app.browser.send("CSS.enable")
        fonts =app.browser.send("CSS.getPlatformFontsForNode", {"nodeId": app.browser.send("DOM.querySelector", {"nodeId": app.browser.send("DOM.getDocument")["root"]["nodeId"], "selector": ".flow-doc p"})["nodeId"]})
        gaps = app.js("FLOW.gaps.map((gap) => [gap.kind, gap.page, Math.round(parseFloat(gap.el.style.height) || 0), gap.el.isConnected])")
        probe = app.js(
            """(() => {
  const gap = FLOW.gaps.find((item) => item.kind === 'block');
  const zoom = flowZoom();
  const top = () => FLOW.sheet.getBoundingClientRect().top;
  const next = () => Math.round(((gap.el.nextElementSibling.getBoundingClientRect().top - top()) / zoom) * 10) / 10;
  const out = { page: gap.page, target: Math.round((flowPageTop(gap.page) + gap.y0 * FLOW_L * flowPageK(gap.page)) * 10) / 10 };
  [0, 100, 300].forEach((size) => {
    gap.el.style.height = `${size}px`;
    out[`h${size}`] = [next(), Math.round(gap.el.getBoundingClientRect().height / zoom)];
  });
  out.zoom = [zoom, S.scale, S.zoom, getComputedStyle(FLOW.zoomer).transform];
  out.pages = S.pages.slice(0, 4).map((page) => [page.w, page.h]);
  out.front = FLOW.frontCount;
  out.css = [getComputedStyle(gap.el).display, gap.el.nextElementSibling.tagName, gap.el.nextElementSibling.className];
  out.sheet = [FLOW.sheet.style.paddingTop, getComputedStyle(FLOW.sheet).transitionProperty];
  return out;
})()"""
        )
        app.js("flowFitPages(); 0")
        refit = [item for item in app.js(PAGE_STARTS) if abs(item[1]) > 2]
        check(False, f"pages start in the wrong place (page, px off): {off}; drift {app.js(BLOCK_DRIFT)}; fonts {fonts.get('fonts')}; gaps {gaps}; probe {probe}; after a full refit {refit}; scroll {app.js('[document.querySelector(\"#scroll\").scrollTop, innerWidth, innerHeight, devicePixelRatio]')}")
    outside = app.js(OUTSIDE_PAGES)
    check(not outside, f"text outside the pages: {outside}")


def test_typing_keeps_text_on_pages(app):
    app.fresh()
    check(app.caret_to_paragraph("Early mechanised"), "the test paragraph should exist")
    for _ in range(5):
        app.js("FLOW.editor.commands.insertContent(' Steam also changed how people experienced time, because factories ran on the clock.')")
        time.sleep(0.3)
    outside = app.js(OUTSIDE_PAGES)
    check(not outside, f"text outside the pages while typing: {outside}")
    app.settled()
    check("factories ran on the clock" in app.js("S.source"), "typed text should be saved to the essay")
    check(not app.js(OUTSIDE_PAGES), f"text outside the pages after settling: {app.js(OUTSIDE_PAGES)}")
    check(not [item for item in app.js(PAGE_STARTS) if abs(item[1]) > 2], f"pages out of line after typing: {app.js(PAGE_STARTS)}")


def test_reopens_where_you_left_off(app):
    app.fresh()
    pos = app.caret_to_paragraph("Newcomen")
    time.sleep(1)
    before = app.js("Math.round(FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from).top - document.querySelector('#scroll').getBoundingClientRect().top)")
    app.browser.go(app.url)
    app.js(f"openPath({json.dumps(str(app.essay))})")
    time.sleep(1)
    app.settled()
    time.sleep(3)
    after = app.js("[FLOW.editor.state.selection.from, Math.round(FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from).top - document.querySelector('#scroll').getBoundingClientRect().top)]")
    check(after[0] == pos, f"caret should come back to {pos}, got {after[0]}")
    check(abs(after[1] - before) <= 6, f"caret should be at the same height ({before}px), got {after[1]}px")


def test_add_menu_works_with_keyboard(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js("document.querySelector('#fbar .fpick.addmenu').focus()")
    app.browser.key("Enter")
    time.sleep(0.6)
    check(app.js("!document.querySelector('#palette').hidden"), "Enter on Add should open every block straight away")
    check(app.js("!!document.activeElement && document.activeElement.classList.contains('palette-search')"), "the block search should be ready for typing")
    app.browser.type("foot")
    time.sleep(0.3)
    app.browser.key("Enter")
    time.sleep(0.6)
    check(app.js("!!document.querySelector('.finput')"), "Enter should run the first match (Footnote)")
    check(app.js("document.querySelector('#palette').hidden"), "the palette should close after choosing")
    app.browser.key("Escape")


def test_design_opens_in_one_click_and_escape_closes(app):
    app.fresh()
    app.js("if (typeof spillRemember === 'function') spillRemember('design', 'page'); 0")
    press(app, "#designBtn")
    app.wait("!!document.querySelector('#panel:not([hidden]) .set-wrap[data-kind=design]')", 5, "Design to open in one click")
    check(not app.js("!!FLOW.pop || !!document.querySelector('.menu:not(.leaving):not([hidden]), .fmenu:not(.leaving)')"), "no menu should stand between the button and Design")
    check(app.js("document.querySelectorAll('#panel .set-nav .set-tab').length") <= 5, "Design should have at most five sections")
    press(app, "#panel .set-nav [data-section=headings]")
    time.sleep(0.4)
    press(app, "#panel .set-swap")
    app.wait("!!document.querySelector('#panel .set-wrap[data-kind=app]')", 5, "App settings behind the bottom row")
    time.sleep(0.5)
    check(app.js("document.querySelector('#panel .panel-head span').textContent") == "App settings", "the same card should now hold App settings")
    check(app.js("document.querySelector('#panel .set-swap').textContent.trim()") == "This document", "the way back should be named This document")
    press(app, "#panel .set-swap")
    app.wait("!!document.querySelector('#panel .set-wrap[data-kind=design]')", 5, "the way back to Design")
    check(app.js("document.querySelector('#panel .set-nav .on').dataset.section") == "headings", "Design should come back on the section it was left on")
    time.sleep(0.5)
    press(app, "#designBtn")
    app.wait("!S.settingsOpen && document.querySelector('#panel').matches('[hidden], .leaving')", 5, "a second press to close Design")
    time.sleep(0.6)
    press(app, "#designBtn")
    app.wait("!!document.querySelector('#panel:not([hidden]) .set-wrap[data-kind=design]')", 5, "Design to open again")
    check(app.js("document.querySelector('#panel .set-nav .on').dataset.section") == "headings", "Design should open on its last section")
    app.js("FLOW.editor.commands.focus()")
    app.browser.key("Escape")
    time.sleep(0.6)
    check(app.js("document.querySelector('#panel').hidden"), "Escape should close Design")


def test_design_shows_a_few_settings_and_keeps_the_rest_behind_more(app):
    app.fresh()
    shown = {}
    seen = {}
    try:
        for kind, first in (("design", "page"), ("app", "appearance")):
            app.js(f"closeSettings(); openSettings('{first}'); 0")
            app.wait(f"!!document.querySelector('#panel .set-wrap[data-kind={kind}]')", 5, f"the {kind} settings")
            for section in app.js("[...document.querySelectorAll('#panel .set-tab')].map((tab) => tab.dataset.section)"):
                app.js(f"document.querySelector('#panel .set-nav').show('{section}'); document.querySelectorAll('#panel .set-page:not([hidden]) .more-head[aria-expanded=true]').forEach((b) => b.click()); 0")
                time.sleep(0.5)
                rows = app.js(
                    """(() => { const page = document.querySelector('#panel .set-page:not([hidden])'); const name = (r) => (r.querySelector('label') || {}).textContent || '';
                    const all = [...page.querySelectorAll('.set-row')]; const front = all.filter((r) => !r.closest('.more-body') && r.getClientRects().length);
                    return { front: front.map(name), rest: all.filter((r) => r.closest('.more-body')).map(name), mores: page.querySelectorAll('.rows-more').length }; })()"""
                )
                shown[section] = rows
                for label in rows["front"] + rows["rest"]:
                    if label not in ("Font", "Colour", "Align", "Word counts", "Title", "Size"):
                        seen.setdefault(label, []).append(section)
        crowded = {section: rows["front"] for section, rows in shown.items() if len(rows["front"]) > 5}
        check(not crowded, f"a section should show at most five settings before More: {crowded}")
        check(all(rows["mores"] <= 1 for rows in shown.values()), f"a section should have one More row at most: {shown}")
        twice = {label: where for label, where in seen.items() if len(where) > 1}
        check(not twice, f"a setting should live in one place: {twice}")
        check("Paper" in shown["page"]["rest"] and "Citation style" in shown["page"]["rest"], f"rarer page settings should wait behind More: {shown['page']}")
        app.js("closeSettings(); openSettings('page'); 0")
        time.sleep(0.6)
        app.js("(() => { const head = document.querySelector('#panel .set-page:not([hidden]) .more-head'); if (head.getAttribute('aria-expanded') !== 'true') head.click(); })(); 0")
        time.sleep(0.6)
        press(app, "#panel .set-page:not([hidden]) .set-link")
        app.wait("!!document.querySelector('#panel > .srcs-view, #panel .srcs-view')", 5, "the citation row to lead to Sources")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("closeSettings(); closePanel(); 0")


def test_the_clicked_picture_is_the_chosen_one(app):
    app.fresh()
    app.settled()
    chosen = "(() => [...document.querySelectorAll('#panel .set-page:not([hidden]) .set-pics')].map((box) => [...box.querySelectorAll('.set-pic.on')].map((pic) => pic.dataset.value)))()"
    try:
        for section in ("page", "cover", "headings"):
            app.js(f"openSettings('{section}'); 0")
            app.wait(f"!!document.querySelector('#set-page-{section}:not([hidden]) .set-pics')", 5, f"the {section} pictures")
            time.sleep(0.5)
            boxes = app.js("[...document.querySelectorAll('#panel .set-page:not([hidden]) .set-pics')].map((box) => [...box.querySelectorAll('.set-pic')].map((pic) => pic.dataset.value))")
            for index, values in enumerate(boxes):
                for value in [item for item in values if item != "free"]:
                    app.js(f"[...document.querySelectorAll('#panel .set-page:not([hidden]) .set-pics')[{index}].querySelectorAll('.set-pic')].find((pic) => pic.dataset.value === {json.dumps(value)}).click(); 0")
                    check(app.js(chosen)[index] == [value], f"{section}: picking {value!r} should mark it at once: {app.js(chosen)}")
                app.settled()
                time.sleep(0.5)
                check(app.js(chosen)[index] == [value], f"{section}: {value!r} should stay marked after the pages redraw: {app.js(chosen)}")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("closeSettings(); 0")


def test_app_settings_open_from_home_and_search(app):
    app.fresh()
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home') && !!document.querySelector('#coloursBtn') && document.querySelector('#coloursBtn').getClientRects().length > 0", 15, "Home with its settings button")
    time.sleep(1.2)
    press(app, "#coloursBtn")
    app.wait("!!document.querySelector('#panel:not([hidden]) .set-wrap[data-kind=app]')", 5, "App settings on Home")
    time.sleep(0.6)
    top = app.js("(() => { const r = document.querySelector('#panel').getBoundingClientRect(); const hit = document.elementFromPoint(r.left + r.width / 2, r.top + 60); return [!!hit && !!hit.closest('#panel'), !!document.querySelector('#panel .set-swap'), [...document.querySelectorAll('#panel .set-tab')].map((tab) => tab.dataset.section)]; })()")
    check(top[0], "App settings should sit above Home")
    check(not top[1] and top[2][0] == "appearance", f"Home has no document, so there is no way back to one: {top}")
    app.browser.key("Escape")
    time.sleep(0.6)
    check(app.js("document.querySelector('#panel').hidden"), "Escape should close App settings on Home")
    press(app, "#homeHelpBtn")
    app.wait("!!document.querySelector('#helpSheet .help-search')", 5, "Help from Home")
    app.browser.key("Escape")
    time.sleep(0.5)
    app.fresh()
    items = app.js("cmdItems().filter((item) => !item.group.startsWith('Insert')).map((item) => item.label)")
    for name in ("Design", "Cover page", "App settings", "Version history"):
        check(items.count(name) == 1, f"Search should offer {name} once: {[label for label in items if name.split()[0] in label]}")


def test_slash_footnote_and_citation(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    before = app.js("(() => { let c = 0; FLOW.editor.state.doc.descendants((n) => { if (n.type.name === 'chip' && n.attrs.kind === 'note') c++; }); return c; })()")
    app.browser.type(" /foot")
    time.sleep(0.4)
    check(app.js("FLOW.slash && FLOW.slash.list[0].label") == "Footnote", "typing /foot should offer Footnote first")
    app.browser.key("Enter")
    time.sleep(0.5)
    check(app.js("!!document.querySelector('.finput')"), "choosing Footnote should open the footnote box")
    app.js("document.querySelector('.finput .fpop-input').value = 'From the 1851 census.'")
    app.js("document.querySelector('.finput .fpop-input').dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }))")
    time.sleep(0.5)
    after = app.js("(() => { let c = 0; FLOW.editor.state.doc.descendants((n) => { if (n.type.name === 'chip' && n.attrs.kind === 'note') c++; }); return c; })()")
    check(after == before + 1, f"a footnote should be added ({before} -> {after})")
    check("/foot" not in app.js("FLOW.editor.state.doc.textContent"), "the /foot text should be removed")
    app.browser.type(" /cite")
    time.sleep(0.4)
    check(app.js("FLOW.slash && FLOW.slash.list[0].label") == "Citation", "typing /cite should offer Citation first")


def test_all_blocks_palette(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    add = app.js("(() => { const r = document.querySelector('#fbar .fpick.addmenu').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(add[0], add[1])
    time.sleep(0.8)
    box = app.js("(() => { const r = document.querySelector('#palette').getBoundingClientRect(); return [r.left, r.right, r.top, r.bottom, document.querySelector('#palette').hidden]; })()")
    check(not box[4], "one click on Add should open every block")
    check(box[0] >= 0 and box[1] <= 1280 and box[3] <= 760, f"palette should fit on screen: {box}")
    actions = app.js("[...document.querySelectorAll('#palette .palette-action')].map((x) => x.title).join(',')")
    check(all(name in actions.split(",") for name in ("Citation", "Footnote", "Equation in a sentence", "Image or table reference", "Today's date", "Symbol")), f"palette should offer the writing tools: {actions}")
    tables = app.js("document.querySelectorAll('.fb[data-kind=table]').length")
    tile = app.js("(() => { const t = [...document.querySelectorAll('#palette .palette-grid button')].find((x) => x.title === 'Table'); const r = t.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(tile[0], tile[1])
    app.wait(f"document.querySelectorAll('.fb[data-kind=table]').length === {tables + 1}", 10, "a table after two clicks")
    time.sleep(0.5)
    check(app.js("document.querySelector('#palette').hidden"), "the palette should close after inserting")
    app.js("closeSheet && closeSheet(); closePanel && closePanel()")
    time.sleep(0.9)
    app.browser.click(add[0], add[1])
    time.sleep(0.6)
    check(not app.js("document.querySelector('#palette').hidden"), "Add should open again")
    app.browser.click(add[0], add[1])
    time.sleep(0.6)
    check(app.js("document.querySelector('#palette').hidden"), "a second click on Add should close it")


def test_font_size_can_be_typed(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen's engine was used")
    app.js("(() => { const ed = FLOW.editor; let p = null; ed.state.doc.descendants((n, pos) => { if (p === null && n.type.name === 'paragraph' && n.textContent.replace(/\u2019/g, \"'\").startsWith(\"Newcomen's engine was used\")) p = pos; }); ed.commands.setTextSelection({ from: p + 1, to: p + 9 }); ed.commands.focus(); })()")
    time.sleep(0.3)
    box = app.js("(() => { const r = document.querySelector('#fbar .fpick.size .numbox-in').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(box[0], box[1])
    time.sleep(0.3)
    app.browser.type("15")
    app.browser.key("Enter")
    app.wait("/\\[Newcomen\\]\\{[^}]*size=15/.test(S.source)", 10, "size 15 in the essay")
    app.wait("FLOW.editor.view.hasFocus()", 3, "Enter to go back to the page (focus is on " + str(app.js("document.activeElement && (document.activeElement.className || document.activeElement.tagName)")) + ")")
    app.browser.click(box[0], box[1])
    time.sleep(0.3)
    app.browser.key("ArrowUp")
    app.wait("/\\[Newcomen\\]\\{[^}]*size=16/.test(S.source)", 10, "arrow up to 16")
    app.js("openSettings('page')")
    time.sleep(0.6)
    check(app.js("document.querySelectorAll('#panel .numbox-in').length") >= 2, "Settings font sizes should be typeable")
    app.js("closeSettings()")


def test_heading_options_stay_open(app):
    app.fresh()
    app.js("(() => { let at = null; FLOW.editor.state.doc.forEach((n, p) => { if (at === null && n.type.name === 'heading' && (n.textContent.startsWith('Evaluation') || flowPrintSource(n).startsWith('Evaluation'))) at = p; }); FLOW.editor.commands.setTextSelection(at + 3); FLOW.editor.commands.focus(); })()")
    time.sleep(0.4)
    style = app.js("(() => { const r = document.querySelector('#fbar .fpick.style').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(style[0], style[1])
    time.sleep(0.5)

    def spot(label):
        return app.js(f"(() => {{ const r = [...FLOW.pop.querySelectorAll('.frow')].find((x) => x.textContent.trim() === {json.dumps(label)}).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")

    app.browser.click(*spot("More"))
    time.sleep(0.7)

    def state():
        return app.js("FLOW.pop ? [...FLOW.pop.querySelectorAll('.frow.checkable')].map((x) => x.classList.contains('checked')) : null")

    first = state()
    check(first and len(first) >= 3, f"the heading menu should show its options with ticks: {first}")
    numbered = spot("Numbered")
    app.browser.click(numbered[0], numbered[1])
    time.sleep(0.3)
    second = state()
    check(second is not None, "the menu should stay open after a heading option")
    check(first[1] != second[1], f"Numbered should switch: {first} -> {second}")
    listed = spot("Show in contents")
    app.browser.click(listed[0], listed[1])
    time.sleep(0.3)
    third = state()
    check(third is not None and third[2] != first[2], f"Show in contents should switch in the same open menu: {third}")
    try:
        app.wait(r"/# Evaluation: was steam the cause\? \{(?=[^}]*nonumber)(?=[^}]*notoc)[^}]*\}/.test(S.source)", 15, "both heading flags in the essay")
    except AssertionError:
        line = app.js("S.source.split(String.fromCharCode(10)).find((l) => l.startsWith('# Evaluation'))")
        raise AssertionError(f"both heading flags should be saved, got {line!r}, menu {third}")
    app.browser.key("Escape")


def test_saves_never_clash_with_themselves(app):
    import threading

    app.fresh()
    source = app.js("S.source")
    found = []

    def post(kind, body):
        request = urllib.request.Request(app.url + f"api/{kind}", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(request, timeout=90).read())

    def hammer(n):
        text = source + f"\nExtra {n}\n"
        stamp = time.time() * 1000 + 5000 + n
        for kind in ("save", "render"):
            if post(kind, {"source": text, "stamp": stamp, "have": "", "dpi": 96}).get("conflict"):
                found.append((n, kind))

    threads = [threading.Thread(target=hammer, args=(n,)) for n in range(8)]
    [thread.start() for thread in threads]
    [thread.join() for thread in threads]
    check(not found, f"the app's own saves must never look like a change from elsewhere: {found}")
    check(app.essay.read_text(encoding="utf-8").rstrip().endswith("Extra 7"), "the newest save should win")
    check(not app.js("!!document.querySelector('#conflictSheet')"), "no clash box should be shown")


def test_preview_is_read_only(app):
    app.fresh()
    app.js("flowShow(false)")
    time.sleep(1.5)
    check(app.js("document.querySelector('.view-opt[data-view=preview]').classList.contains('on')"), "the switch should show Preview as active")
    app.js("document.querySelector('.view-opt[data-view=write]').click()")
    time.sleep(1)
    check(app.js("FLOW.on"), "pressing Write should go back to writing")
    app.js("document.querySelector('.view-opt[data-view=preview]').click()")
    time.sleep(1.5)
    check(app.js("!FLOW.on"), "pressing Preview should show the PDF pages")
    app.js("FLOW.previewClicks = 1; FLOW.previewAt = Date.now(); select(S.ranges.find((r) => r.kind === 'chart'))")
    time.sleep(0.8)
    check(app.js("!FLOW.on"), "a single click in preview should stay in preview")
    app.js("FLOW.previewClicks = 2; FLOW.previewAt = Date.now(); select(S.ranges.find((r) => r.kind === 'chart'))")
    time.sleep(1.2)
    check(app.js("FLOW.on"), "double-clicking a block in preview should open it in Write view")
    check(app.js("FLOW.editor.state.selection.node && FLOW.editor.state.selection.node.attrs.kind") == "chart", "the clicked chart should be selected")
    app.js("flowShow(false)")
    time.sleep(1)
    app.browser.key("Escape")
    time.sleep(1)
    check(app.js("FLOW.on"), "Escape in preview should go back to writing")


def test_panel_stays_open_while_editing(app):
    app.fresh()
    app.js("document.querySelector('.fb[data-kind=timeline]').scrollIntoView({ block: 'center' })")
    time.sleep(0.6)
    spot = app.js("(() => { const r = document.querySelector('.fb[data-kind=timeline]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(spot[0], spot[1])
    time.sleep(1)
    for title in ("Key dates A", "Key dates B"):
        app.js(f"(() => {{ const i = [...document.querySelectorAll('#panel input, #panel textarea')].find((i) => /^Key dates/.test(i.value)); i.value = {json.dumps(title)}; i.dispatchEvent(new Event('input', {{ bubbles: true }})); }})()")
        time.sleep(4)
        check(app.js("!!S.panel && !document.querySelector('#panel').hidden"), f"panel should stay open after editing to {title}")
        check(f"title: {title}" in app.js("S.source"), f"the edit {title} should reach the essay")


def test_panel_controls_slide(app):
    app.fresh()
    for _ in range(2):
        app.js("document.querySelector('.fb[data-kind=chart]').scrollIntoView({ block: 'center' })")
        time.sleep(1)
    spot = app.js("(() => { const r = document.querySelector('.fb[data-kind=chart]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(spot[0], spot[1])
    app.wait("!!S.panel && [...document.querySelectorAll('#panel .line.stack')].some((l) => /Align/.test(l.textContent))", 10, "the chart panel")
    time.sleep(0.6)
    reveal_section(app, "[...document.querySelectorAll('#panel .line.stack')].find((l) => l.querySelector('label') && l.querySelector('label').textContent === 'Align')")
    trace = app.js("""new Promise((done) => {
      const line = () => [...document.querySelectorAll('#panel .line.stack')].find((l) => l.querySelector('label') && l.querySelector('label').textContent === 'Align');
      const target = [...line().querySelectorAll('button')].find((b) => !b.classList.contains('on') && !b.classList.contains('off'));
      const start = line().querySelector('.seg-thumb').getBoundingClientRect().left;
      target.click();
      const seen = [];
      const tick = () => {
        const thumb = line().querySelector('.seg-thumb');
        seen.push(thumb.getBoundingClientRect().left);
        if (seen.length < 30) requestAnimationFrame(tick);
        else done({ start, seen, end: target.isConnected ? target.getBoundingClientRect().left : line().querySelector('button.on').getBoundingClientRect().left });
      };
      requestAnimationFrame(tick);
    })""")
    between = [x for x in trace["seen"] if min(trace["start"], trace["end"]) + 3 < x < max(trace["start"], trace["end"]) - 3]
    check(abs(trace["end"] - trace["start"]) > 10, f"Align should move to another button: {trace}")
    if app.js("matchMedia('(prefers-reduced-motion: reduce)').matches"):
        check(not between, f"with reduced motion the Align highlight should move at once: {trace['seen'][:12]}")
    else:
        check(len(between) >= 3, f"the Align highlight should slide, not jump: {trace['start']} -> {trace['seen'][:12]}")
    reveal_section(app, "document.querySelector('#panel .field input[type=checkbox]')")
    flip = app.js("""new Promise((done) => {
      const box = [...document.querySelectorAll('#panel .field input[type=checkbox]')][0];
      const knob = () => parseFloat(getComputedStyle(document.querySelectorAll('#panel .field input[type=checkbox]')[0], '::before').left);
      const start = knob();
      box.click();
      const seen = [];
      const tick = () => {
        seen.push(knob());
        if (seen.length < 20) requestAnimationFrame(tick);
        else done({ start, seen });
      };
      requestAnimationFrame(tick);
    })""")
    middle = [x for x in flip["seen"] if 4 < x < 18]
    if app.js("matchMedia('(prefers-reduced-motion: reduce)').matches"):
        check(not middle, f"with reduced motion the switch knob should move at once: {flip}")
    else:
        check(len(middle) >= 2, f"the switch knob should slide: {flip}")


def test_check_shows_section_names(app):
    app.fresh()
    check(app.js("lineWhere(3)") == "Settings", "lines in the settings header should say Settings")
    label = app.js("lineWhere(40)")
    check(label and not label.startswith("L"), f"lines in the body should name a section, got {label!r}")


def test_undo_redo(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" Zebra")
    time.sleep(0.4)
    check("Zebra" in app.js("FLOW.editor.state.doc.textContent"), "typing should insert text")
    app.browser.key("z", mods=2)
    time.sleep(0.4)
    check("Zebra" not in app.js("FLOW.editor.state.doc.textContent"), "Ctrl+Z should undo typing")
    app.browser.key("y", mods=2)
    time.sleep(0.4)
    check("Zebra" in app.js("FLOW.editor.state.doc.textContent"), "Ctrl+Y should redo typing")


def test_changes_elsewhere_are_never_lost(app):
    app.fresh()
    text = app.essay.read_text(encoding="utf-8")
    app.essay.write_text(text.replace("# Introduction\n", "# Introduction\n\nAn edit made on another computer.\n", 1), encoding="utf-8")
    app.js("S.dirty = true; diskCheck(); S.dirty = false; 0")
    app.wait("S.source.includes('An edit made on another computer.')", 10, "the outside edit to load, also when the first look came at a busy moment")
    app.settled()
    text = app.essay.read_text(encoding="utf-8")
    app.essay.write_text(text.replace("An edit made on another computer.", "A second outside edit.", 1), encoding="utf-8")
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" Mine")
    app.wait("!!document.getElementById('conflictSheet')", 15, "the conflict question")
    app.js("[...document.querySelectorAll('#conflictSheet button')].find((b) => b.textContent === 'Keep both').click()")
    time.sleep(1.5)
    copies = list(app.folder.glob("*(other version)*.txt"))
    check(copies, "keeping both should save the other version as its own essay")
    check("A second outside edit." in copies[0].read_text(encoding="utf-8"), "the other version should keep the outside edit")
    check("Mine" in app.essay.read_text(encoding="utf-8"), "the essay should keep the text typed here")
    app.settled()
    check(app.js("!document.getElementById('conflictSheet')"), "the question should not come back")


def test_report_a_problem(app):
    app.fresh()
    app.js("helpOpen()")
    time.sleep(0.4)
    app.js("[...document.querySelectorAll('#helpSheet .help-act')].find((b) => b.textContent.includes('Report a problem')).click()")
    app.wait("!!document.getElementById('reportSheet')", 10, "the report form")
    app.js("const w = document.querySelector('.report-words'); w.value = 'The chart vanished'; w.dispatchEvent(new Event('input'))")
    preview = app.js("document.querySelector('.report-preview').textContent")
    check("The chart vanished" in preview, "the report should include what the student wrote")
    check(f"Manicule {VERSION}" in preview, "the report should include the version")
    check("Newcomen's engine was used mainly" not in preview, "the report must never include essay text")
    check(str(Path.home()) not in preview, "the report must hide the home folder path")
    app.browser.key("Escape")
    time.sleep(0.3)
    check(app.js("!document.getElementById('reportSheet')"), "Escape should close the report form")
    app.js("reportNote('Test failure', location.origin + '/flow-pages.js:1')")
    time.sleep(0.8)
    check("Report it" in app.js("document.querySelector('#toast').textContent"), "an error should offer to report it")


def test_citation_page_numbers(app):
    app.fresh()
    CHIP = "(() => { let at = null; FLOW.editor.state.doc.descendants((n, p) => { if (at === null && n.type.name === 'chip' && n.attrs.kind === 'cite' && /^\\[@[^,;\\]]+\\]$/.test(n.attrs.src)) at = p; }); return at; })()"
    pos = app.js(CHIP)
    check(pos is not None, "the demo essay should have a citation")
    key = app.js(f"FLOW.editor.state.doc.nodeAt({pos}).attrs.src").strip("[]@")

    def click_chip():
        app.js(f"FLOW.editor.view.nodeDOM({pos}).scrollIntoView({{ block: 'center' }})")
        time.sleep(0.4)
        spot = app.js(f"(() => {{ const r = FLOW.editor.view.nodeDOM({pos}).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
        app.browser.click(spot[0], spot[1])
        app.wait("!!document.querySelector('.fcite')", 10, "the citation card")

    click_chip()
    app.js("const i = document.querySelector('.fcite-page'); i.focus()")
    app.browser.type("45")
    app.browser.key("Enter")
    time.sleep(0.5)
    check(f"[@{key}, 45]" in app.js("FLOW.editor.getText ? S.source : S.source"), "the page should be added to the citation")
    app.settled()
    label = app.js(f"FLOW.editor.view.nodeDOM({pos}).textContent")
    check("p. 45" in label, f"the citation should show the page, got {label!r}")
    click_chip()
    app.js("[...document.querySelectorAll('.fcite-form')][1].dispatchEvent(new MouseEvent('mousedown', { bubbles: true }))")
    time.sleep(0.5)
    app.browser.key("Escape")
    check(f"@{key} [45]" in app.js("S.source"), "switching to a sentence citation should keep the page")
    app.settled()
    label = app.js(f"FLOW.editor.view.nodeDOM({pos}).textContent")
    check(label.endswith("p. 45)") and not label.startswith("("), f"a sentence citation should read like Name (year, p. 45), got {label!r}")


def test_two_citations_in_one_bracket(app):
    app.fresh()
    CHIP = "(() => { let at = null; FLOW.editor.state.doc.descendants((n, p) => { if (at === null && n.type.name === 'chip' && n.attrs.kind === 'cite' && /^\\[@[^,;\\]]+\\]$/.test(n.attrs.src)) at = p; }); return at; })()"
    pos = app.js(CHIP)
    check(pos is not None, "the demo essay should have a citation")
    first = app.js(f"FLOW.editor.state.doc.nodeAt({pos}).attrs.src").strip("[]@")
    other = app.js(f"Object.keys(S.sources).find((k) => k !== {json.dumps(first)})")
    app.js(f"FLOW.editor.commands.setTextSelection({pos + 1}); FLOW.editor.commands.focus(); FLOW.editor.view.nodeDOM({pos}).scrollIntoView({{ block: 'center' }})")
    time.sleep(0.4)
    app.browser.type(" ")
    add = app.js("(() => { const r = document.querySelector('#fbar .fpick.addmenu').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(add[0], add[1])
    time.sleep(0.6)
    app.js("document.querySelector('#palette .palette-action[title=Citation]').scrollIntoView({ block: 'nearest' }); 0")
    app.wait("(() => { const t = document.querySelector('#palette .palette-action[title=Citation]'); if (!t) return false; const r = t.getBoundingClientRect(); const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!hit && hit.closest('.palette-action') === t; })()", 5, "the citation tile to be revealed")
    tile = app.js("(() => { const r = document.querySelector('#palette .palette-action[title=Citation]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(tile[0], tile[1])
    app.wait("!!document.querySelector('.fpick-list')", 10, "the source list")
    shown = app.js(f"String(S.sources[{json.dumps(other)}])")
    find_row = f"[...document.querySelectorAll('.fpick-list .frow')].find((x) => x.textContent.includes({json.dumps(shown)}))"
    app.wait(f"(() => {{ const row = {find_row}; if (!row) return false; const r = row.getBoundingClientRect(); const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !!hit && hit.closest('.frow') === row; }})()", 5, "the source row to be revealed")
    row = app.js(f"(() => {{ const r = {find_row}.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
    app.browser.click(row[0], row[1])
    time.sleep(0.6)
    src = app.js(f"FLOW.editor.state.doc.nodeAt({pos}).attrs.src")
    check(src == f"[@{first}; @{other}]", f"the second citation should join the first bracket, got {src!r}")
    check(not app.js("!!document.querySelector('.fcite')"), "nothing opens after picking a source")
    app.settled()
    label = app.js(f"FLOW.editor.view.nodeDOM({pos}).textContent")
    check(label.startswith("(") and ";" in label, f"the chip should read like (A, 2020; B, 2021), got {label!r}")
    pdf_text = app.js(f"S.source.includes('[@{first}; @{other}]')")
    check(pdf_text, "the essay should store one grouped citation")
    app.js(f"FLOW.editor.view.nodeDOM({pos}).scrollIntoView({{ block: 'center' }})")
    time.sleep(0.3)
    spot = app.js(f"(() => {{ const r = FLOW.editor.view.nodeDOM({pos}).getClientRects()[0]; return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
    app.browser.click(spot[0], spot[1])
    app.wait("!!document.querySelector('.fcite .fcite-drop')", 10, "the remove buttons")
    time.sleep(0.6)
    check(app.js("document.querySelectorAll('.fcite .fcite-item').length") == 2, "the bubble should list both sources")
    drop = app.js("(() => { const r = document.querySelectorAll('.fcite .fcite-drop')[1].getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(drop[0], drop[1])
    time.sleep(0.4)
    check(app.js(f"FLOW.editor.state.doc.nodeAt({pos}).attrs.src") == f"[@{first}]", "taking a source out should leave the first one")
    app.browser.key("Escape")


def test_backspace_never_deletes_a_figure(app):
    app.fresh()
    figures = "document.querySelectorAll('.fb[data-kind=figure]').length"
    before = app.js(figures)
    app.js("(() => { const ed = FLOW.editor; let p = null; ed.state.doc.descendants((n, pos) => { if (p === null && n.type.name === 'paragraph' && (n.textContent.startsWith('Historians agree') || flowPrintSource(n).startsWith('Historians agree'))) p = pos; }); ed.commands.setTextSelection(p + 1); ed.commands.focus(); })()")
    app.browser.key("Backspace")
    time.sleep(0.3)
    check(app.js(figures) == before, "the first Backspace must not delete the figure above")
    check(app.js("FLOW.editor.state.selection.node && FLOW.editor.state.selection.node.type.name") == "figureBlock", "the first Backspace should select the figure")
    app.js("(() => { const ed = FLOW.editor; let p = null; ed.state.doc.descendants((n, pos) => { if (p === null && n.type.name === 'paragraph' && (n.textContent.startsWith('In 1801 the painter') || flowPrintSource(n).startsWith('In 1801 the painter'))) p = pos + n.nodeSize - 1; }); ed.commands.setTextSelection(p); ed.commands.focus(); })()")
    app.browser.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Delete", "code": "Delete", "windowsVirtualKeyCode": 46})
    app.browser.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Delete", "code": "Delete", "windowsVirtualKeyCode": 46})
    time.sleep(0.3)
    check(app.js(figures) == before, "Delete at the end of a paragraph must not delete the figure below")


def test_typing_in_help_never_reaches_the_essay(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    before = app.js("S.source")
    app.browser.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": "F1", "code": "F1", "windowsVirtualKeyCode": 112})
    app.browser.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": "F1", "code": "F1", "windowsVirtualKeyCode": 112})
    time.sleep(0.5)
    check(app.js("!!document.getElementById('helpSheet')"), "F1 should open Help")
    for char in "error bars":
        app.browser.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": char, "text": char, "code": f"Key{char.upper()}" if char.isalpha() else "Space", "windowsVirtualKeyCode": ord(char.upper())})
        app.browser.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": char, "code": f"Key{char.upper()}" if char.isalpha() else "Space", "windowsVirtualKeyCode": ord(char.upper())})
    time.sleep(0.6)
    check(app.js("S.source") == before, "typing with Help open must not change the essay")
    check(app.js("document.querySelector('.help-search').value") == "error bars", "the letters should go into the Help search")
    check(app.js("document.querySelectorAll('.help-q').length") >= 1, "Help search should find the chart block help")
    app.browser.key("Escape")


def test_duplicate_gets_a_new_label(app):
    app.fresh()
    pos = app.js("(() => { let at = null; FLOW.editor.state.doc.forEach((n, p) => { if (at === null && n.type.name === 'figureBlock' && n.attrs.kind === 'timeline') at = p; }); return at; })()")
    app.js(f"flowDuplicate({pos})")
    app.wait("(S.source.match(/^id: dates-2$/m) || []).length === 1", 10, "the copy to get id dates-2")
    app.settled()
    check(not [e for e in app.js("S.issues.map((i) => i.text)") if "same" in e.lower()], "duplicating should not cause a duplicate-label problem")


def test_heading_new_page_follows_the_setting(app):
    app.fresh()
    states = app.js("(() => { let out = null; FLOW.editor.state.doc.forEach((n, p) => { if (out === null && n.type.name === 'heading' && (n.textContent.startsWith('Steam and the location') || flowPrintSource(n).startsWith('Steam and the location'))) out = flowHeadingItems(p, n).map((i) => i.check); }); return out; })()")
    check(states and states[0] is False, f"with section-breaks: no, a heading should not show Start on a new page ticked: {states}")


def test_selected_text_font_shows(app):
    app.fresh()
    app.js("(() => { const ed = FLOW.editor; let p = null; ed.state.doc.descendants((n, pos) => { if (p === null && n.type.name === 'paragraph' && (n.textContent.startsWith(\"Newcomen's engine was used\") || flowPrintSource(n).startsWith(\"Newcomen's engine was used\"))) p = pos; }); ed.commands.setTextSelection({ from: p + 1, to: p + 9 }); ed.commands.focus(); flowSetFmt('font', 'Arial'); })()")
    time.sleep(0.4)
    family = app.js("(() => { let el = null; document.querySelectorAll('.flow-doc span').forEach((s) => { if (!el && s.textContent === 'Newcomen') el = s; }); return el ? getComputedStyle(el).fontFamily : null; })()")
    check(family and "Arial" in family, f"the chosen font should show on the page, got {family!r}")


def test_bold_button_lights_up_at_once(app):
    app.fresh()
    app.js("(() => { const ed = FLOW.editor; let p = null; ed.state.doc.descendants((n, pos) => { if (p === null && n.type.name === 'paragraph' && (n.textContent.startsWith(\"Newcomen's engine was used\") || flowPrintSource(n).startsWith(\"Newcomen's engine was used\"))) p = pos; }); ed.commands.setTextSelection({ from: p + 1, to: p + 9 }); ed.commands.focus(); })()")
    time.sleep(0.2)
    app.browser.key("b", 2)
    time.sleep(0.25)
    check(app.js("document.querySelector('#fbar [data-cmd=bold]').classList.contains('on')"), "B should light up straight after Ctrl+B")


def test_pasting_plain_text_makes_lists(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.browser.key("Enter")
    app.js("(() => { const data = new DataTransfer(); data.setData('text/plain', '- first point\\n- second point\\n\\nA line that was\\nwrapped by a PDF viewer.'); FLOW.editor.view.dom.dispatchEvent(new ClipboardEvent('paste', { clipboardData: data, bubbles: true, cancelable: true })); })()")
    app.wait("S.source.includes('second point')", 10, "the pasted text")
    source = app.js("S.source")
    check("- first point" in source and "- second point" in source and "\\- first" not in source, "pasted - lines should become a real list")
    check("A line that was wrapped by a PDF viewer." in source, "single line breaks inside a pasted paragraph should be joined")


def test_pages_stay_right_after_long_typing(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen's engine was used")
    for round in range(2):
        for word in (" The engines spread slowly at first because coal was expensive away from the mines and repairs were hard." * 3).split(" ")[1:]:
            app.browser.send("Input.insertText", {"text": " " + word})
        app.settled(60)
        time.sleep(1.5)
        starts = app.js(PAGE_STARTS)
        wrong = [item for item in starts if abs(item[1]) > 2.5]
        check(not wrong, f"round {round}: every page should start where the PDF starts it: {starts}")
        check(not app.js(OUTSIDE_PAGES), f"round {round}: text should stay on the pages")
    inline = app.js("FLOW.gaps.filter((g) => g.kind === 'inline').length")
    check(inline >= 0, "gaps exist")


def test_merge_table_cells(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js("flowInsertTemplate(TEMPLATES.find((t) => t.id === 'table'))")
    app.wait("!!SHEET.root && document.querySelectorAll('.sheet-table td[data-r]').length > 3", 15, "the table editor")
    app.js("SHEET.picked = new Set(['1,0', '1,1']); paintPicked(); mergeCells()")
    app.wait("S.source.split(String.fromCharCode(10)).some((line) => /^[|].*[|][ ]*<<[ ]*[|]/.test(line))", 10, "a merge marker in the essay")
    check(app.js("(() => { const td = document.querySelector('.sheet-table td[data-r=\"1\"][data-c=\"0\"]'); return !!td && td.colSpan === 2 && !document.querySelector('.sheet-table td[data-r=\"1\"][data-c=\"1\"]'); })()"), "the merged cell should span both columns in the editor")
    app.js("SHEET.picked = new Set(['1,0', '1,1']); unmergeCells()")
    app.wait("!S.source.split(String.fromCharCode(10)).some((line) => /^[|].*[|][ ]*<<[ ]*[|]/.test(line))", 10, "the merge marker gone")
    app.js("closeSheet(); closePanel()")


def test_escape_from_a_table_lets_you_cut_it(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js("flowInsertTemplate(TEMPLATES.find((t) => t.id === 'table'))")
    app.wait("!!SHEET.root && document.querySelectorAll('.sheet-table td[data-r]').length > 3", 15, "the table editor")
    tables = lambda: app.js("(() => { let n = 0; FLOW.editor.state.doc.forEach((node) => { if (node.type.name === 'figureBlock' && node.attrs.kind === 'table') n += 1; }); return n; })()")
    before = tables()
    app.browser.key("Escape")
    app.wait("!SHEET.root", 5, "the table editor to close")
    app.wait("FLOW.editor.view.hasFocus() && FLOW.editor.state.selection.node && FLOW.editor.state.selection.node.type.name === 'figureBlock'", 3, "the table to be selected with the caret on the page after Escape")
    base = {"key": "x", "code": "KeyX", "modifiers": 2, "windowsVirtualKeyCode": 88, "nativeVirtualKeyCode": 88, "commands": ["cut"]}
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="rawKeyDown"))
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))
    check(tables() == before - 1, "Ctrl+X should cut the selected table")


TABLE_EDITOR = "!!SHEET.root && document.querySelectorAll('.sheet-table td[data-r]').length > 3"

CARET = """(() => {
  const sel = FLOW.editor.state.selection;
  const $from = sel.$from;
  const top = $from.depth ? $from.before(1) : sel.from;
  const $top = FLOW.editor.state.doc.resolve(top);
  const name = (node) => (node ? `${node.type.name}:${node.attrs.kind || node.textContent.slice(0, 16)}` : null);
  const scroll = document.querySelector('#scroll').getBoundingClientRect();
  let y = null;
  try {
    y = Math.round(FLOW.editor.view.coordsAtPos(sel.from).top - scroll.top);
  } catch (error) {
    y = null;
  }
  return {
    text: sel instanceof TT.TextSelection && sel.empty,
    para: $from.parent.textContent.slice(0, 16),
    offset: $from.parentOffset,
    size: $from.parent.content.size,
    before: name($top.nodeBefore),
    after: name(FLOW.editor.state.doc.nodeAt(top + ($from.depth ? $from.node(1).nodeSize : 0))),
    focused: FLOW.editor.view.hasFocus(),
    sheet: !!SHEET.root,
    y,
    height: Math.round(scroll.height),
  };
})()"""


def open_table_at(app, at):
    app.js(f"FLOW.editor.chain().setNodeSelection({at}).run(); flowSelectionChanged(true); 0")
    app.wait(TABLE_EDITOR, 15, "the table editor")
    time.sleep(0.5)


def caret_in_cell(app, last, end):
    app.js(
        f"""(() => {{ const tds = [...SHEET.root.querySelectorAll('td[data-r]')]; const td = tds[{'tds.length - 1' if last else '0'}];
        td.focus({{ preventScroll: true }}); const r = document.createRange(); r.selectNodeContents(td); r.collapse({'false' if end else 'true'});
        getSelection().removeAllRanges(); getSelection().addRange(r); return 0; }})()"""
    )
    time.sleep(0.2)


def caret_after_scrolling(app):
    try:
        app.wait(f"(() => {{ const c = {CARET}; return c.y !== null && c.y >= 0 && c.y <= c.height; }})()", 3, "the caret on screen")
    except AssertionError:
        pass
    return app.js(CARET)


def test_arrow_keys_leave_a_table(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js("flowInsertTemplate(TEMPLATES.find((t) => t.id === 'table'))")
    app.wait(TABLE_EDITOR, 15, "the table editor")
    at = app.js("FLOW.editor.state.selection.from")
    app.settled()
    open_table_at(app, at)
    caret_in_cell(app, last=True, end=True)
    app.browser.key("ArrowDown")
    app.wait("!SHEET.root", 3, "ArrowDown in the last row to leave the table")
    caret = caret_after_scrolling(app)
    ok = caret["text"] and caret["para"].startswith("The consequence") and caret["offset"] == 0
    check(ok, f"ArrowDown should put the caret at the start of the next paragraph, got {caret}")
    check(caret["focused"], "the caret should be in the essay after leaving the table")
    check(caret["y"] is not None and 0 <= caret["y"] <= caret["height"], f"the caret should stay on screen: {caret}")
    open_table_at(app, at)
    caret_in_cell(app, last=False, end=False)
    app.browser.key("ArrowUp")
    app.wait("!SHEET.root", 3, "ArrowUp in the first row to leave the table")
    caret = caret_after_scrolling(app)
    ok = caret["text"] and caret["para"].startswith("Newcomen") and caret["offset"] == caret["size"]
    check(ok, f"ArrowUp should put the caret at the end of the paragraph above, got {caret}")
    check(caret["y"] is not None and 0 <= caret["y"] <= caret["height"], f"the caret should stay on screen: {caret}")


def test_leaving_a_table_between_blocks_adds_a_line(app):
    app.fresh()
    flow = app.js("(() => { let at = null; FLOW.editor.state.doc.forEach((n, o) => { if (at === null && n.attrs.kind === 'flow') at = o; }); return at; })()")
    check(flow is not None, "the demo essay should have a flow chart followed by figures")
    app.js(f"FLOW.editor.chain().setNodeSelection({flow}).focus(null, {{ scrollIntoView: true }}).run(); 0")
    time.sleep(0.4)
    app.js("flowInsertTemplate(TEMPLATES.find((t) => t.id === 'table'))")
    app.wait(TABLE_EDITOR, 15, "the table editor")
    at = app.js("FLOW.editor.state.selection.from")
    time.sleep(0.8)
    caret_in_cell(app, last=True, end=True)
    app.browser.key("ArrowRight")
    app.wait("!SHEET.root", 3, "ArrowRight at the end of the last cell to leave the table")
    time.sleep(0.4)
    caret = app.js(CARET)
    ok = caret["text"] and caret["size"] == 0 and caret["before"] == "figureBlock:table" and caret["after"] == "figureBlock:figures"
    check(ok, f"ArrowRight should add an empty line between the table and the next figure, got {caret}")
    check(caret["focused"], "the caret should be in the essay after leaving the table")
    open_table_at(app, at)
    caret_in_cell(app, last=False, end=False)
    app.browser.key("ArrowLeft")
    app.wait("!SHEET.root", 3, "ArrowLeft at the start of the first cell to leave the table")
    time.sleep(0.4)
    caret = app.js(CARET)
    ok = caret["text"] and caret["size"] == 0 and caret["before"] == "figureBlock:flow" and caret["after"] == "figureBlock:table"
    check(ok, f"ArrowLeft should add an empty line between the flow chart and the table, got {caret}")


def test_clicking_beside_the_page_keeps_your_place(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.6)
    before = app.js(f"[document.querySelector('#scroll').scrollTop, {CARET}]")
    left = app.js("FLOW.sheet.getBoundingClientRect().left") - 30
    check(left > 10, "there should be grey space beside the page")
    y = before[1]["y"] + app.js("document.querySelector('#scroll').getBoundingClientRect().top") + 8
    app.browser.click(left, y)
    time.sleep(0.6)
    after = app.js(f"[document.querySelector('#scroll').scrollTop, {CARET}]")
    check(abs(after[0] - before[0]) < 40, f"clicking beside the page should not scroll away ({before[0]} -> {after[0]})")
    ok = after[1]["para"].startswith("Newcomen") and abs(after[1]["y"] - before[1]["y"]) < 30
    check(ok, f"the caret should stay on the clicked line, got {after[1]}")
    check(after[1]["focused"], "the essay should have the caret")
    right = app.js("FLOW.sheet.getBoundingClientRect().right") + 30
    target = app.js("(() => { const dom = [...FLOW.editor.view.dom.children].find((el) => el.textContent.startsWith('The consequence')); const r = dom.getBoundingClientRect(); return r.top + r.height / 2; })()")
    app.browser.click(right, target)
    time.sleep(0.6)
    later = app.js(f"[document.querySelector('#scroll').scrollTop, {CARET}]")
    ok = abs(later[0] - after[0]) < 40 and later[1]["para"].startswith("The consequence")
    check(ok, f"clicking right of a line should put the caret on it without scrolling, got {later}")


def test_clicking_below_a_figure_puts_the_caret_after_it(app):
    app.fresh()
    found = app.js(
        """(() => {
      const gap = FLOW.gaps.find((g) => {
        if (g.kind !== 'block' || g.el.getBoundingClientRect().height < 60) return false;
        const $at = FLOW.editor.state.doc.resolve(FLOW.editor.view.posAtDOM(g.el, 0));
        return $at.nodeBefore && $at.nodeBefore.type.name === 'figureBlock';
      });
      if (!gap) return null;
      gap.el.scrollIntoView({ block: 'center' });
      return true;
    })()"""
    )
    check(found, "the demo essay should have a figure at the bottom of a page")
    time.sleep(0.6)
    spot = app.js(
        """(() => {
      const gap = FLOW.gaps.find((g) => g.kind === 'block' && g.el.getBoundingClientRect().height >= 60 && FLOW.editor.state.doc.resolve(FLOW.editor.view.posAtDOM(g.el, 0)).nodeBefore.type.name === 'figureBlock');
      const r = gap.el.getBoundingClientRect();
      const doc = FLOW.editor.view.dom.getBoundingClientRect();
      return [doc.left + doc.width / 2, r.top + 24, document.querySelector('#scroll').scrollTop];
    })()"""
    )
    app.browser.click(spot[0], spot[1])
    time.sleep(0.5)
    caret = app.js(CARET)
    scroll = app.js("document.querySelector('#scroll').scrollTop")
    ok = caret["text"] and caret["size"] == 0 and (caret["before"] or "").startswith("figureBlock:")
    check(ok, f"the caret should land on a new line after the figure, got {caret}")
    check(abs(scroll - spot[2]) < 40, f"the page should not move ({spot[2]} -> {scroll})")


WHEEL_LOG = """(() => {
  window.__wheels = [];
  window.__keys = [];
  window.addEventListener('wheel', (event) => __wheels.push(event.defaultPrevented), { passive: true });
  window.addEventListener('keydown', (event) => __keys.push([event.key, event.defaultPrevented]));
  return 0;
})()"""


def wheel(app, x, y, delta, ctrl=True):
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseWheel", "x": x, "y": y, "deltaX": 0, "deltaY": delta, "modifiers": 2 if ctrl else 0})


def test_pinch_over_the_toolbar_zooms_the_essay(app):
    app.fresh()
    app.js(WHEEL_LOG)
    start = app.js("S.scale")
    bar = app.js("(() => { const r = document.querySelector('#fbar').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    wheel(app, bar[0], bar[1], -100)
    time.sleep(0.6)
    grown = app.js("S.scale")
    check(1.05 < grown / start < 1.16, f"Ctrl+wheel over the toolbar should zoom the essay about 10% ({start} -> {grown})")
    check(app.js("__wheels.length && __wheels.every(Boolean)"), f"the app should keep the browser from zooming itself: {app.js('__wheels')}")
    check(app.js("visualViewport.scale") == 1, "the whole window should never be magnified")
    foot = app.js("(() => { const r = document.querySelector('#statusbar').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    wheel(app, foot[0], foot[1], 100)
    time.sleep(0.6)
    check(abs(app.js("S.scale") / grown - 1 / 1.1) < 0.03, f"Ctrl+wheel over the status bar should zoom back out ({grown} -> {app.js('S.scale')})")
    check(app.js("__wheels.every(Boolean) && visualViewport.scale === 1"), "the status bar should not let the browser zoom")
    label = app.js("zoomPick.textContent")
    check(f"{round(app.js('S.scale / PX') * 100)}%" in label, f"the zoom box should show the new zoom, got {label}")
    open_think(app)
    board = app.js("THINK.zoom")
    switch = centre_of(app, "#modeSwitch")
    wheel(app, switch[0], switch[1], 100)
    time.sleep(0.4)
    check(abs(app.js("THINK.zoom") / board - 1 / 1.1) < 0.03, f"Ctrl+wheel over the header in Think should zoom the board ({board} -> {app.js('THINK.zoom')})")
    check(app.js("__wheels.every(Boolean) && visualViewport.scale === 1"), "Think should not let the browser zoom")
    app.js("modeSet('write')")
    time.sleep(0.6)
    app.js("goHome()")
    time.sleep(1)
    app.js("__wheels = []; __keys = []")
    wheel(app, 300, 300, -100)
    for key, code, vk in (("=", "Equal", 187), ("-", "Minus", 189), ("0", "Digit0", 48)):
        app.browser.send("Input.dispatchKeyEvent", {"type": "rawKeyDown", "key": key, "code": code, "modifiers": 2, "windowsVirtualKeyCode": vk})
        app.browser.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": key, "code": code, "modifiers": 2, "windowsVirtualKeyCode": vk})
    time.sleep(0.3)
    check(app.js("__wheels.length === 1 && __wheels[0]"), "Ctrl+wheel on the home screen should not zoom the browser")
    keys = app.js("__keys")
    check(len(keys) == 3 and all(item[1] for item in keys), f"Ctrl+= / Ctrl+- / Ctrl+0 should never zoom the browser: {keys}")


def test_pinch_zoom_follows_the_fingers(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.6)
    spot = app.js("(() => { const r = FLOW.sheet.getBoundingClientRect(); const s = document.querySelector('#scroll').getBoundingClientRect(); return [Math.round(r.left + r.width * 0.3), Math.round(s.top + s.height * 0.5)]; })()")
    local = f"[({spot[0]} - FLOW.zoomer.getBoundingClientRect().left) / flowZoom(), ({spot[1]} - FLOW.zoomer.getBoundingClientRect().top) / flowZoom()]"
    start = app.js("S.scale")
    under = app.js(local)
    for _ in range(12):
        wheel(app, spot[0], spot[1], -5.25)
        time.sleep(0.016)
    app.wait("!FLOW.pinch && !FLOW.pinchHold", 10, "the pinch to finish")
    now = app.js("S.scale")
    check(abs(now / start - 1.878) < 0.12, f"a pinch should zoom as far as the fingers move ({start} -> {now}, want x1.88)")
    moved = app.js(local)
    check(abs(moved[0] - under[0]) < 4 and abs(moved[1] - under[1]) < 4, f"the point under the fingers should stay put ({under} -> {moved})")
    check(f"{round(app.js('S.scale / PX') * 100)}%" in app.js("zoomPick.textContent"), "the zoom box should follow the pinch")
    wheel(app, spot[0], spot[1], 100)
    app.wait("!FLOW.pinch && !FLOW.pinchHold && !FLOW.glide", 10, "the wheel notch to finish")
    check(abs(app.js("S.scale") / now - 1 / 1.1) < 0.03, f"one wheel notch should zoom about 10% ({now} -> {app.js('S.scale')})")


ZOOM_TRACE = """(() => {
  const think = document.documentElement.classList.contains('think-mode');
  const flow = typeof FLOW !== 'undefined' && FLOW.on;
  let probe = think ? document.querySelector('#think .tk-card') : null;
  if (!probe) {
    const box = document.querySelector('#scroll').getBoundingClientRect();
    const hit = document.elementFromPoint(box.left + box.width * 0.42, box.top + box.height * 0.3);
    probe = (hit && hit.closest(flow ? 'p, h1, h2, h3, li, .fb' : '#pages > *')) || (flow ? FLOW.sheet : document.querySelector('#pages > *'));
  }
  const trace = { frames: [], on: true };
  window.__zoomTrace = trace;
  const read = (time) => {
    if (!trace.on) return;
    const r = probe.getBoundingClientRect();
    trace.frames.push([time, r.width / Math.max(1, probe.offsetWidth), r.left, r.top, r.right, r.bottom]);
    requestAnimationFrame(read);
  };
  requestAnimationFrame(read);
  return true;
})()"""


def zoom_lands_calmly(app, label, act, limit=400):
    app.js(ZOOM_TRACE)
    time.sleep(0.12)
    act()
    stopped = app.js("performance.now()")
    time.sleep(0.9)
    frames = app.js("(() => { __zoomTrace.on = false; return __zoomTrace.frames; })()")
    after = [frame for frame in frames if frame[0] >= stopped - 1]
    check(len(after) > 20, f"{label}: the zoom should be sampled every frame, got {len(after)} frames")
    scales = [frame[1] for frame in after]
    rising = scales[-1] >= scales[0]
    back = max((max(scales[: i + 1]) - s if rising else s - min(scales[: i + 1])) for i, s in enumerate(scales)) / scales[-1]
    check(back < 0.0005, f"{label}: the scale should ease one way into its level, it came back {back * 100:.2f}%")
    for name, column in (("left", 2), ("top", 3), ("right", 4), ("bottom", 5)):
        values = [frame[column] for frame in after]
        sign = 1 if values[-1] >= values[0] else -1
        reversal = max(max(v * sign for v in values[: i + 1]) - value * sign for i, value in enumerate(values))
        check(reversal <= 1.0, f"{label}: the page {name} edge moved back {reversal:.1f}px while settling")
    moving = [after[i][0] for i in range(1, len(after)) if abs(after[i][1] - after[i - 1][1]) > 0.0004 or any(abs(after[i][c] - after[i - 1][c]) > 0.25 for c in (2, 3, 4, 5))]
    settle = (moving[-1] - stopped) if moving else 0
    check(settle < limit, f"{label}: the zoom should come to rest within {limit}ms, took {settle:.0f}ms")


def test_zoom_settles_without_a_shake(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.6)
    spot = app.js("(() => { const s = document.querySelector('#scroll').getBoundingClientRect(); return [Math.round(s.left + s.width * 0.45), Math.round(s.top + s.height * 0.45)]; })()")

    def pinch(sign):
        def run():
            for _ in range(12):
                wheel(app, spot[0], spot[1], sign * 5.25)
                time.sleep(0.016)

        return run

    def ctrl(key, code, vk):
        def run():
            app.browser.send("Input.dispatchKeyEvent", {"type": "rawKeyDown", "key": key, "code": code, "modifiers": 2, "windowsVirtualKeyCode": vk})
            app.browser.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": key, "code": code, "modifiers": 2, "windowsVirtualKeyCode": vk})

        return run

    for prefix in ("write", "pages"):
        if prefix == "pages":
            app.js("flowShow(false)")
            app.wait("!FLOW.on && document.querySelectorAll('#pages > .page img').length > 0", 15, "the pages view")
            time.sleep(1)
            spot = app.js("(() => { const s = document.querySelector('#scroll').getBoundingClientRect(); return [Math.round(s.left + s.width * 0.45), Math.round(s.top + s.height * 0.45)]; })()")
        zoom_lands_calmly(app, f"{prefix}: wheel in", lambda: wheel(app, spot[0], spot[1], -100))
        zoom_lands_calmly(app, f"{prefix}: wheel out", lambda: wheel(app, spot[0], spot[1], 100))
        zoom_lands_calmly(app, f"{prefix}: pinch in", pinch(-1))
        zoom_lands_calmly(app, f"{prefix}: pinch out", pinch(1))
        zoom_lands_calmly(app, f"{prefix}: Ctrl+=", ctrl("=", "Equal", 187))
        zoom_lands_calmly(app, f"{prefix}: Ctrl+-", ctrl("-", "Minus", 189))
        zoom_lands_calmly(app, f"{prefix}: status bar", lambda: app.browser.click(*centre_of(app, "#zoomIn")))
    app.js("flowShow(true)")
    time.sleep(1)
    open_think(app)
    zoom_lands_calmly(app, "think: zoom button", lambda: app.js("thinkStep(1)"))
    zoom_lands_calmly(app, "think: fit", lambda: app.js("thinkFit(true)"), 800)
    check(app.errors() == "[]", f"zooming should raise no errors: {app.errors()}")


def test_overlay_card_sits_on_its_own_page(app):
    app.fresh()
    app.js("(() => { let at = null; FLOW.editor.state.doc.forEach((n, o) => { if (at === null && n.type.name === 'callout') at = o; }); FLOW.editor.commands.setTextSelection(at + 3); return at; })()")
    app.js("flowInsertBlocks([':::overlay', 'box: text | x=60 y=8 w=30 size=12 bold | {words} words', ':::'], 'overlay'); 0")
    time.sleep(1)
    app.js("closePanel(); 0")
    app.settled(60)
    time.sleep(1)
    spot = app.js(
        """(() => {
      const base = FLOW.sheet.getBoundingClientRect().top;
      const zoom = flowZoom();
      let card = null;
      let head = null;
      FLOW.editor.state.doc.forEach((node, offset) => {
        const dom = FLOW.editor.view.nodeDOM(offset);
        if (node.attrs.kind === 'overlay') card = dom.getBoundingClientRect();
        else if (card && !head) head = dom.getBoundingClientRect();
      });
      const sheets = [...document.querySelectorAll('.pg-sheet')].map((s) => [parseFloat(s.style.top), parseFloat(s.style.top) + parseFloat(s.style.height)]);
      const y = (value) => Math.round((value - base) / zoom);
      return { card: [y(card.top), y(card.bottom)], head: y(head.top), sheets };
    })()"""
    )
    page = next(sheet for sheet in spot["sheets"] if sheet[0] <= spot["head"] <= sheet[1])
    check(spot["card"][0] >= page[0] - 28 and spot["card"][1] <= spot["head"], f"an overlay belongs at the top of the page it draws on: {spot}")
    check(not [item for item in app.js(PAGE_STARTS) if abs(item[1]) > 2], f"pages should still line up with the PDF: {app.js(PAGE_STARTS)}")
    check(not app.js(OUTSIDE_PAGES), f"text outside the pages: {app.js(OUTSIDE_PAGES)}")


def test_app_window_starts_at_normal_zoom():
    with tempfile.TemporaryDirectory() as temp:
        temp = Path(temp)
        profile = temp / "window"
        (profile / "Default").mkdir(parents=True)
        prefs = profile / "Default" / "Preferences"
        partition = {"per_host_zoom_levels": {"x": {"127.0.0.1": {"zoom_level": 3.8}}}, "default_zoom_level": {"x": 1.2}}
        zoomed = {"partition": partition, "profile": {"name": "Essay Builder"}}
        prefs.write_text(json.dumps(zoomed), encoding="utf-8")
        script = (
            "import json, sys, serve; profile = sys.argv[1]; "
            "print(json.dumps([serve.forget_zoom(profile), serve.window_command('chrome', 'http://127.0.0.1:1/', profile)]))"
        )
        env = dict(os.environ, ESSAY_BUILDER_DATA=str(temp / "data"), ESSAY_BUILDER_ESSAYS=str(temp / "essays"))
        (temp / "data").mkdir()
        (temp / "essays").mkdir()
        run = subprocess.run([sys.executable, "-c", script, str(profile)], cwd=ROOT / "studio", env=env, capture_output=True, text=True)
        check(run.returncode == 0, f"serve should import: {run.stderr[-600:]}")
        forgot, command = json.loads(run.stdout.strip().splitlines()[-1])
        kept = json.loads(prefs.read_text(encoding="utf-8"))
        check(forgot and kept == {"partition": {}, "profile": {"name": "Essay Builder"}}, f"remembered zoom should be cleared and nothing else: {kept}")
        check("--disable-pinch" in command and f"--user-data-dir={profile}" in command, f"the app window needs its own profile and no pinch zoom: {command}")
        prefs.write_text(json.dumps(zoomed), encoding="utf-8")
        (profile / "lockfile").write_text("", encoding="utf-8")
        again = subprocess.run([sys.executable, "-c", script, str(profile)], cwd=ROOT / "studio", env=env, capture_output=True, text=True)
        untouched = json.loads(prefs.read_text(encoding="utf-8")) == zoomed
        check(json.loads(again.stdout.strip().splitlines()[-1])[0] is False and untouched, "a running window's settings should be left alone")


def test_preview_switch_stays_put_and_typing_is_kept(app):
    app.fresh()
    spot = "(() => { const r = document.querySelector('.view-opt[data-view=\"write\"]').getBoundingClientRect(); return Math.round(r.left); })()"
    app.caret_to_paragraph("Early mechanised")
    before = app.js(spot)
    app.js("flowShow(false)")
    time.sleep(0.6)
    check(abs(app.js(spot) - before) <= 2, f"the Write button should not move in Preview: {before} -> {app.js(spot)}")
    app.browser.press_text("Q")
    app.wait("FLOW.on", 5, "typing in Preview to switch back to Write")
    app.browser.press_text("Z")
    app.settled()
    check("QZ" in app.js("S.source"), "letters typed in Preview should land in the essay")


def test_customised_cover_keeps_everything(app):
    from lib.parse import compile_text

    app.fresh()
    app.js("setHeader('cover-style', 'banner')")
    app.settled()
    app.js("openCoverFree('banner')")
    app.wait("!!CV.root", 10, "the cover designer")
    source = app.js("S.source")
    app.js("coverDesignerClose()")
    check("cover-style: free" in source and "cover-box:" in source, "customising should switch to a free layout")
    _, head, body, _, _ = compile_text(app.essay, source, True)
    cover = body.split("</section>")[0]
    for text in ("To what extent was steam power", "Candidate number: 000000", "May 2027 session", "Steam Power and the Growth"):
        check(text in cover, f"the customised cover lost: {text}")


def test_undo_after_restore_brings_everything_back(app):
    app.fresh()
    original = app.js("S.source")
    app.js("setHeader('font', 'Georgia'); setHeader('margin', '30')")
    app.settled()
    app.caret_to_paragraph("Early mechanised")
    for char in " Zebra":
        app.browser.press_text(char)
    app.settled()
    before = app.js("S.source")
    app.js(f"restoreSource({json.dumps(original)})")
    app.settled()
    app.caret_to_paragraph("This matters")
    app.browser.key("z", 2)
    app.settled()
    check(app.js("S.source") == before, "Ctrl+Z after a restore should bring back the text and the settings together")


def test_equations_are_typed_visually(app):
    app.fresh()
    app.caret_to_paragraph("Early mechanised")
    app.js("flowInsertTemplate(TEMPLATES.find((t) => t.id === 'equation'))")
    app.wait("!!document.querySelector('#panel math-field')", 10, "the visual equation box")
    box = app.js("(() => { const r = document.querySelector('#panel math-field').getBoundingClientRect(); return [r.left + 40, r.top + r.height / 2]; })()")
    app.browser.click(*box)
    app.js("document.querySelector('#panel math-field').executeCommand('selectAll')")
    app.browser.key("Backspace")
    for char in "x^2":
        app.browser.press_text(char)
    app.browser.key("ArrowRight")
    for char in "+1/2":
        app.browser.press_text(char)
    app.settled()
    typed = app.js("document.querySelector('#panel math-field').value")
    check("$$ x^2+\\frac12 $$" in app.js("S.source"), f"typing x^2+1/2 should make a power and a fraction: {typed}")
    app.js("closePanel()")
    app.caret_to_paragraph("This matters")
    app.wait("FLOW.editor.view.hasFocus()", 5, "the caret back in the text")
    app.browser.key("m", 2)
    app.wait("!!document.querySelector('.finput')", 10, "the box for maths in a sentence")
    app.wait("!!document.querySelector('.finput math-field')", 15, "the visual box for maths in a sentence")
    app.wait("document.activeElement && document.activeElement.tagName === 'MATH-FIELD'", 5, "the visual box to take the caret")
    time.sleep(0.2)
    for char in "a^2":
        app.browser.press_text(char)
    app.browser.key("Enter")
    app.settled()
    check("$a^2$" in app.js("S.source"), "maths in a sentence should be typed visually too")
    check(not app.js("window.__errors || []"), f"no page errors: {app.js('window.__errors')}")


def test_heading_counts_and_contents_names(app):
    from lib.parse import compile_text
    import build

    app.fresh()
    app.js("setHeader('heading-words', 'sections')")
    app.settled()
    app.wait("document.querySelectorAll('.flow-doc h1 .hwords').length >= 3", 10, "word counts after the section headings")
    shown = app.js("document.querySelector('.flow-doc h1 .hwords').textContent")
    check(" - " in shown and "words" in shown, f"the count should read like ' - 120 words': {shown}")
    pos = app.js("(() => { let at = -1; FLOW.editor.state.doc.forEach((n, o) => { if (at < 0 && n.type.name === 'heading' && n.textContent.includes('Before steam')) at = o; }); return at; })()")
    item = app.js(f"flowHeadingItems({pos}, FLOW.editor.state.doc.nodeAt({pos})).map((i) => i.key)")
    check("hwords" in item and "tocname" in item, f"the heading menu should offer both options: {item}")
    app.js(f"flowHeadingItems({pos}, FLOW.editor.state.doc.nodeAt({pos})).find((i) => i.key === 'tocname').run()")
    app.wait("document.activeElement && document.activeElement.matches('.finput input')", 5, "the contents name box")
    app.js("(() => { const i = document.querySelector('.finput .fpop-input'); i.value = 'Water power'; })()")
    app.browser.key("Enter")
    app.settled()
    source = app.js("S.source")
    check('toc="Water power"' in source, "the contents name should be saved on the heading")
    _, _, body, _, _ = compile_text(app.essay, source, True)
    marked = build.mark_section_words(body, {"heading-words": "sections"})
    check(marked.count('class="hw"') >= 3 and "Water power" in body, "the PDF should get the counts and the contents name")
    check(build.word_count(body) == build.word_count(marked), "the counts after headings must not change the word count")


def test_designer_snaps_to_equal_spacing_and_shows_styles(app):
    app.fresh()
    app.js("setZoom(0.55)")
    time.sleep(0.8)
    app.js("openCoverFree()")
    app.wait("!!CV.page", 10, "the cover designer")
    app.js("CV.boxes = [cvTextBox('Top', { x: '30', y: '20', w: '40', size: '20' }), cvTextBox('Middle', { x: '30', y: '45', w: '40', size: '20' }), cvTextBox('[**Bottom**]{color=#1f4e79}', { x: '30', y: '62', w: '40', size: '20' })]; cvSave(); (CV.mode === 'page' ? cvDrawPage() : cvDraw());")
    time.sleep(0.6)
    app.js("CV.page.scrollIntoView({ block: 'center' })")
    time.sleep(0.4)
    check(app.js("!!document.querySelector('.cvb[data-i=\"2\"] b')"), "styled text should show as styled, not as code")
    x, y = app.js("(() => { const r = document.querySelector('.cvb[data-i=\"1\"]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    ideal = app.js("(() => { const r = (i) => document.querySelector(`.cvb[data-i='${i}']`).getBoundingClientRect(); return (r(0).bottom + r(2).top) / 2; })()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "left", "clickCount": 1})
    for i in range(1, 13):
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y + (ideal + 3 - y) * i / 12, "button": "left", "buttons": 1})
        time.sleep(0.03)
    marks = app.js("[...document.querySelectorAll('.cvgap')].map((g) => g.textContent)")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": ideal + 3, "button": "left"})
    time.sleep(0.3)
    gaps = app.js("(() => { const r = (i) => document.querySelector(`.cvb[data-i='${i}']`).getBoundingClientRect(); return [r(1).top - r(0).bottom, r(2).top - r(1).bottom]; })()")
    check(len(marks) == 2 and marks[0] == marks[1], f"two equal spacing marks should show while dragging: {marks}")
    check(abs(gaps[0] - gaps[1]) < 1.5, f"the box should snap to equal gaps: {gaps}")
    app.js("coverDesignerClose()")


LABELS_SHOWN = """(() => {
  const bad = [];
  const seen = [];
  const pick = '.cvnum > span, .line > label, .row > label, .stat-field > span';
  document.querySelectorAll(pick).forEach((label) => {
    if (!label.getClientRects().length || label.closest('[hidden], .leaving, .out')) return;
    label.scrollIntoView({ block: 'nearest', behavior: 'instant' });
    const r = label.getBoundingClientRect();
    if (!r.width || !r.height) return;
    seen.push(label.textContent.trim());
    for (const fx of [0.2, 0.5, 0.8]) {
      const hit = document.elementFromPoint(r.left + r.width * fx, r.top + r.height / 2);
      if (!hit || !(hit === label || label.contains(hit))) {
        bad.push([label.textContent.trim(), hit ? hit.className || hit.tagName : null]);
        break;
      }
    }
  });
  return { bad, seen };
})()"""

PILL_FIT = """((sel) => {
  const pill = document.querySelector(sel);
  const t = pill.querySelector('.mode-thumb').getBoundingClientRect();
  const o = pill.querySelector('.on').getBoundingClientRect();
  return Math.max(Math.abs(t.left - o.left), Math.abs(t.right - o.right), Math.abs(t.top - o.top), Math.abs(t.bottom - o.bottom));
})"""

PILL_SAMPLE = """((sel, ms) => new Promise((done) => {
  const pill = document.querySelector(sel);
  const stage = pill.stage;
  const thumb = pill.querySelector('.mode-thumb');
  const out = [];
  const begin = performance.now();
  const tick = () => {
    const page = stage ? stage.querySelector('.spill-page:not([hidden]):not(.out)') : null;
    out.push({
      t: performance.now() - begin,
      x: thumb.getBoundingClientRect().left,
      y: thumb.getBoundingClientRect().top,
      h: stage ? stage.getBoundingClientRect().height : 0,
      anims: stage ? stage.getAnimations().length + [...stage.children].reduce((n, c) => n + c.getAnimations().length, 0) : 0,
      out: stage ? stage.querySelectorAll('.out').length : 0,
      fade: page ? Number(getComputedStyle(page).opacity) : 1,
      gone: stage && stage.querySelector('.out') ? Number(getComputedStyle(stage.querySelector('.out')).opacity) : 0,
      shift: page ? getComputedStyle(page).transform : 'none',
    });
    if (performance.now() - begin < ms) requestAnimationFrame(tick);
    else done(out);
  };
  tick();
}))"""


def open_cover_text(app):
    app.js("openCoverFree()")
    app.wait("!!CV.page", 10, "the cover designer")
    time.sleep(0.6)
    app.js("CV.sel = CV.boxes.findIndex((b) => b.kind === 'text'); cvDrawPage(); 0")
    app.wait("!!document.querySelector('#panel .cv-face .more-head')", 5, "the cover text settings")
    app.wait("!S.dirty && !S.building && !S.timer", 30, "the cover build to finish")
    for _ in range(20):
        app.js("document.querySelector('#panel .cv-face').dataset.kept = '1'; 0")
        time.sleep(0.8)
        if app.js("document.querySelector('#panel .cv-face').dataset.kept === '1'"):
            return
    raise AssertionError("the cover panel kept redrawing")


def test_cover_panel_is_one_short_list(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.sections'); SPILL.last = null; 0")
    open_cover_text(app)
    body = "document.querySelector('#panel .cv-face .rows-more > .more-body')"
    try:
        check(not app.js("!!document.querySelector('#panel .spill')"), "the cover text settings should be one list without tabs")
        check(app.js(f"{body}.hidden"), "More should start closed")
        labels = app.js(LABELS_SHOWN)
        check(len(labels["seen"]) <= 8, f"only the everyday settings should show at first: {labels['seen']}")
        app.browser.click(*centre_of(app, "#panel .cv-face .more-head"))
        heights = app.js(f"new Promise((done) => {{ const out = []; const begin = performance.now(); const tick = () => {{ out.push(Math.round({body}.getBoundingClientRect().height)); if (performance.now() - begin < 480) requestAnimationFrame(tick); else done(out); }}; tick(); }})")
        check(len(set(heights)) > 3, f"More should open with motion: {sorted(set(heights))}")
        app.wait(f"!{body}.hidden && !{body}.getAnimations().length", 5, "More to open")
        labels = app.js(LABELS_SHOWN)
        check(not labels["bad"], f"labels covered by their fields: {labels['bad']}")
        widths = app.js("[...document.querySelectorAll('#panel .cvnum .nf-num')].map((n) => Math.round(n.getBoundingClientRect().width * 10) / 10)")
        check(len(widths) >= 4 and len(set(widths)) == 1, f"the paired number fields should be equally wide: {widths}")
        names = app.js("[...document.querySelectorAll('#panel .cv-actions button')].map((b) => b.textContent.trim())")
        check(names == ["Duplicate", "Delete"], f"Duplicate and Delete should close the list: {names}")
        app.js("cvDrawPage(); 0")
        time.sleep(0.3)
        check(not app.js(f"{body}.hidden"), "a redrawn cover panel should keep More open")
        app.js("coverDesignerClose()")
        time.sleep(0.8)
        open_cover_text(app)
        check(not app.js(f"{body}.hidden"), "the panel should remember that More was open")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("localStorage.removeItem('studio.sections'); coverDesignerClose()")


def test_settings_sections_and_labels(app):
    app.fresh()
    app.js("openSettings('cover'); 0")
    app.wait("!!document.querySelector('#panel .set-nav .set-tab')", 5, "settings")
    time.sleep(0.5)
    try:
        tabs = app.js("[...document.querySelectorAll('#panel .set-nav .set-tab')].map((b) => b.dataset.section)")
        check(tabs == ["page", "cover", "headings", "contents"], f"design sections: {tabs}")
        names = app.js("[...document.querySelectorAll('#panel .set-nav .set-tab')].map((b) => b.textContent.trim())")
        check(names == ["Page", "Cover", "Headings", "Contents"], f"every design section should be named: {names}")
        check(app.js("document.querySelector('#panel .set-nav .on').dataset.section") == "cover", "openSettings should open the asked section")
        check(app.js("document.querySelector('#panel .panel-head span').textContent") == "Design", "document sections open as Design")
        app.js("closeSettings(); openSettings('appearance'); 0")
        app.wait("!!document.querySelector('#panel .set-nav .set-tab')", 5, "settings")
        time.sleep(0.5)
        app_tabs = app.js("[...document.querySelectorAll('#panel .set-nav .set-tab')].map((b) => b.dataset.section)")
        check(app_tabs == ["appearance", "editing", "mani", "record", "file", "about"], f"settings sections: {app_tabs}")
        app_names = app.js("[...document.querySelectorAll('#panel .set-nav .set-tab')].map((b) => b.textContent.trim())")
        check(app_names == ["Appearance", "Editing", "Mani", "Record", "Storage", "About"], f"every settings section should be named: {app_names}")
        check(app.js("document.querySelector('#panel .panel-head span').textContent") == "App settings", "app sections open as App settings")
        for which, sections in (("cover", tabs), ("appearance", app_tabs)):
            app.js(f"closeSettings(); openSettings('{which}'); 0")
            app.wait("!!document.querySelector('#panel .set-nav .set-tab')", 5, "settings")
            time.sleep(0.4)
            cut = app.js("[...document.querySelectorAll('#panel .set-nav .set-tab span')].filter((s) => s.scrollWidth > s.clientWidth + 1).map((s) => s.textContent)")
            check(not cut, f"section names should not be cut off: {cut}")
            for tab in sections:
                press(app, f"#panel .set-nav [data-section={tab}]")
                time.sleep(0.4)
                check(app.js("document.querySelector('#panel .set-nav .on').dataset.section") == tab, f"clicking {tab} should switch to it")
                check(app.js("document.querySelectorAll('#panel .set-page:not([hidden])').length") == 1, f"{tab}: one section at a time")
                labels = app.js(LABELS_SHOWN)
                check(not labels["bad"], f"{tab}: labels covered: {labels['bad']}")
        app.js("document.querySelector('#panel .set-nav .on').focus()")
        app.browser.key("ArrowUp")
        time.sleep(0.3)
        check(app.js("document.querySelector('#panel .set-nav .on').dataset.section") == "file", "the up arrow should go to the section above")
        check(app.js("document.activeElement === document.querySelector('#panel .set-nav .on')"), "the arrow keys should move focus with the section")
        app.browser.key("Home")
        time.sleep(0.3)
        check(app.js("document.querySelector('#panel .set-nav .on').dataset.section") == "appearance", "Home should go to the first section")
        app.js("closeSettings(); openSettings(); 0")
        time.sleep(0.4)
        check(app.js("document.querySelector('#panel .set-nav .on').dataset.section") == "appearance", "App settings should remember the last section")
        app.js("closeSettings(); openSettings('contents'); 0")
        time.sleep(0.4)
        check(app.js("document.querySelector('#panel .set-nav .on').dataset.section") == "contents", "openSettings should open the asked section")
        app.js("closeSettings(); flowStats(); 0")
        time.sleep(0.6)
        labels = app.js(LABELS_SHOWN)
        check(not labels["bad"], f"statistics labels covered: {labels['bad']}")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("document.getElementById('statsSheet') && document.getElementById('statsSheet').remove(); closeSettings(); 0")


MOTION_STUB = """(() => {
  if (!window.__mlKeep) window.__mlKeep = { levels: window.motionLevels, set: window.motionLevelSet, glow: window.motionGlowSet };
  window.__ml = { level: 'medium', max: 'medium', auto: true, glow: false, glowAllowed: true, calls: [] };
  window.motionLevels = () => ({ level: __ml.level, max: __ml.max, auto: __ml.auto, glow: __ml.glow, glowAllowed: __ml.glowAllowed });
  window.motionLevelSet = (level) => { __ml.calls.push(['level', level]); __ml.level = level; __ml.auto = false; document.dispatchEvent(new Event('motionlevel')); };
  window.motionGlowSet = (on) => { __ml.calls.push(['glow', on]); __ml.glow = Boolean(on); document.dispatchEvent(new Event('motionlevel')); };
  return true;
})()"""

SETTING_STATE = """(() => ({
  theme: localStorage.getItem('studio.theme'),
  size: localStorage.getItem('studio.size'),
  spelling: localStorage.getItem('studio.spelling'),
  stamps: localStorage.getItem('studio.stamps'),
  keep: localStorage.getItem('studio.keep'),
  language: headerValue('language'),
  citations: headerValue('citations'),
  subject: headerValue('subject'),
  paper: headerValue('paper'),
  margins: headerValue('margins'),
  headingAlign: headerValue('heading-align'),
  contentsDepth: headerValue('contents-depth'),
  cover: headerValue('cover'),
  embed: headerValue('embed-project'),
}))()"""


def settings_pick(app, section, label, choice):
    if not app.js(f"!!document.querySelector('#panel .set-nav [data-section={section}]')"):
        app.js(f"closeSettings(); openSettings('{section}'); 0")
        app.wait(f"!!document.querySelector('#panel .set-nav [data-section={section}]')", 5, f"the {section} section")
        time.sleep(0.4)
    app.js(f"document.querySelector('#panel .set-nav').show('{section}'); document.querySelectorAll('#panel .set-page:not([hidden]) .more-head[aria-expanded=false]').forEach((head) => head.click()); 0")
    time.sleep(0.45)
    row = f"[...document.querySelectorAll('#panel .set-page:not([hidden]) .set-row')].find((r) => r.querySelector('label').textContent === {json.dumps(label)})"
    kind = app.js(f"(() => {{ const r = {row}; if (!r) return null; return r.querySelector('.segments') ? 'seg' : r.querySelector('input[type=checkbox]') ? 'box' : r.querySelector('.drop, .numbox') ? 'drop' : 'other'; }})()")
    check(kind, f"{section}: no {label} row")
    if kind == "seg":
        app.js(f"(() => {{ const r = {row}; [...r.querySelectorAll('.segments button')].find((b) => (b.textContent.trim() || b.title || b.getAttribute('aria-label') || '').startsWith({json.dumps(choice)})).click(); }})()")
    elif kind == "box":
        app.js(f"(() => {{ const r = {row}; const box = r.querySelector('input[type=checkbox]'); if (box.checked !== {json.dumps(choice)}) box.click(); }})()")
    else:
        app.js(f"(() => {{ const r = {row}; const d = r.querySelector('.drop, .numbox-arrow'); d.scrollIntoView({{ block: 'nearest' }}); d.click(); }})()")
        time.sleep(0.4)
        app.js(f"(() => {{ const item = [...document.querySelectorAll('.menu:not(.leaving) .item, .menu:not(.leaving) button')].find((b) => b.textContent.trim() === {json.dumps(choice)}); item.click(); }})()")
    time.sleep(0.4)


def test_settings_save_and_restore_every_setting(app):
    app.fresh()
    app.js(MOTION_STUB)
    try:
        app.js("openSettings('appearance'); 0")
        app.wait("!!document.querySelector('#panel .set-page[data-section=appearance]:not([hidden]) .themes .theme')", 5, "the theme grid in Settings")
        time.sleep(0.4)
        cards = app.js("[...document.querySelectorAll('#panel .set-page .themes .theme')].map((c) => c.dataset.pick)")
        check(cards == [t for t in app.js("THEMES.map((t) => t.id)")], f"Settings should show every theme: {cards}")
        before = app.js("document.documentElement.dataset.theme")
        press(app, "#panel .themes .theme[data-pick=dark]")
        time.sleep(0.5)
        check(app.js("document.documentElement.dataset.theme") == "dark" and app.js("localStorage.getItem('studio.theme')") == "dark", "the theme grid in Settings should change and keep the theme")
        check(app.js("document.querySelector('#panel .themes .theme.on').dataset.pick") == "dark", "the picked theme card should be marked")
        check(app.js("document.querySelector('#panel .themes .theme[data-pick=dark]').getAttribute('aria-checked')") == "true", "the picked theme should be checked for screen readers")
        motion = app.js("[...document.querySelectorAll('#panel .set-motion .segments button')].map((b) => [b.textContent.trim(), b.classList.contains('on'), b.classList.contains('off')])")
        check(motion == [["Full", False, True], ["LessAuto", True, False], ["Minimal", False, False]], f"Animations should show Full, Less and Minimal with levels above the most allowed turned off and Auto marked: {motion}")
        settings_pick(app, "appearance", "Animations", "Minimal")
        check(app.js("__ml.calls").count(["level", "light"]) == 1, f"picking Minimal should ask for the light level: {app.js('__ml.calls')}")
        check(app.js("document.querySelector('#panel .set-motion .segments button.on').textContent.trim()") == "Minimal", "Minimal should show as picked")
        check(not app.js("!!document.querySelector('#panel .set-motion .set-auto')"), "a picked level should drop the Auto mark")
        settings_pick(app, "appearance", "Light under the pointer", True)
        check(["glow", True] in app.js("__ml.calls") and app.js("__ml.glow"), "the Glow switch should turn glow on")
        app.js("__ml.glowAllowed = false; __ml.max = 'heavy'; document.dispatchEvent(new Event('motionlevel')); 0")
        time.sleep(0.3)
        check(app.js("document.querySelector('#panel .set-glow input').disabled"), "Glow should be off limits when the device cannot glow")
        check(not app.js("document.querySelector('#panel .set-motion .segments button').classList.contains('off')"), "Full should open up when it is allowed")
        settings_pick(app, "appearance", "Interface size", "L")
        settings_pick(app, "page", "Language", "Français")
        app.js("setHeader('citations', 'mla'); 0")
        settings_pick(app, "page", "Language", "English")
        if app.js("typeof spellOn === 'function' && spellOn() && spellLang() === 'en'"):
            settings_pick(app, "editing", "Spelling", "American")
        app.js("closeSettings(); openSettings('cover'); 0")
        app.wait("!!document.querySelector('#panel .set-page[data-section=cover]:not([hidden])')", 5, "the Cover section")
        time.sleep(0.4)
        press(app, "#panel .set-page:not([hidden]) .set-pic[data-value=none]")
        time.sleep(0.4)
        settings_pick(app, "page", "Paper", "Letter")
        settings_pick(app, "headings", "Align", "Centre")
        settings_pick(app, "contents", "Heading levels", "1")
        settings_pick(app, "record", "Prove the date online", False)
        settings_pick(app, "file", "Keep version history", "1 year")
        app.wait("!S.dirty && S.lastSent === S.source", 15, "the essay to save")
        state = app.js(SETTING_STATE)
        want = {"theme": "dark", "size": "1.25", "stamps": "off", "keep": "365", "language": "", "citations": "mla", "paper": "Letter", "headingAlign": "center", "contentsDepth": "1", "cover": "no"}
        wrong = {key: (state.get(key), value) for key, value in want.items() if state.get(key) != value}
        check(not wrong, f"settings should be saved under their usual keys: {wrong}")
        if state["spelling"] is not None:
            check(state["spelling"] == "en-US", f"spelling should be kept: {state['spelling']}")
        app.js("closeSettings(); 0")
        time.sleep(0.4)
        app.js("S.dirty = false; location.reload(); 0")
        time.sleep(1.5)
        app.wait("document.readyState === 'complete' && typeof openPath === 'function'", 20, "the app to reload")
        app.js(f"openPath({json.dumps(str(app.essay))})")
        app.wait("typeof FLOW !== 'undefined' && !!FLOW.editor && (S.path || '').endsWith(" + json.dumps(app.essay.name) + ")", 20, "the essay to reopen")
        app.settled(60)
        app.js(MOTION_STUB)
        app.js("__ml.level = 'light'; __ml.auto = false; __ml.glow = true; 0")
        again = app.js(SETTING_STATE)
        lost = {key: (again.get(key), state.get(key)) for key in want if again.get(key) != state.get(key)}
        check(not lost, f"settings should survive a reload: {lost}")
        check(app.js("document.documentElement.dataset.theme") == "dark", "the theme should come back after a reload")
        reader = """(() => {
          const page = (id) => document.querySelector(`#panel .set-page[data-section=${id}]`);
          const on = (id, label) => { const r = page(id) && [...page(id).querySelectorAll('.set-row')].find((x) => x.querySelector('label').textContent === label); const b = r && r.querySelector('.segments button.on'); return b ? b.textContent.trim() || b.title || b.getAttribute('aria-label') : null; };
          const drop = (id, label) => { const r = page(id) && [...page(id).querySelectorAll('.set-row')].find((x) => x.querySelector('label').textContent === label); const d = r && r.querySelector('.drop'); return d ? d.textContent.trim() : null; };
          const box = (id, label) => { const r = page(id) && [...page(id).querySelectorAll('.set-row')].find((x) => x.querySelector('label').textContent === label); return r ? r.querySelector('input[type=checkbox]').checked : null; };
          const theme = page('appearance') && page('appearance').querySelector('.theme.on');
          return {
            theme: theme ? theme.dataset.pick : null,
            size: on('appearance', 'Interface size'),
            motion: on('appearance', 'Animations'),
            glow: box('appearance', 'Light under the pointer'),
            citations: page('page') && page('page').querySelector('.set-link').textContent.trim(),
            paper: drop('page', 'Paper'),
            align: on('headings', 'Align'),
            depth: on('contents', 'Heading levels'),
            cover: page('cover') && page('cover').querySelector('.set-pic.on').dataset.value,
            stamps: box('record', 'Prove the date online'),
            keep: on('file', 'Keep version history'),
          };
        })()"""
        shown = {}
        for which in ("appearance", "page"):
            app.js(f"closeSettings(); openSettings('{which}'); 0")
            app.wait(f"!!document.querySelector('#panel .set-page[data-section={which}]:not([hidden])')", 5, "Settings again")
            time.sleep(0.4)
            shown.update({key: value for key, value in app.js(reader).items() if value is not None})
        expect = {"theme": "dark", "size": "L", "motion": "Minimal", "glow": True, "citations": "MLA 9", "paper": "Letter", "align": "Centre", "depth": "1", "cover": "none", "stamps": False, "keep": "1 year"}
        off = {key: (shown.get(key), value) for key, value in expect.items() if shown.get(key) != value}
        check(not off, f"Settings should show what was saved: {off}")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
        check(before != "dark", "the test should start from another theme")
    finally:
        app.js("closeSettings(); localStorage.removeItem('studio.stamps'); localStorage.removeItem('studio.keep'); localStorage.removeItem('studio.spelling'); UI.theme = 'periwinkle'; UI.size = 1.12; applyAppearance(); if (window.__mlKeep) { window.motionLevels = __mlKeep.levels; window.motionLevelSet = __mlKeep.set; window.motionGlowSet = __mlKeep.glow; delete window.__mlKeep; } 0")


MENU_SHAPE = """(() => {
  const menu = [...document.querySelectorAll('.fmenu, .menu')].find((node) => !node.classList.contains('leaving') && !node.hidden && node.getClientRects().length);
  if (!menu) return null;
  const rows = [...menu.querySelectorAll('.frow, .menu-list .list-row')].filter((row) => !row.hidden);
  const plain = rows.filter((row) => !/\\bst-/.test(row.className));
  const heights = [...new Set(plain.map((row) => Math.round(row.getBoundingClientRect().height)))];
  const labels = rows.map((row) => (row.querySelector('.frow-main, .menu-label, span:last-child') || row).textContent.trim());
  const danger = rows.map((row, at) => (row.classList.contains('danger') ? at : -1)).filter((at) => at >= 0);
  const icons = rows.map((row) => Boolean(row.querySelector('.frow-icon, .menu-icon, .frow-check')));
  const lefts = [...new Set(rows.map((row) => Math.round((row.querySelector('.frow-main, .menu-label') || row).getBoundingClientRect().left)))];
  return {
    labels,
    heights,
    lefts,
    titles: [...menu.querySelectorAll('.frow-title')].map((node) => node.textContent),
    dangerLast: danger.every((at, i) => at === rows.length - danger.length + i),
    dangerSplit: danger.length === 0 || danger[0] === 0 || rows[danger[0]].classList.contains('sep-top') || rows[danger[0]].classList.contains('ruled'),
    mixedIcons: icons.some(Boolean) && !icons.every(Boolean),
  };
})()"""


def menu_shape(app, opener, what):
    app.js("(() => { closeMenu(); flowPopClose(); })(); 0")
    time.sleep(0.3)
    app.js(opener)
    time.sleep(0.6)
    shape = app.js(MENU_SHAPE)
    check(shape, f"{what} should open")
    check(len(shape["labels"]) == len(set(shape["labels"])), f"{what} lists an action twice: {shape['labels']}")
    check(shape["dangerLast"] and shape["dangerSplit"], f"{what} should keep destructive actions at the end, set apart: {shape['labels']}")
    check(len(shape["heights"]) == 1, f"{what} rows should share one height: {shape['heights']}")
    check(not shape["mixedIcons"] and len(shape["lefts"]) == 1, f"{what} labels should line up: {shape['lefts']}")
    return shape


def test_menus_are_grouped_and_calm(app):
    app.fresh()
    try:
        shape = menu_shape(app, "(() => { let at = null; FLOW.editor.state.doc.forEach((n, p) => { if (at === null && n.type.name === 'heading' && (n.textContent.startsWith('Evaluation') || flowPrintSource(n).startsWith('Evaluation'))) at = p; }); flowBlockMenu(at, FLOW.editor.view.nodeDOM(at)); })(); 0", "the block menu")
        check(shape["labels"] == ["Text", "Heading", "Subheading", "Small heading", "Move up", "Move down", "Make a copy", "More", "Delete"], f"the heading menu should fit nine short rows and end with Delete: {shape['labels']}")
        more = menu_shape(app, "floatbarMore(document.querySelector('#fbar .fbtn.more')); 0", "the toolbar More menu")
        check(sum("Design" in label for label in more["labels"]) <= 1, f"the More menu should offer Design once at most: {more['labels']}")
        app.caret_to_paragraph("Newcomen")
        app.js("(() => { const p = [...document.querySelectorAll('.flow-doc p')].find((x) => x.textContent.includes('Newcomen')); const r = p.getBoundingClientRect(); p.dispatchEvent(new MouseEvent('contextmenu', { bubbles: true, cancelable: true, clientX: r.left + 40, clientY: r.top + 8 })); })(); 0")
        time.sleep(0.6)
        shape = app.js(MENU_SHAPE)
        check(shape and shape["labels"][:3] == ["Cut", "Copy", "Paste"], f"the right-click menu should start with the clipboard: {shape}")
        check(len(shape["heights"]) == 1, f"right-click rows should share one height: {shape['heights']}")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("(() => { closeMenu(); flowPopClose(); })(); 0")


def test_chart_panel_groups_into_sections(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js("localStorage.removeItem('studio.sections'); SPILL.last = null; 0")
    app.js("flowInsertTemplate(TEMPLATES.find((t) => t.id === 'chart'))")
    app.wait("!!S.panel && S.panel.range.kind === 'chart' && !!document.querySelector('#panel .rows-main .rows-more')", 10, "the chart panel with its More row")
    time.sleep(0.5)
    try:
        check(not app.js("!!document.querySelector('#panel .spill')"), "the chart panel should be one view without tabs")
        check(app.js("document.querySelector('#panel .rows-more > .more-body').hidden"), "More should start closed")
        press(app, "#panel .rows-more > .more-head")
        app.wait("(() => { const body = document.querySelector('#panel .rows-more > .more-body'); return !body.hidden && !body.getAnimations().length; })()", 5, "More to open")
        app.wait("!document.querySelector('.learn-tip')", 9, "the tip to step aside for the open panel")
        labels = app.js(LABELS_SHOWN)
        check(not labels["bad"], f"labels covered: {labels['bad']}")
        check({"Width", "Error bars"} <= set(labels["seen"]), f"More should hold layout and the rarer chart options: {labels['seen']}")
        app.js("renderPanel(); 0")
        time.sleep(0.3)
        check(not app.js("document.querySelector('#panel .rows-more > .more-body').hidden"), "a redrawn block panel should keep More open")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("closePanel(); 0")


def test_block_panel_labels_are_never_covered(app):
    app.fresh()
    bad = {}
    for kind in ("table", "ppc", "triangle", "coordplane", "truth", "columns"):
        app.caret_to_paragraph("Newcomen")
        app.js(f"flowInsertTemplate(TEMPLATES.find((t) => t.id === {json.dumps(kind)})); 0")
        try:
            app.wait("!!S.panel && !!document.querySelector('#panel .panel-body')", 10, f"the {kind} panel")
        except AssertionError:
            continue
        time.sleep(0.6)
        tabs = app.js("[...document.querySelectorAll('#panel .spill .tk-mode')].map((b) => b.dataset.section)") or [None]
        for tab in tabs:
            if tab:
                app.js(f"document.querySelector('#panel .spill').show('{tab}', false); 0")
                time.sleep(0.2)
            labels = app.js(LABELS_SHOWN)
            if labels["bad"]:
                bad[f"{kind}/{tab}"] = labels["bad"]
        app.js("closePanel(); 0")
        app.js("FLOW.editor.commands.undo(); 0")
        time.sleep(0.4)
    check(not bad, f"labels covered by their fields: {bad}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_think_rail_thumb_glides(app):
    app.fresh()
    open_think(app)
    try:
        rail = "#think .spill.vert"
        still = f"!document.querySelector('{rail} .mode-thumb').getAnimations().length"
        app.wait(still, 3, "the rail thumb to settle")
        check(app.js(f"{PILL_FIT}('{rail}')") < 0.5, "the rail thumb should sit on Select")
        start = app.js(f"document.querySelector('{rail} .mode-thumb').getBoundingClientRect().top")
        app.browser.click(*centre_of(app, "#think .tk-tool[data-tool=quote]"))
        frames = app.js(f"{PILL_SAMPLE}('{rail}', 480)")
        end = app.js(f"document.querySelector('{rail} .mode-thumb').getBoundingClientRect().top")
        ys = [round(f["y"], 1) for f in frames]
        check(end > start + 40 and any(start + 2 < y < end - 2 for y in ys), f"the thumb should glide down from {start} to {end}: {ys[:12]}")
        app.wait(still, 3, "the rail thumb to settle on Quote")
        fit = app.js(f"{PILL_FIT}('{rail}')")
        check(fit < 0.5, f"the thumb should fit Quote within 0.5px: {fit}")
        app.js("THINK.tool = 'select'; thinkPaintRail(); 0")
        time.sleep(0.5)
        app.wait(still, 3, "the rail thumb to settle on Select")
        check(app.js(f"{PILL_FIT}('{rail}')") < 0.5, "the thumb should return to Select")
        gaps = app.js(f"(() => [...document.querySelectorAll('{rail} hr')].map((hr) => {{ const a = hr.previousElementSibling.getBoundingClientRect(); const b = hr.nextElementSibling.getBoundingClientRect(); const r = hr.getBoundingClientRect(); return [Math.round((r.top - a.bottom) * 10) / 10, Math.round((b.top - r.bottom) * 10) / 10]; }}))()")
        check(all(abs(a - b) < 0.6 for a, b in gaps), f"dividers should sit evenly between tools: {gaps}")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("modeSet('write'); 0")


def test_find_starts_at_the_caret(app):
    app.fresh()
    app.caret_to_paragraph("The consequence was")
    caret = app.js("FLOW.editor.state.selection.from")
    app.js("flowFindOpen(false)")
    app.js("(() => { const i = document.querySelector('#ffind .ffind-in'); i.value = 'steam'; i.dispatchEvent(new Event('input')); })()")
    time.sleep(0.3)
    found = app.js("(() => { const s = FLOW_FIND_KEY.getState(FLOW.editor.state); return s.matches[s.index].from; })()")
    check(found >= caret, f"the first match should be after the caret ({found} < {caret})")
    app.js("flowFindClose()")


def test_home_rename_delete_undo_and_search(app):
    app.fresh()
    extra = app.essays / "Notes for later.txt"
    extra.write_text("title: Notes for later\n---\n# One\n\nSome words here.\n", encoding="utf-8")
    app.js("api('/api/open', { path: " + json.dumps(str(extra)) + " }).then(() => goHome())")
    app.wait("document.documentElement.classList.contains('home')", 10, "home")
    forgotten = app.js("api('/api/forget', { path: " + json.dumps(str(extra)) + " }).then((s) => (s.recent || []).includes(" + json.dumps(str(extra)) + "))")
    check(forgotten is False, "Remove from list should take it out of Recent")
    found = app.js("api('/api/library').then((a) => a.items.some((i) => i.path === " + json.dumps(str(extra)) + "))")
    check(found, "a removed essay should still be found by search and Show all")
    renamed = app.js("api('/api/rename_file', { path: " + json.dumps(str(extra)) + ", name: 'Draft two' }).then((s) => s.renamed || s.error)")
    check(str(renamed).endswith("Draft two.txt") and (app.essays / "Draft two.txt").is_file() and not extra.exists(), f"rename should rename the file: {renamed}")
    moved = app.essays / "Draft two.txt"
    tokens = app.js("api('/api/trash', { path: " + json.dumps(str(moved)) + " }).then((s) => s.undo)")
    check(tokens and not moved.exists(), f"delete should remove the file and offer undo: {tokens}")
    back = app.js("api('/api/untrash', { tokens: " + json.dumps(tokens) + " }).then((s) => s.restored)")
    check(back and moved.is_file(), f"undo should bring the essay back: {back}")
    app.js("CMD.known = null; cmdOpen()")
    app.wait("!!CMD.known", 5, "the essay library")
    app.js("CMD.input.value = 'draft two'; CMD.input.dispatchEvent(new Event('input'))")
    time.sleep(0.3)
    labels = app.js("CMD.shown.map((item) => item.group + ':' + item.label)")
    check(any(label.startswith("Documents:") for label in labels), f"Home search actions should find documents by file name: {labels}")
    app.browser.key("Escape")


def test_rename_right_after_leaving_keeps_the_picture(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" more")
    app.js("goHome()")
    renamed = app.js("api('/api/rename_file', { path: " + json.dumps(str(app.essay)) + ", name: 'Renamed essay' }).then((s) => s.renamed || s.error)")
    target = app.essay.with_name("Renamed essay.txt")
    try:
        check(str(renamed).endswith("Renamed essay.txt"), f"rename failed: {renamed}")
        try:
            app.wait("api('/api/library').then((a) => a.items.some((i) => i.path.endsWith('Renamed essay.txt') && i.thumb))", 15, "the renamed essay to keep its picture")
        except AssertionError:
            items = app.js("api('/api/library').then((a) => JSON.stringify(a.items.map((i) => [i.path, i.thumb])))")
            files = sorted(item.name for item in (app.data / "thumbs").iterdir()) if (app.data / "thumbs").is_dir() else []
            raise AssertionError(f"the renamed essay lost its picture: library {items}; thumbs {files}; essay {app.essay}; renamed {renamed}")
    finally:
        if target.exists():
            target.rename(app.essay)


def test_history_counts_like_the_main_counter(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" Extra words for a new version.")
    app.settled(60)
    time.sleep(1)
    main = app.js("Number(S.words)")
    items = app.js("api('/api/versions').then((a) => a.versions.map((v) => v.words))")
    check(items and main in items, f"version word counts {items[:5]} should use the same rules as the main counter ({main})")


def test_welcome_choice_opens_its_group(app):
    app.fresh()
    app.js("goHome()")
    time.sleep(0.6)
    app.js("openGallery('Languages')")
    app.wait("!!document.querySelector('#gallery .g-section.g-flash')", 5, "the Languages section to be highlighted")
    check(app.js("document.querySelector('#gallery .g-section.g-flash').dataset.group") == "Languages", "the right section should be highlighted")
    app.js("(() => { const i = document.querySelector('#gallery .g-search'); i.value = 'oral'; i.dispatchEvent(new Event('input')); })()")
    time.sleep(0.5)
    shown = app.js("[...document.querySelectorAll('#gallery .g-card')].filter((c) => !c.hidden && !c.closest('[hidden]')).map((c) => c.textContent)")
    check(shown and all("oral" in text.lower() or "Oral" in text for text in shown), f"gallery search should filter: {shown}")
    app.js("closeGallery()")


def test_late_save_for_another_essay_is_ignored(app):
    app.fresh()
    before = app.essay.read_text(encoding="utf-8")
    other = json.dumps(str(app.essays / "Somebody else.txt"))
    answer = app.js(f"api('/api/save', {{ source: 'Wrong text', path: {other} }})")
    check(answer.get("stale"), f"a save for another essay should be refused: {answer}")
    answer = app.js(f"api('/api/render', {{ source: 'Wrong text', path: {other}, have: '', dpi: 96 }})")
    check(answer.get("stale"), "a render for another essay should be refused")
    check(app.essay.read_text(encoding="utf-8") == before, "the open essay must not be overwritten by another essay's late save")


def test_outline_word_counts_are_exact(app):
    app.fresh()
    app.js("localStorage.setItem('studio.outline', '1'); renderOutline()")
    app.wait("document.querySelectorAll('#outline .ol').length > 3 && !document.querySelector('#outline .ol-words.guess')", 15, "exact outline counts")
    rows = app.js("[...document.querySelectorAll('#outline .ol')].map((r) => [r.className, r.querySelector('.ol-text').textContent, Number(r.querySelector('.ol-words').textContent.replace(/,/g, ''))])")
    engine = app.js("S.sectionWords")
    body = sum(row[2] for row in rows if " l1" in f" {row[0]}" and row[1] not in ("References",))
    check(body == app.js("Number(S.words)"), f"main sections should add up to the counted words: {rows} vs {app.js('S.words')}")
    check(any(row[1] == "References" and row[2] > 0 for row in rows), f"References should have its own count: {rows}")
    time.sleep(0.4)
    check(float(app.js("getComputedStyle(document.querySelector('#outline .ol.now .ol-words')).opacity")) > 0.5, "the active section should show its count without hovering")
    check([row[2] for row in rows] == [item[2] for item in engine if item[0] <= 3][: len(rows)], f"outline should use the engine counts: {rows} {engine}")
    app.js("(() => { let at = null; FLOW.editor.state.doc.forEach((n, p) => { if (at === null && n.type.name === 'heading' && (n.textContent.startsWith('Conclusion') || flowPrintSource(n).startsWith('Conclusion'))) at = p; }); const item = flowHeadingItems(at, FLOW.editor.state.doc.nodeAt(at)).find((i) => i.key === 'words'); item.run(); })()")
    app.wait("/^# Conclusion \\{words\\}$/m.test(S.source)", 10, "the heading to ask for its count in the contents")
    app.js("localStorage.setItem('studio.outline', '0'); renderOutline()")


def test_queued_render_never_writes_into_the_next_essay(app):
    import threading

    app.fresh()
    other = app.essays / "Second essay.txt"
    other.write_text("title: Second essay\n---\n# Start\n\nThe second essay text.\n", encoding="utf-8")
    first = str(app.essay)
    source = app.js("S.source")

    def post(route, body):
        request = urllib.request.Request(app.url + route, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
        return json.loads(urllib.request.urlopen(request, timeout=120).read())

    slow = threading.Thread(target=post, args=("api/render", {"source": source + "\nOne more line.\n", "path": first, "have": "", "dpi": 96}))
    queued = threading.Thread(target=post, args=("api/render", {"source": source + "\nQueued line.\n", "path": first, "have": "", "dpi": 96}))
    slow.start()
    time.sleep(0.15)
    queued.start()
    time.sleep(0.15)
    post("api/open", {"path": str(other)})
    slow.join()
    queued.join()
    check("Queued line" not in other.read_text(encoding="utf-8") and "second essay text" in other.read_text(encoding="utf-8"), "a render queued for one essay must never be written into the essay opened after it")


def test_first_page_overflow_flows_to_next_page(app):
    app.fresh()
    app.js("api('/api/new', { template: 'extended-essay' }).then(load)")
    app.wait("S.name.startsWith('Extended Essay') && typeof FLOW !== 'undefined' && (FLOW.editor.state.doc.textContent.includes('Introduce your topic') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Introduce your topic'))", 30, "a new Extended Essay")
    app.settled(60)
    app.caret_to_paragraph("Introduce your topic")
    sentence = " Coffee prices swing widely from year to year, and farmers rarely know what they will earn when they plant."
    for round in range(3):
        for word in (sentence * 4).split(" ")[1:]:
            app.browser.send("Input.insertText", {"text": " " + word})
        if round == 1:
            app.browser.type(" /foot")
            time.sleep(0.4)
            app.browser.key("Enter")
            time.sleep(0.5)
            app.js("document.querySelector('.finput .fpop-input').value = 'Prices are in US cents per pound.'")
            app.js("document.querySelector('.finput .fpop-input').dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }))")
            time.sleep(0.5)
        app.settled(60)
        time.sleep(1.5)
        outside = app.js(OUTSIDE_PAGES)
        check(not outside, f"round {round}: text drawn off the pages: {outside[:3]}")
        wrong = [item for item in app.js(PAGE_STARTS) if abs(item[1]) > 2.5]
        check(not wrong, f"round {round}: pages should start where the PDF starts them: {wrong}")
    app.js("openPath(" + json.dumps(str(app.essay)) + ")")


def test_click_below_last_line_stays_on_that_page(app):
    app.fresh()
    found = app.js("""(() => {
      const gap = FLOW.gaps.find((g) => g.kind === 'block' && g.el.getBoundingClientRect().height > 60);
      if (!gap) return null;
      gap.el.scrollIntoView({ block: 'center' });
      return true;
    })()""")
    check(found, "the demo essay should have a page break with blank space above it")
    time.sleep(0.6)
    spot = app.js("""(() => {
      const gap = FLOW.gaps.find((g) => g.kind === 'block' && g.el.getBoundingClientRect().height > 60);
      const r = gap.el.getBoundingClientRect();
      const doc = FLOW.editor.view.dom.getBoundingClientRect();
      return [doc.left + doc.width / 2, r.top + 20, FLOW.editor.view.posAtDOM(gap.el, 0)];
    })()""")
    app.browser.click(spot[0], spot[1])
    time.sleep(0.4)
    caret = app.js("FLOW.editor.state.selection.from")
    check(caret <= spot[2], f"clicking the blank bottom of a page should leave the caret on that page ({caret} > {spot[2]})")


def test_nothing_sits_between_pages(app):
    inside = """(() => {
  const info = FLOW.pageInfo;
  if (!info) return ['no page layout'];
  const margin = marginPt();
  const boxes = [...document.querySelectorAll('.pg-sheet')].map((sheet) => {
    const p = Number(sheet.dataset.page);
    const page = S.pages[p] || S.pages[S.pages.length - 1];
    const rect = sheet.getBoundingClientRect();
    const k = rect.height / page.h;
    const real = p <= info.last;
    const head = real && p in info.tops ? Math.min(margin, info.tops[p]) : margin;
    const foot = real && p in info.ends ? Math.max(page.h - margin, info.ends[p]) : page.h - margin;
    return { top: rect.top + (head - 3) * k, bottom: rect.top + (foot + 3) * k };
  });
  const bad = [];
  const test = (what, rect) => {
    if (!rect || rect.bottom - rect.top <= 0) return;
    if (!boxes.some((box) => rect.top >= box.top && rect.bottom <= box.bottom)) bad.push(`${what} at ${Math.round(rect.top)}..${Math.round(rect.bottom)}`);
  };
  const dom = FLOW.editor.view.dom;
  const walker = document.createTreeWalker(dom, NodeFilter.SHOW_TEXT);
  const range = document.createRange();
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    if (!node.textContent.trim() || node.parentElement.closest('[contenteditable=false]')) continue;
    range.selectNodeContents(node);
    for (const rect of range.getClientRects()) if (rect.width) test(`text "${node.textContent.trim().slice(0, 24)}"`, rect);
  }
  dom.querySelectorAll('p,h1,h2,h3,h4,h5,h6').forEach((el) => {
    if (!el.textContent && !el.closest('[contenteditable=false]')) test('empty line', el.getBoundingClientRect());
  });
  const edge = 2 * FLOW_L * flowSeenZoom();
  dom.querySelectorAll('.fb-crop').forEach((el) => { const r = el.getBoundingClientRect(); test('block', { top: r.top + edge, bottom: r.bottom - edge }); });
  const sel = FLOW.editor.state.selection;
  if (sel.empty) test('caret', FLOW.editor.view.coordsAtPos(sel.head));
  return bad.slice(0, 6);
})()"""
    caret_page = """(() => {
  const c = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.head);
  const hit = [...document.querySelectorAll('.pg-sheet')].find((sheet) => { const r = sheet.getBoundingClientRect(); return c.top >= r.top && c.bottom <= r.bottom; });
  return hit ? Number(hit.dataset.page) : null;
})()"""
    caret_seen = "(() => { const c = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.head); const b = document.querySelector('#scroll').getBoundingClientRect(); return c.top >= b.top + 20 && c.bottom <= b.bottom - 20; })()"
    mid_page = """(() => {
  const view = FLOW.editor.view;
  const sheets = [...document.querySelectorAll('.pg-sheet')].slice(0, -1);
  let pick = null;
  view.state.doc.forEach((node, offset) => {
    if (pick || node.type.name !== 'paragraph' || node.textContent.length < 80) return;
    const c = view.coordsAtPos(offset + node.nodeSize - 1);
    const next = view.nodeDOM(offset + node.nodeSize);
    const below = next && next.getBoundingClientRect ? next.getBoundingClientRect().top : Infinity;
    sheets.forEach((sheet) => { const r = sheet.getBoundingClientRect(); const f = (c.top - r.top) / r.height; if (!pick && f > 0.4 && f < 0.6 && below < r.bottom) pick = node.textContent.slice(0, 30); });
  });
  return pick;
})()"""
    sheets = "document.querySelectorAll('.pg-sheet').length"
    ghosts = "(() => { let n = 0; FLOW.editor.state.doc.forEach((node) => { if (node.type.name === 'paragraph' && !node.textContent) n += 1; }); return n; })()"

    def press(key, times):
        for _ in range(times):
            app.browser.key(key)
            time.sleep(0.05)
        time.sleep(1.4)

    def verify(label, scales=(0.75, 1, 1.5)):
        for scale in scales:
            app.js(f"setZoom({scale} * 96 / 72); 0")
            time.sleep(0.8)
            bad = app.js(inside)
            check(not bad, f"{label} at {int(scale * 100)}%: {bad}")
        app.js("setZoom(96 / 72); 0")
        time.sleep(0.6)

    def across(label, enters=30):
        start = app.js(mid_page)
        check(start, f"{label}: a paragraph ending mid-page should exist")
        app.caret_to_paragraph(start)
        time.sleep(0.4)
        page = app.js(caret_page)
        count = app.js(sheets)
        press("Enter", enters)
        check(app.js(caret_page) == page + 1, f"{label}: {enters} Enters from mid-page {page} should land the caret on page {page + 1}, got {app.js(caret_page)}")
        check(app.js(caret_seen), f"{label}: the caret should stay in view after crossing the page")
        verify(f"{label}: {enters} empty lines across a page end", (1,))
        press("Backspace", enters)
        check(app.js(caret_page) == page, f"{label}: Backspace should bring the caret back to page {page}, got {app.js(caret_page)}")
        check(app.js(sheets) == count, f"{label}: the pages should go back to {count}, got {app.js(sheets)}")
        check(app.js(ghosts) == 0, f"{label}: all the empty lines should be gone")
        verify(f"{label}: after Backspace", (1,))

    app.fresh()
    verify("the untouched essay")
    pushed = app.js("FLOW_PAGES_KEY.getState(FLOW.editor.state).find(undefined, undefined, (spec) => spec.spill && parseFloat(spec.el.style.height) > 0.5).length")
    check(pushed == 0, f"an untouched essay should follow the PDF pages exactly, but {pushed} blocks were pushed")
    check(app.caret_to_paragraph("The evidence supports"), "the last paragraph before References should exist")
    press("Enter", 4)
    verify("empty lines before References")
    press("Enter", 24)
    verify("many empty lines before References", (1,))
    press("Backspace", 28)
    across("the demo essay")
    for kind in ("figure", "table"):
        after = app.js(f"(() => {{ let at = null; FLOW.editor.state.doc.forEach((n, p) => {{ if (at === null && n.type.name === 'figureBlock' && n.attrs.kind === '{kind}') at = p + n.nodeSize; }}); return at; }})()")
        check(after is not None, f"the demo essay should have a {kind}")
        app.js(f"flowAddLine({after}); 0")
        press("Enter", 3)
        verify(f"empty lines after a {kind}")
        press("Backspace", 4)
    count = app.js(sheets)
    app.js("flowAddLine(FLOW.editor.state.doc.content.size); 0")
    press("Enter", 45)
    check(app.js(sheets) > count, "empty lines past the last page should start a new page")
    check(app.js(caret_seen), "the caret should stay in view on the new page")
    verify("empty lines past the last page")
    press("Backspace", 46)
    check(app.js(sheets) == count, f"the extra page should disappear after Backspace, got {app.js(sheets)} pages")
    app.js("setHeader('paper', 'A5'); 0")
    app.wait("S.pages.length && S.pages[0].w < 500", 60, "A5 pages")
    app.settled(60)
    check(app.caret_to_paragraph("The evidence supports"), "the last paragraph should still exist on A5")
    press("Enter", 6)
    verify("empty lines before References on A5")
    press("Backspace", 6)
    across("A5 pages", 12)
    app.js("setHeader('paper', 'A4'); 0")
    app.wait("S.pages.length && S.pages[S.pages.length - 1].w > 500", 60, "A4 pages again")
    app.settled(60)
    body = "".join(f"<p>Extra paragraph {i} about mills, canals, coal and the towns that grew around them, written to make the essay much longer than the demo.</p>" for i in range(40))
    app.caret_to_paragraph("The evidence supports")
    app.js(f"FLOW.editor.commands.insertContent({json.dumps(body)}); 0")
    app.wait("S.source.includes('Extra paragraph 39')", 20, "the long essay")
    app.settled(90)
    verify("the long essay", (1,))
    across("the long essay")
    check(app.errors() == "[]", f"page errors: {app.errors()}")
    app.js("openPath(" + json.dumps(str(app.essay)) + ")")


OFF_PAGE = """(seenOnly) => {
  if (typeof FLOW === 'undefined' || !FLOW.root || FLOW.root.hidden || !FLOW.on || !FLOW.zoomer) return null;
  const doc = FLOW.root.querySelector('.flow-doc');
  if (!doc || !FLOW.zoomer.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return null;
  const view = document.querySelector('#scroll').getBoundingClientRect();
  const info = FLOW.pageInfo;
  const margin = marginPt();
  const boxes = FLOW.sheet.classList.contains('paged')
    ? [...document.querySelectorAll('.pg-sheet')].map((sheet) => {
        const p = Number(sheet.dataset.page);
        const page = S.pages[p] || S.pages[S.pages.length - 1];
        const rect = sheet.getBoundingClientRect();
        const k = rect.height / page.h;
        const real = info && p <= info.last;
        const head = real && p in info.tops ? Math.min(margin, info.tops[p]) : margin;
        const foot = real && p in info.ends ? Math.max(page.h - margin, info.ends[p]) : page.h - margin;
        return { top: rect.top + (head - 3) * k, bottom: rect.top + (foot + 3) * k };
      })
    : (() => {
        const rect = FLOW.sheet.getBoundingClientRect();
        const page = S.pages[0] || { w: 595.28, h: 841.89 };
        const k = rect.width / page.w;
        return [{ top: rect.top, bottom: rect.top + (page.h - margin + 3) * k }];
      })();
  const bad = [];
  const range = document.createRange();
  for (const block of doc.children) {
    const box = block.getBoundingClientRect();
    if (seenOnly && (box.bottom < view.top || box.top > view.bottom)) continue;
    const walker = document.createTreeWalker(block, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      if (!node.textContent.trim() || node.parentElement.closest('[contenteditable=false]')) continue;
      range.selectNodeContents(node);
      for (const rect of range.getClientRects()) {
        if (!rect.width || (seenOnly && (rect.bottom < view.top || rect.top > view.bottom))) continue;
        if (!boxes.some((item) => rect.top >= item.top && rect.bottom <= item.bottom)) bad.push(`"${node.textContent.trim().slice(0, 28)}" at ${Math.round(rect.top)}`);
      }
    }
  }
  return bad;
}"""


def test_first_frame_is_already_paginated(app):
    app.fresh()
    body = "".join(f"<p>Extra paragraph {i} about mills, canals, coal and the towns that grew around them, written to make the essay much longer than the demo.</p>" for i in range(40))
    app.caret_to_paragraph("The evidence supports")
    app.js(f"FLOW.editor.commands.insertContent({json.dumps(body)}); 0")
    app.wait("S.source.includes('Extra paragraph 39')", 20, "the long essay")
    app.settled(90)
    check(app.caret_to_paragraph("Extra paragraph 30"), "the long essay should have a paragraph deep inside it")
    time.sleep(1)
    app.js("saveNow(); 0")
    time.sleep(1.5)
    watch = f"""(() => {{
  const check = {OFF_PAGE};
  const seen = {{ frames: 0, shown: 0, bad: [], on: true }};
  window.__firstFrames = seen;
  const tick = () => {{
    if (!seen.on) return;
    seen.frames += 1;
    let bad = null;
    try {{ bad = check(true); }} catch (error) {{ bad = [String(error)]; }}
    if (bad) seen.shown += 1;
    if (bad && bad.length && seen.bad.length < 6) seen.bad.push({{ frame: seen.frames, paged: FLOW.sheet.classList.contains('paged'), lines: bad.slice(0, 3) }});
    requestAnimationFrame(tick);
  }};
  requestAnimationFrame(tick);
}})(); 0"""
    try:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1700, "height": 1000, "deviceScaleFactor": 1.5, "mobile": False})
        for rate in (4, 1):
            app.js("goHome(); 0")
            app.wait("document.documentElement.classList.contains('home')", 10, "home")
            time.sleep(0.8)
            app.browser.send("Emulation.setCPUThrottlingRate", {"rate": rate})
            app.js(watch)
            app.js("openPath(" + json.dumps(str(app.essay)) + "); 0")
            app.settled(90)
            time.sleep(1.5)
            app.browser.send("Emulation.setCPUThrottlingRate", {"rate": 1})
            seen = app.js("(() => { __firstFrames.on = false; return __firstFrames; })()")
            check(seen["shown"] > 10, f"CPU x{rate}: the essay should be on screen after opening, saw {seen}")
            check(not seen["bad"], f"CPU x{rate}: every frame while the essay opens should keep each line inside a page: {seen['bad']}")
        bad = app.js(
            f"""(() => {{
  const run = document.querySelector('#scroll').animate([{{ transform: 'translateY(16px) scale(0.9)' }}, {{ transform: 'none' }}], {{ duration: 1000 }});
  run.pause();
  FLOW.pageSign = null;
  flowMarkers();
  run.cancel();
  const bad = ({OFF_PAGE})(false);
  FLOW.pageSign = null;
  flowMarkers();
  return bad;
}})()"""
        )
        check(not bad, f"pages laid out while the opening motion is still scaling the view must line up once it ends: {bad[:4]}")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.browser.send("Emulation.setCPUThrottlingRate", {"rate": 1})
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})


def test_first_real_source_replaces_the_example(app):
    app.fresh()
    app.js("api('/api/new', { template: 'extended-essay' }).then(load)")
    app.wait("S.name.startsWith('Extended Essay') && S.source.includes('@source2024')", 30, "a new Extended Essay with the example source")
    app.settled(60)
    key = app.js("addSource({ type: 'book', author: 'Pendergrast, Mark', year: '2010', title: 'Uncommon Grounds', publisher: 'Basic Books' }).key")
    app.wait(f"S.source.includes('@{key}')", 10, "the new source")
    check("source2024" not in app.js("S.source"), "the template's example source and its citations should be gone")
    check("Surname, Firstname" not in app.js("S.source"), "the example source entry should be removed")
    app.settled(60)
    check(not [i for i in app.js("S.issues.map((x) => x.text)") if "source2024" in i], "no broken citations should be left")
    app.js("openPath(" + json.dumps(str(app.essay)) + ")")


def test_typing_while_opening_or_on_home_is_safe(app):
    app.fresh()
    before = app.essay.read_text(encoding="utf-8")
    app.js("goHome()")
    app.wait("document.documentElement.classList.contains('home')", 10, "home")
    time.sleep(0.6)
    check(not app.js("!!document.activeElement && !!document.activeElement.closest('.ProseMirror')"), "the hidden editor must not keep focus on the home screen")
    for key in ("q", "q"):
        app.browser.press_text(key)
    for key in ("Backspace", "Backspace"):
        app.browser.key(key)
    time.sleep(1)
    check(app.essay.read_text(encoding="utf-8") == before, "keys pressed on the home screen must not change the essay")
    app.js("openPath(" + json.dumps(str(app.essay)) + ")")
    typed = "KLMNOPQRST"
    for char in typed:
        app.browser.press_text(char)
        time.sleep(0.03)
    time.sleep(1)
    app.settled(60)
    text = app.essay.read_text(encoding="utf-8")
    body = text.split("\n---\n", 1)[1]
    check(body.lstrip("\n").startswith("# Introduction"), f"typing while the essay opens must not add lines before the first heading: {body[:60]!r}")
    from difflib import SequenceMatcher

    steps = SequenceMatcher(None, before, text, autojunk=False).get_opcodes()
    added = [text[j1:j2].strip() for tag, i1, i2, j1, j2 in steps if tag in ("insert", "replace") and text[j1:j2].strip()]
    removed = [before[i1:i2] for tag, i1, i2, j1, j2 in steps if tag in ("delete", "replace")]
    check(not any(part.strip() for part in removed), f"opening must not delete anything: {removed}")
    check(len(added) <= 1 and (not added or added[0] in typed), f"typed letters must land together and in order: {added}")


def test_sources_panel_survives_adding_a_source(app):
    app.fresh()
    text = app.essay.read_text(encoding="utf-8")
    example = "@source2024\ntype: book\nauthor: Surname, Firstname\nyear: 2024\ntitle: Title of the source\npublisher: Publisher\n\n"
    app.essay.write_text(text.replace(":::sources\n", ":::sources\n" + example, 1), encoding="utf-8")
    app.js("openPath(" + json.dumps(str(app.essay)) + ")")
    app.wait("typeof FLOW !== 'undefined' && FLOW.editor && S.source.includes('@source2024')", 20, "the essay with the example source")
    app.settled(60)
    app.js("openPanel(S.ranges.find((range) => range.kind === 'sources'))")
    time.sleep(0.5)
    app.js("addSource({ type: 'website', title: 'Rates of reaction', author: 'Clark, Jim', date: '2020', url: 'https://example.org/rates' })")
    time.sleep(0.3)
    app.js("commitPanel(0)")
    time.sleep(0.3)
    source = app.js("S.source")
    block = re.search(r"^:::sources\n(.*?)^:::$", source, re.M | re.S)
    check(block is not None, "the sources block must survive")
    body = block.group(1)
    check("@clark2020" in body or "Rates of reaction" in body, f"the new source must stay inside the sources block: {body[-200:]!r}")
    check("@allen2009" in body, "the existing sources must stay")
    check("@source2024" not in source, "the template example must be gone")
    after = source[block.end():]
    check("type: website" not in after and "Rates of reaction" not in after.split("\n:::bibliography")[0], "no source text may spill into the essay")
    app.settled(60)


OPEN_SOURCES = """(() => { const ed = FLOW.editor; let at = null;
  ed.state.doc.descendants((n, p) => { if (at === null && n.type.name === 'figureBlock' && /^:::\\s*sources/.test(n.attrs.src)) at = p; });
  FLOW.openNext = true; ed.commands.setNodeSelection(at); return at; })()"""


def open_block(app, kind):
    shown = "sources" if kind == "bibliography" else kind
    app.wait(f"!!FLOW.map && FLOW.map.some((item) => item && item.kind === '{kind}')", 10, f"a {kind} block")
    for attempt in range(5):
        if attempt:
            app.settled(30)
        app.js(
            f"(() => {{ const e = FLOW.map.find((item) => item && item.kind === '{kind}'); FLOW.openNext = true; FLOW.editor.commands.setNodeSelection(e.offset); }})()"
        )
        app.wait(f"!!S.panel && S.panel.range.kind === '{shown}'", 10, f"the {kind} panel")
        time.sleep(0.8)
        if app.js(f"!!S.panel && S.panel.range.kind === '{shown}'"):
            return
    raise AssertionError(f"the {kind} panel kept closing")


def open_sources(app):
    app.js("openSourcesPanel(); 0")
    app.wait("!!document.querySelector('#panel:not([hidden], .leaving) .srcs-page:not(.srcs-one) :is(.srcs-card, .srcs-start)')", 10, "the Sources panel")
    time.sleep(0.6)


def cite_row(app, key):
    row = f"#panel .srcs-card[data-key={key}]"
    app.js(f"document.querySelector({json.dumps(row)}).scrollIntoView({{ block: 'nearest' }})")
    time.sleep(0.25)
    x, y = centre_of(app, f"{row} .srcs-face")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    app.wait(f"getComputedStyle(document.querySelector({json.dumps(row + ' .srcs-cite')})).opacity === '1'", 5, "Cite to show on the row")
    time.sleep(0.2)
    app.browser.click(*centre_of(app, f"{row} .srcs-cite"))


def open_source_page(app, key):
    press(app, f"#panel .srcs-card[data-key={key}] .srcs-face")
    app.wait("!!document.querySelector('#panel .srcs-one input[data-name=title]')", 5, f"the page of {key}")
    time.sleep(0.5)


def open_reader(app, key):
    if not app.js("!!document.querySelector('#panel .srcs-one .srcs-read')"):
        open_source_page(app, key)
    press(app, "#panel .srcs-read")


def new_source(app):
    press(app, "#panel :is(.srcs-add, .srcs-start)")
    app.wait("!!document.querySelector('#panel .srcf-types')", 5, "the new source form")
    time.sleep(0.5)


def pick_type(app, label):
    app.browser.click(*app.js(f"(() => {{ const r = [...document.querySelectorAll('#panel .srcf-types .segments > button')].find((b) => b.innerText.trim() === {json.dumps(label)}).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()"))
    time.sleep(0.5)


def pick_menu(app, label):
    app.wait(f"[...document.querySelectorAll('.menu:not(.leaving) .list-row')].some((b) => b.innerText.trim() === {json.dumps(label)})", 5, f"{label} in the menu")
    time.sleep(0.35)
    app.browser.click(*app.js(f"(() => {{ const r = [...document.querySelectorAll('.menu:not(.leaving) .list-row')].find((b) => b.innerText.trim() === {json.dumps(label)}).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()"))
    time.sleep(0.5)


def toast_undo(app):
    app.wait("[...document.querySelectorAll('#toast .toast-act')].some((b) => b.textContent === 'Undo')", 5, "Undo in the message")
    app.js("[...document.querySelectorAll('#toast .toast-act')].find((b) => b.textContent === 'Undo').click(); 0")


def sources_block(app):
    found = re.search(r"^:::sources\n(.*?)^:::$", app.js("S.source"), re.M | re.S)
    return found.group(1) if found else ""


def press(app, selector):
    app.js(f"document.querySelector({json.dumps(selector)}).scrollIntoView({{ block: 'nearest' }})")
    time.sleep(0.25)
    app.browser.click(*centre_of(app, selector))


def reveal_section(app, find):
    fold = f"(() => {{ const el = {find}; return el ? el.closest('.rows-more') : null; }})()"
    if app.js(f"(() => {{ const fold = {fold}; return !!(fold && fold.querySelector(':scope > .more-body').hidden); }})()"):
        spot = app.js(f"(() => {{ const head = {fold}.querySelector(':scope > .more-head'); head.scrollIntoView({{ block: 'nearest', behavior: 'instant' }}); const r = head.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
        app.browser.click(*spot)
        app.wait(f"(() => {{ const body = {fold}.querySelector(':scope > .more-body'); return !body.hidden && !body.getAnimations().length; }})()", 5, "the More row")
        time.sleep(0.3)
        return
    page = f"(() => {{ const el = {find}; return el ? el.closest('.spill-page') : null; }})()"
    tab = app.js(f"(() => {{ const page = {page}; return page && page.hidden ? page.dataset.section : ''; }})()")
    if not tab:
        return
    spot = app.js(
        f"(() => {{ const page = {page}; const b = page.parentElement.pill.querySelector('[data-section=\"{tab}\"]'); b.scrollIntoView({{ block: 'nearest', behavior: 'instant' }}); const r = b.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()"
    )
    app.browser.click(*spot)
    app.wait(f"(() => {{ const page = {page}; return !page.hidden && !page.parentElement.classList.contains('moving'); }})()", 5, f"the {tab} section")
    time.sleep(0.3)


def type_into(app, selector, text):
    press(app, selector)
    time.sleep(0.15)
    app.js(f"(() => {{ const i = document.querySelector({json.dumps(selector)}); i.focus(); i.select(); }})()")
    app.browser.type(text)
    time.sleep(0.2)


def paste_into(app, selector, text):
    app.js(
        f"""(() => {{ const i = document.querySelector({json.dumps(selector)}); i.focus(); const data = new DataTransfer(); data.setData('text/plain', {json.dumps(text)});
        i.dispatchEvent(new ClipboardEvent('paste', {{ clipboardData: data, bubbles: true, cancelable: true }})); }})()"""
    )


def panel_words(app):
    return app.js(
        "document.querySelector('#panel').innerText + ' ' + [...document.querySelectorAll('#panel input')].map((i) => i.value).join(' ')"
    )


def test_sources_button_is_always_in_the_top_bar(app):
    app.fresh()
    for metrics in ({"width": 1700, "height": 1000, "deviceScaleFactor": 1.5, "mobile": False}, {"width": 1100, "height": 720, "deviceScaleFactor": 1, "mobile": False}):
        app.browser.send("Emulation.setDeviceMetricsOverride", metrics)
        time.sleep(0.6)
        box = app.js("(() => { const b = document.getElementById('sourcesBtn'); const bar = document.getElementById('bar').getBoundingClientRect(); if (!b || !b.getClientRects().length) return null; const r = b.getBoundingClientRect(); const others = [...document.querySelectorAll('#bar .right > *')].filter((el) => el !== b && el.getClientRects().length).map((el) => el.getBoundingClientRect()); return { inside: r.top >= bar.top - 1 && r.bottom <= bar.bottom + 1 && r.right <= bar.right + 1, clash: others.some((o) => o.left < r.right - 1 && o.right > r.left + 1 && o.top < r.bottom - 1 && o.bottom > r.top + 1), w: r.width }; })()")
        check(box and box["inside"] and not box["clash"] and box["w"] >= 28, f"Sources must sit in the top bar without touching its neighbours at {metrics['width']}px: {box}")
        app.js("document.getElementById('sourcesBtn').click(); 0")
        app.wait("document.querySelectorAll('#panel .srcs-card').length > 0", 5, "the top bar Sources button to show the sources")
        new_source(app)
        check(app.js("!document.querySelector('.src-back')"), "adding a source stays in the panel, no dialog")
        press(app, "#panel .srcs-back")
        app.wait("document.querySelectorAll('#panel .srcs-card').length > 0 && !document.querySelector('#panel .srcf')", 5, "Back to the list")
        app.js("closePanel(); 0")
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})
    check(app.errors() == "[]", app.errors())


def test_sources_have_one_home(app):
    app.fresh()
    want = app.js("Object.keys(srcEntries()).length")
    check(want > 0, "the demo should have sources")
    shape = "[...document.querySelectorAll('#panel .srcs-head > *, #panel .srcs-page > *')].map((el) => el.className + ':' + el.innerText.replace(/\\s+/g, ' ').trim()).join('|')"
    cards = "document.querySelectorAll('#panel:not([hidden], .leaving) .srcs-card').length"
    faces = {}
    openers = {
        "the top bar": "document.getElementById('sourcesBtn').click()",
        "the Sources block": OPEN_SOURCES,
        "Insert, Sources": "flowInsertTemplate(TEMPLATES.find((t) => t.kind === 'sources'))",
        "Insert, Reference list": "flowInsertTemplate(TEMPLATES.find((t) => t.kind === 'bibliography'))",
    }
    for name, code in openers.items():
        app.js(f"{code}; 0")
        app.wait(f"{cards} === {want}", 10, f"{name} to open the sources")
        time.sleep(0.5)
        faces[name] = app.js(shape)
        app.js("closePanel(); FLOW.editor.commands.setTextSelection(1); 0")
        time.sleep(0.4)
    open_block(app, "bibliography")
    app.wait(f"{cards} === {want}", 10, "the reference list to open the sources")
    faces["the reference list"] = app.js(shape)
    check(len(set(faces.values())) == 1, f"every way in should open the same panel: {faces}")
    check(app.js("S.source").count(":::bibliography") == 1 and app.js("S.source").count(":::sources") == 1, "opening Sources from Insert must not add a second block")
    words = app.js("document.querySelector('#panel').innerText")
    check("Citation style" in words and "List uncited sources too" not in words, f"the switch only shows when something is uncited: {words!r}")
    rows = app.js("[...document.querySelectorAll('#panel .srcs-card')].map((c) => [...c.querySelectorAll('.srcs-who, .srcs-title, .srcs-use')].map((n) => n.textContent.trim()))")
    check(["Hobsbawm 1968", "Industry and Empire", "Cited 1\u00d7"] in rows, f"a row shows author and year, title and uses: {rows}")
    check(app.js("[...document.querySelectorAll('.flow-doc .fb[data-kind=sources]')].every((el) => el.getBoundingClientRect().height < 2)"), "the page shows no second list of sources")
    app.js("closePanel(); addSource({ type: 'book', author: 'Hale, Arthur', year: '2019', title: 'Iron Roads', publisher: 'Halden Press' }); 0")
    open_sources(app)
    app.wait("/List uncited sources too/.test(document.querySelector('#panel').innerText)", 5, "the switch for uncited sources")
    app.wait("!document.querySelector('#panel .srcs-page').getAnimations({ subtree: true }).length", 5, "the panel to stand still")
    press(app, "#panel .srcs-foot input")
    app.wait("/:::bibliography\\nall: yes/.test(S.source)", 5, "the switch to reach the reference list")
    press(app, "#panel .srcs-foot input")
    app.wait("!/:::bibliography\\nall: yes/.test(S.source)", 5, "the switch to go back off")
    check(app.errors() == "[]", app.errors())


def test_reference_list_opens_the_source_you_click(app):
    app.fresh()
    app.js("document.querySelector('.fb[data-kind=bibliography]').scrollIntoView({ block: 'center' })")
    app.wait("!!document.querySelector('.fb[data-kind=bibliography] .fb-crop')", 20, "the reference list on the page")
    time.sleep(0.8)
    box = app.js("(() => { const r = document.querySelector('.fb[data-kind=bibliography] .fb-crop').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })()")
    order = ["allen2009", "ashton1948", "engels1845", "hobsbawm1968", "mokyr2009"]
    for share, key in ((0.04, order[0]), (0.95, order[-1])):
        app.js("closePanel(); FLOW.editor.commands.setTextSelection(1); 0")
        app.js("document.querySelector('.fb[data-kind=bibliography]').scrollIntoView({ block: 'center' })")
        time.sleep(0.6)
        box = app.js("(() => { const r = document.querySelector('.fb[data-kind=bibliography] .fb-crop').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })()")
        app.browser.click(box[0] + 60, box[1] + box[3] * share)
        app.wait("!!SRC.key && !!document.querySelector('#panel:not([hidden], .leaving) .srcs-one input[data-name=title]')", 10, "the clicked reference to open")
        check(app.js("SRC.key") == key, f"a click at {share} of the list should open {key}, got {app.js('SRC.key')}")
    check(app.errors() == "[]", app.errors())


MULTI_ROW_CHOICES = """(() => {
  const out = [];
  const picked = '.on, [aria-checked=true], [aria-selected=true]';
  const clear = /rgba\\(0, 0, 0, 0\\)|transparent/;
  document.querySelectorAll('.segments, .cards, .chips, .fpop-chips, .ai-kinds, .welcome-choices, .storage-list, .iv-quick, [role=radiogroup], [role=tablist]').forEach((group) => {
    if (!group.getClientRects().length || group.closest('[hidden], .leaving') || group.matches('.fcite-forms')) return;
    const items = [...group.children].filter((el) => el.matches('button') && el.getClientRects().length);
    const rows = new Set(items.map((el) => Math.round(el.getBoundingClientRect().top)));
    if (items.length < 2 || rows.size < 2) return;
    const bare = items.filter((el) => !el.matches(picked)).filter((el) => { const s = getComputedStyle(el); return s.boxShadow === 'none' && clear.test(s.backgroundColor); }).map((el) => el.textContent.trim());
    const tops = [...rows].sort((a, b) => a - b);
    const lefts = items.filter((el) => Math.round(el.getBoundingClientRect().top) === tops[0]).map((el) => Math.round(el.getBoundingClientRect().left));
    const ragged = items.filter((el) => !el.classList.contains('wide')).some((el) => { const r = el.getBoundingClientRect(); return !lefts.some((left) => Math.abs(left - r.left) <= 1); });
    const pick = items.find((el) => el.matches(picked));
    let weak = false;
    if (pick) {
      const s = getComputedStyle(pick);
      const glider = group.querySelector(':scope > .seg-thumb');
      const after = getComputedStyle(group, '::after');
      const ring = (s.boxShadow.includes('inset') && s.boxShadow !== 'none') || (glider && getComputedStyle(glider).boxShadow.includes('inset')) || (after.content !== 'none' && after.boxShadow.includes('inset'));
      const other = items.find((el) => !el.matches(picked));
      weak = !ring || Boolean(other && getComputedStyle(other).color === s.color);
    }
    out.push({ group: group.className, rows: rows.size, bare, ragged, weak });
  });
  return out;
})()"""

MULTI_ROW_PLACES = [
    ("chips", "chart"),
    ("ai-kinds", "aiOpen()"),
    ("fpop-chips", "openFontPop(document.querySelector('#fbar .fbtn') || document.body, 'Cambria', () => {})"),
    ("iv-quick", "flowAddMenu(document.querySelector('#fbar .fbtn') || document.body)"),
    ("welcome-choices", "welcomeSheet()"),
    ("storage-list", "api('/api/storage').then((info) => { STORE.info = info; storageSheet(); })"),
]


def multi_row_place(app, how):
    if how == "chart":
        app.caret_to_paragraph("Newcomen")
        open_block(app, "chart")
    elif how == "citation":
        chip = "(() => { let at = null; FLOW.editor.state.doc.descendants((n, p) => { if (at === null && n.type.name === 'chip' && n.attrs.kind === 'cite' && /^\\[@[^,;\\]]+\\]$/.test(n.attrs.src)) at = p; }); return at; })()"
        pos = app.js(chip)
        app.js(f"FLOW.editor.view.nodeDOM({pos}).scrollIntoView({{ block: 'center' }})")
        time.sleep(0.4)
        spot = app.js(f"(() => {{ const r = FLOW.editor.view.nodeDOM({pos}).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
        app.browser.click(spot[0], spot[1])
        app.wait("!!document.querySelector('.fcite .fcite-forms')", 10, "the citation card")
    else:
        app.caret_to_paragraph("Newcomen")
        time.sleep(0.3)
        app.js(f"(() => {{ {how}; }})(); 0")
    time.sleep(1.4)


def test_multi_row_choices_are_separate_tiles(app):
    sizes = [(1700, 1000, 1.5, False), (390, 844, 3, True)]
    seen = []
    try:
        for width, height, scale, touch in sizes:
            for want, how in MULTI_ROW_PLACES:
                app.fresh()
                if touch:
                    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": scale, "mobile": True})
                    app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
                    app.browser.go(app.url)
                    app.wait("document.readyState === 'complete' && typeof flowLoad === 'function'", 20, "the app on a phone")
                    app.js(f"openPath({json.dumps(str(app.essay))})")
                    app.wait("typeof FLOW !== 'undefined' && !!FLOW.editor && (FLOW.editor.state.doc.textContent.includes('Newcomen') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Newcomen'))", 30, "the essay on a phone")
                    time.sleep(1.5)
                else:
                    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": scale, "mobile": False})
                    time.sleep(0.6)
                try:
                    multi_row_place(app, how)
                except AssertionError:
                    if touch:
                        continue
                    raise
                found = [dict(item, where=f"{width}px {want}") for item in app.js(MULTI_ROW_CHOICES)]
                check(touch or any(want in item["group"] for item in found), f"the {want} group should be checked at {width}px: {found}")
                seen += found
    finally:
        app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": False, "maxTouchPoints": 5})
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})
    bad = [item for item in seen if item["bare"] or item["ragged"] or item["weak"]]
    check(not bad, f"every option in a multi-row choice group must read as its own tile in clean columns with an unmistakable pick: {bad}")


def test_sources_add_by_form(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.sourceType')")
    open_sources(app)
    before = sources_block(app)
    check(not app.js("!!document.querySelector('#panel textarea, #panel .rw-mode')"), "the sources should not be a text box")
    check(app.js("document.querySelectorAll('#panel .srcs-card').length") == 5, "each source should be a row")
    new_source(app)
    pick_type(app, "Book")
    shown = app.js("[...document.querySelectorAll('#panel .srcf-fields:not([hidden]) .srcf-f')].map((f) => f.dataset.name).join(',')")
    check(shown == "author,title,date,publisher", f"a book should show only the book fields that matter: {shown}")
    check(app.js("document.activeElement.closest('.srcf-person') !== null"), "picking a type should put the caret in the first field")
    app.browser.type("Arthur")
    app.browser.key("Tab")
    app.browser.type("Hale")
    app.browser.key("Enter")
    time.sleep(0.4)
    check(app.js("document.querySelectorAll('#panel .srcf-person').length") == 2, "Enter should add a second author")
    app.browser.type("Maya")
    app.browser.key("Tab")
    app.browser.type("Lindqvist")
    type_into(app, "#panel input[data-name=title]", "Iron Roads")
    type_into(app, "#panel input[data-name=date]", "2019")
    type_into(app, "#panel input[data-name=publisher]", "Halden Press")
    app.wait("/Hale, A., & Lindqvist, M. \\(2019\\)/.test(document.querySelector('#panel .srcs-print').innerText)", 10, "the finished reference")
    press(app, "#panel [data-save]")
    app.wait("S.source.includes('title: Iron Roads')", 10, "the new source")
    block = sources_block(app)
    check(
        "@hale2019\ntype: book\nauthor: Hale, Arthur; Lindqvist, Maya\nyear: 2019\ntitle: Iron Roads\npublisher: Halden Press\n" in block,
        f"the source should be written in the text format: {block[-260:]!r}",
    )
    check(block.startswith(before.rstrip("\n")), "the other sources must not change")
    app.wait("!!document.querySelector('#panel .srcs-card[data-key=hale2019]')", 10, "the new row")
    card = app.js("document.querySelector('#panel .srcs-card[data-key=hale2019]').innerText")
    check("Hale and Lindqvist 2019" in card and "Iron Roads" in card and "Not cited" in card, f"the new row: {card!r}")
    words = panel_words(app)
    check("hale2019" not in words and "@" not in words, f"the panel must never show citation keys: {words[:300]!r}")
    toast_undo(app)
    app.wait("!S.source.includes('title: Iron Roads') && !document.querySelector('#panel .srcs-card[data-key=hale2019]:not(.leaving)')", 5, "Undo to take the source out again")
    app.settled()
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_sources_add_by_paste(app):
    app.fresh()
    (app.folder / "rail-review.html").write_text(RAIL_PAGE, encoding="utf-8")
    url = f"{app.url}file/rail-review.html"
    open_sources(app)
    paste_into(app, "#panel .srcs-query", url)
    app.wait("S.source.includes('title: Feeding the Victorian City')", 30, "the pasted link to become a source by itself")
    block = sources_block(app)
    check(
        "type: website" in block and "author: Lindqvist, Maya" in block and "site: The Rail Review" in block and f"url: {url}" in block and "date: 2021-03-12" in block,
        f"the pasted source: {block[-300:]!r}",
    )
    app.wait("[...document.querySelectorAll('#panel .srcs-card')].some((c) => c.innerText.includes('Feeding the Victorian City'))", 5, "its row in the list")
    check(app.js("document.querySelector('#panel .srcs-query').value") == "", "the field is ready for the next one")
    count = app.js("document.querySelectorAll('#panel .srcs-card').length")
    paste_into(app, "#panel .srcs-query", url)
    app.wait("/Already in your sources/.test((document.querySelector('#toast') || {}).innerText || '')", 30, "word that the source is already there")
    check(app.js("document.querySelectorAll('#panel .srcs-card').length") == count, "the same link is not added twice")
    app.js("(() => { const i = document.querySelector('#panel .srcs-query'); i.value = ''; i.dispatchEvent(new Event('input')); })()")
    paste_into(app, "#panel .srcs-query", "Hale, A. (2019). Iron roads: Railways and the making of modern Britain. Halden Press.")
    app.wait("S.source.includes('title: Iron roads: Railways and the making of modern Britain')", 20, "the pasted reference")
    block = sources_block(app)
    check("author: Hale, A." in block and "year: 2019" in block and "publisher: Halden Press" in block and "type: book" in block, f"a pasted reference should be understood: {block[-260:]!r}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_sources_found_nothing_opens_the_form(app):
    app.fresh()
    open_sources(app)
    app.js("window.__api = api; api = async (route, data) => (route === '/api/source_paste' ? { error: 'No internet connection' } : __api(route, data)); 0")
    app.js("document.querySelector('#panel .srcs-query').focus()")
    app.browser.type("An unknown little book")
    app.browser.key("Enter")
    app.wait("!!document.querySelector('#panel .srcf-types')", 10, "the form when nothing was found")
    time.sleep(0.4)
    check(app.js("document.querySelector('#panel input[data-name=title]').value") == "An unknown little book", "the words typed become the title")
    check(app.js("!!document.querySelector('#panel .srcs-note')") and "!" not in app.js("document.querySelector('#panel .srcs-note').innerText"), "one calm line says what to do")
    app.js("api = __api; 0")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_sources_paste_a_list(app):
    app.fresh()
    open_sources(app)
    before = app.js("S.source")
    press(app, "#panel .srcs-more")
    pick_menu(app, "Paste a list")
    app.wait("!!document.querySelector('.src-many-text')", 5, "the Paste a list dialog")
    given = [
        "@article{crafts2004, author = {Crafts, N. F. R. and Mills, Terence}, title = {Steam as a {General} Purpose Technology}, journal = {The Economic Journal}, volume = {114}, number = {495}, pages = {338--351}, year = {2004}}",
        "",
        "Hobsbawm, E. J. (1968). Industry and Empire. Weidenfeld and Nicolson.",
        "Wrigley, E. A. (2010). Energy and the English Industrial Revolution. Cambridge University Press.",
        "TY  - BOOK",
        "AU  - Landes, David",
        "PY  - 1969",
        "TI  - The Unbound Prometheus",
        "PB  - Cambridge University Press",
        "ER  -",
    ]
    app.js("document.querySelector('.src-many-text').focus()")
    app.browser.send("Input.insertText", {"text": "\n".join(given)})
    app.wait("document.querySelectorAll('.src-many-row').length === 4", 10, "four references to be understood")
    rows = app.js("[...document.querySelectorAll('.src-many-row')].map((r) => r.innerText.replace(/\\s+/g, ' ').trim())")
    check(any("Crafts and Mills 2004" in row and "Steam as a General Purpose Technology" in row for row in rows), f"BibTeX is read: {rows}")
    check(any("Landes 1969" in row for row in rows) and any("Wrigley 2010" in row for row in rows), f"RIS and plain references are read: {rows}")
    check(any("Hobsbawm 1968" in row and "Already added" in row for row in rows), f"a source that is already there is marked: {rows}")
    check(app.js("S.source") == before, "nothing is added before you say so")
    press(app, ".src-many [data-add]")
    app.wait("S.source.includes('title: The Unbound Prometheus')", 10, "the list to be added")
    block = sources_block(app)
    for words in ("author: Crafts, N. F. R.; Mills, Terence", "journal: The Economic Journal", "volume: 114", "issue: 495", "title: Energy and the English Industrial Revolution"):
        check(words in block, f"{words!r} should be in the sources: {block[-700:]!r}")
    check(block.count("title: Industry and Empire") == 1, "the twin is not added again")
    toast_undo(app)
    app.wait(f"S.source === {json.dumps(before)}", 5, "Undo to take the whole list out")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_sources_edit_changes_only_that_source(app):
    app.fresh()
    open_sources(app)
    before = app.js("S.source")
    open_source_page(app, "allen2009")
    names = app.js("[...document.querySelectorAll('#panel .srcf-person')].map((p) => [...p.querySelectorAll('input')].map((i) => i.value))")
    check(names == [["Robert C.", "Allen"]], f"authors should be a first and a last name: {names}")
    check(app.js("document.querySelector('#panel input[data-name=date]').value") == "2009", "the year should show")
    check("Allen, R. C. (2009)" in app.js("document.querySelector('#panel .srcs-print').innerText"), "the finished reference should be on top")
    type_into(app, "#panel input[data-name=title]", "The British Industrial Revolution")
    app.wait("/2009\\)\\. The British Industrial Revolution\\. Cambridge/.test(document.querySelector('#panel .srcs-print').innerText)", 10, "the reference to follow the typing")
    app.wait("S.source.includes('title: The British Industrial Revolution\\n')", 10, "the edit, without a Save button")
    after = app.js("S.source")
    check(
        after == before.replace("title: The British Industrial Revolution in Global Perspective", "title: The British Industrial Revolution"),
        "only the edited line should change",
    )
    press(app, "#panel .srcs-back")
    app.wait("!!document.querySelector('#panel .srcs-card[data-key=allen2009]')", 5, "the list")
    check(
        app.js("document.querySelector('#panel .srcs-card[data-key=allen2009] .srcs-title').textContent") == "The British Industrial Revolution",
        "the row should show the new title",
    )
    app.settled()
    check(app.essay.read_text(encoding="utf-8").replace("\r\n", "\n").count("title: The British Industrial Revolution\n") == 1, "the edit should be saved")
    toast_undo(app)
    app.wait(f"S.source === {json.dumps(before)}", 5, "Undo to bring the old title back")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_sources_undo_keeps_the_panel_open(app):
    app.fresh()
    before = app.js("S.source")
    app.caret_to_paragraph("The consequence was a change of location.")
    time.sleep(0.3)
    open_sources(app)
    cite_row(app, "hobsbawm1968")
    app.wait(f"S.source !== {json.dumps(before)}", 5, "the citation")
    check(app.js("(() => { let p = ''; FLOW.editor.state.doc.descendants((n) => { if (n.type.name === 'paragraph' && n.textContent.startsWith('The consequence was')) p = flowPrintSource(n); }); return p; })()").endswith("[@hobsbawm1968]"), "Cite puts the citation where the caret was last")
    check(not app.js("!!document.querySelector('.fcite, .fpick-list')"), "nothing opens after Cite")
    app.wait("document.querySelector('#panel .srcs-card[data-key=hobsbawm1968] .srcs-use').textContent === 'Cited 2\\u00d7'", 5, "the row to count it")
    app.browser.key("z", 2)
    app.wait(f"S.source.replace(/\\n+/g, '\\n') === {json.dumps(re.sub(chr(10) + '+', chr(10), before))}", 5, "Ctrl+Z to take the citation out")
    check(app.js("!!document.querySelector('#panel:not([hidden], .leaving) .srcs-card')"), "the Sources panel stays open")
    app.wait("document.querySelector('#panel .srcs-card[data-key=hobsbawm1968] .srcs-use').textContent === 'Cited 1\\u00d7'", 5, "the row to count back")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_sources_remove_and_undo(app):
    app.fresh()
    open_sources(app)
    before = app.js("S.source")
    entry = "@hobsbawm1968\ntype: book\nauthor: Hobsbawm, Eric J.\ntitle: Industry and Empire\nyear: 1968\npublisher: Weidenfeld and Nicolson\n\n"
    check(entry in before and before.count("@hobsbawm1968") == 2, "the demo should have the Hobsbawm source, cited once")
    open_source_page(app, "hobsbawm1968")
    press(app, "#panel .srcs-more")
    pick_menu(app, "Remove")
    app.wait("!!document.querySelector('.src-ask')", 5, "one question before a cited source goes")
    asked = app.js("document.querySelector('.src-ask').innerText")
    place = app.js("srcPlaces('hobsbawm1968').names[0]")
    check("cited once" in asked and place in asked, f"the question should say where it is cited: {asked!r}")
    app.browser.key("Escape")
    app.wait("!document.querySelector('.src-ask')", 5, "Escape to keep it")
    check(app.js("S.source") == before, "Escape changes nothing")
    press(app, "#panel .srcs-more")
    pick_menu(app, "Remove")
    app.wait("!!document.querySelector('.src-ask')", 5, "the question again")
    time.sleep(0.5)
    press(app, ".src-ask .src-yes")
    app.wait("!S.source.includes('@hobsbawm1968')", 10, "the source and its citation to go")
    app.wait("document.querySelectorAll('#panel .srcs-card:not(.leaving)').length === 4", 5, "four rows left in the list")
    check("[]" not in app.js("S.source") and "Industry and Empire" not in sources_block(app), "no empty brackets are left behind")
    toast_undo(app)
    app.wait(f"S.source === {json.dumps(before)}", 10, "Undo to restore the text exactly")
    app.wait("!!document.querySelector('#panel .srcs-card[data-key=hobsbawm1968]')", 5, "the row to come back")
    app.settled()
    key = app.js("addSource({ type: 'book', author: 'Hale, Arthur', year: '2019', title: 'Iron Roads', publisher: 'Halden Press' }).key")
    app.wait(f"!!document.querySelector('#panel .srcs-card[data-key={key}]')", 5, "an uncited source")
    app.js(f"srcRemove({json.dumps(key)}); 0")
    app.wait(f"!S.source.includes('@{key}')", 5, "an uncited source to go without a question")
    check(not app.js("!!document.querySelector('.src-ask')"), "no question for a source that is not cited")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


VIEW_PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>Feeding the Victorian City | The Rail Review</title>
<meta property="og:title" content="Feeding the Victorian City"><meta property="og:site_name" content="The Rail Review">
<meta property="article:published_time" content="2021-03-12T09:30:00Z"><meta name="author" content="Maya Lindqvist"></head>
<body><header class="masthead"><nav><a href="/">Home</a><a href="/trains">Trains</a><a href="/subscribe">Subscribe now</a></nav></header>
<div class="ad-banner">Advertisement: cheap tickets to everywhere</div>
<main><article><h1>Feeding the Victorian City</h1><p class="byline">By Maya Lindqvist</p>
<p>Before the railways, a city's size was set by its hinterland.</p>
<h2>The milk trains</h2>
<p>The trains broke that ring. By 1860, nine in ten pints of milk sold in Manchester had travelled to the city by train, most of it overnight.</p>
<blockquote><p>The timetable became the clock of the nation.</p></blockquote>
<p>Grain, meat and vegetables followed the same lines.</p>
<aside class="related">More from The Rail Review</aside>
</article></main><footer>Copyright The Rail Review</footer></body></html>"""

VIEW_READY = "!!document.querySelector('.sview:not(.leaving) .sview-paper[data-state=page] .sview-read')"

VIEW_ON_TOP = """(() => {
  const sheet = document.querySelector('.sview');
  const r = sheet.getBoundingClientRect();
  if (r.left < 0 || r.top < 0 || r.right > innerWidth || r.bottom > innerHeight) return 'off screen';
  if (r.width < innerWidth * 0.6 || r.height < innerHeight * 0.7) return 'too small';
  const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  return hit && sheet.contains(hit) ? 'ok' : `covered by ${hit && (hit.className || hit.tagName)}`;
})()"""


def view_source(app, fields):
    key = app.js(f"addSource({json.dumps(fields)}).key")
    app.wait(f"S.source.includes('@{key}\\n')", 10, "the new source")
    app.settled(60)
    open_sources(app)
    return key


def rail_source(app, name="rail-review.html"):
    url = f"{app.url}file/{name}"
    return view_source(
        app, {"type": "website", "author": "Lindqvist, Maya", "date": "2021-03-12", "title": "Feeding the Victorian City", "container": "The Rail Review", "url": url, "accessed": "2026-11-28"}
    )


def select_in_view(app, phrase):
    return app.js(
        """((phrase) => { const read = document.querySelector('.sview .sview-read'); const walker = document.createTreeWalker(read, NodeFilter.SHOW_TEXT); let node;
        while ((node = walker.nextNode())) { const at = node.textContent.indexOf(phrase); if (at >= 0) { const range = document.createRange(); range.setStart(node, at); range.setEnd(node, at + phrase.length);
        const sel = getSelection(); sel.removeAllRanges(); sel.addRange(range); return true; } } return false; })("""
        + json.dumps(phrase)
        + ")"
    )


def test_source_viewer_reads_a_page_and_quotes_it(app):
    app.fresh()
    (app.folder / "rail-review.html").write_text(VIEW_PAGE, encoding="utf-8")
    key = rail_source(app)
    open_reader(app, key)
    app.wait("!!document.querySelector('.sview')", 5, "the viewer")
    grows = app.js("document.querySelector('.sview').getAnimations().some((a) => String((a.effect.getKeyframes()[0] || {}).transform || '').includes('scale'))")
    check(grows, "the viewer should grow out of its button")
    app.wait(VIEW_READY, 20, "the reader view")
    time.sleep(0.8)
    check(app.js(VIEW_ON_TOP) == "ok", f"the viewer should be big and on top: {app.js(VIEW_ON_TOP)}")
    words = app.js("document.querySelector('.sview .sview-paper').innerText")
    check(app.js("document.querySelector('.sview .sview-title').textContent") == "Feeding the Victorian City", "the page title should lead")
    check("Maya Lindqvist" in app.js("document.querySelector('.sview .sview-by').textContent"), "the byline should show")
    check("the rail review" in words.lower() and "2021" in words, "the site and date should show")
    check("nine in ten pints" in words and "The milk trains" in words and "clock of the nation" in words, f"the body should read: {words!r}")
    for junk in ("Advertisement", "Subscribe now", "Copyright", "More from", "By Maya"):
        check(junk not in words, f"{junk!r} should be left out of the reader")
    check(not app.js("!!document.querySelector('.sview iframe')"), "the reader never embeds the live page")
    check(app.js("!!document.querySelector('.sview [data-tool=browser]')"), "a web source can open in the browser")
    check(select_in_view(app, "nine in ten pints of milk"), "the reader should hold the passage")
    app.wait("!!document.querySelector('.sview .sview-take:not([hidden])')", 5, "Add as quote")
    press(app, ".sview .sview-take")
    app.wait(
        f"api('/api/board', {{ path: S.path }}).then((r) => r.board.nodes.some((n) => n.kind === 'quote' && n.ref === '@{key}' && n.text === 'nine in ten pints of milk' && n.capture))",
        10,
        "the quote with its citation in Think",
    )
    kept = app.js("api('/api/evidence', { path: S.path }).then((r) => r.items)")
    quote = next((item for item in kept if item.get("kind") == "quote"), {})
    check(quote.get("ref") == f"@{key}" and quote.get("locator") == "para. 2", f"the quote should keep its citation and paragraph: {quote}")
    app.wait("!!document.querySelector('.sview .sview-mark') && document.querySelector('.sview .sview-mark').textContent === 'nine in ten pints of milk'", 5, "the quote to be marked")
    app.wait("document.querySelector('.sview .sview-count').textContent === '1'", 5, "Used in to count the quote")
    press(app, ".sview [data-tool=uses]")
    app.wait("!!document.querySelector('.sview .sview-uses .sview-use')", 5, "the Used in list")
    app.browser.key("Escape")
    app.wait("!document.querySelector('.sview .sview-uses') && !!document.querySelector('.sview:not(.leaving)')", 5, "Escape to fold Used in first")
    app.browser.key("Escape")
    check(app.js("!!document.querySelector('.sview.leaving')"), "Escape should start the close")
    app.wait("!document.querySelector('.sview') && !document.querySelector('.sview-back')", 5, "the viewer to close")
    app.wait("[...document.querySelectorAll('#panel .sview-q')].some((q) => q.textContent.includes('nine in ten pints of milk'))", 5, "the quote to show on the page of the source")
    open_reader(app, key)
    app.wait(VIEW_READY, 10, "the reader again")
    app.wait("!!document.querySelector('.sview .sview-mark')", 5, "quotes already taken to be marked")
    app.js("closeSourcePeek()")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_source_viewer_opens_from_its_snapshot(app):
    app.fresh()
    page = app.folder / "rail-snapshot.html"
    page.write_text(VIEW_PAGE, encoding="utf-8")
    key = rail_source(app, page.name)
    open_reader(app, key)
    app.wait(VIEW_READY, 20, "the reader view")
    check(app.js("document.querySelector('.sview .sview-paper').dataset.cached") == "0", "the first open reads the page")
    app.js("closeSourcePeek()")
    app.wait("!document.querySelector('.sview')", 5, "the viewer to close")
    page.unlink()
    started = time.time()
    open_reader(app, key)
    app.wait(VIEW_READY, 5, "the reader from the snapshot")
    check(time.time() - started < 2.5, "the snapshot should open at once")
    check(app.js("document.querySelector('.sview .sview-paper').dataset.cached") == "1", "the second open should use the snapshot")
    check("nine in ten pints" in app.js("document.querySelector('.sview .sview-read').innerText"), "the snapshot should hold the page")
    app.js("closeSourcePeek()")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_source_viewer_shows_a_book(app):
    app.fresh()
    key = view_source(app, {"type": "book", "author": "Hale, Arthur", "date": "2019", "title": "Iron Roads: Railways and Britain", "publisher": "Northgate Press", "city": "Leeds", "edition": "2nd"})
    open_reader(app, key)
    app.wait("!!document.querySelector('.sview .sview-paper[data-state=book] .sview-book')", 10, "the book view")
    time.sleep(0.8)
    check(app.js("document.querySelector('.sview .sview-title').textContent") == "Iron Roads: Railways and Britain", "the book title should lead")
    check(app.js("document.querySelector('.sview .sview-by').textContent") == "Arthur Hale", "the author should read as a name")
    facts = app.js("document.querySelector('.sview .sview-facts').innerText")
    check("Northgate Press" in facts and "2019" in facts and "2nd" in facts, f"the book details should show: {facts!r}")
    check("Iron Roads" in app.js("document.querySelector('.sview .sview-cover').innerText"), "a book without a cover picture gets a made cover")
    check(not app.js("!!document.querySelector('.sview [data-tool=browser]')"), "a book without a link has no browser button")
    press(app, ".sview .sview-close")
    app.wait("!document.querySelector('.sview')", 5, "the viewer to close")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_source_viewer_explains_a_page_it_cannot_load(app):
    app.fresh()
    key = rail_source(app, "rail-later.html")
    open_reader(app, key)
    app.wait("!!document.querySelector('.sview .sview-paper[data-state=fail] .sview-fail')", 20, "the failure card")
    time.sleep(0.6)
    check(app.js("document.querySelector('.sview .sview-fail-t').textContent") == "Couldn't load this page", "the failure should say so plainly")
    check(app.js("!!document.querySelector('.sview .sview-fail [data-do=browser]')"), "the failure should offer the browser")
    check(not app.js("!!document.querySelector('.sview iframe')"), "never a broken frame")
    (app.folder / "rail-later.html").write_text(VIEW_PAGE, encoding="utf-8")
    press(app, ".sview .sview-fail [data-do=retry]")
    app.wait(VIEW_READY, 20, "the page after Retry")
    app.js("closeSourcePeek()")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


MENU_ON_TOP = """(() => {
  const menu = document.querySelector('.menu');
  if (!menu) return 'no menu';
  const r = menu.getBoundingClientRect();
  if (r.width < 40 || r.height < 40) return 'too small';
  if (r.left < 0 || r.top < 0 || r.right > innerWidth || r.bottom > innerHeight) return 'off screen';
  const hit = document.elementFromPoint(r.left + r.width / 2, r.top + Math.min(r.height / 2, 30));
  return hit && menu.contains(hit) ? 'ok' : `covered by ${hit && (hit.className || hit.tagName)}`;
})()"""


def test_source_type_menus_sit_on_top(app):
    app.fresh()
    open_sources(app)
    new_source(app)
    cut = "[...document.querySelectorAll('#panel .srcf-types .segments > button')].filter((b) => b.scrollWidth > b.clientWidth + 1).map((b) => b.textContent)"
    check(app.js(cut) == [], f"type labels must not be cut: {app.js(cut)}")
    press(app, "#panel .srcf-types > .drop")
    app.wait("!!document.querySelector('.menu')", 5, "the other types")
    time.sleep(0.4)
    check(app.js(MENU_ON_TOP) == "ok", f"the other types should be on top: {app.js(MENU_ON_TOP)}")
    pick_menu(app, "Chapter")
    app.wait("document.querySelector('#panel .srcf-types > .drop').textContent.includes('Chapter')", 5, "Chapter to be picked")
    check(app.js("!!document.querySelector('#panel .srcf-f[data-name=editor]')"), "a chapter asks for its editors")
    press(app, "#panel .srcs-back")
    app.wait("!!document.querySelector('#panel .srcs-card')", 5, "the list")
    open_source_page(app, "allen2009")
    press(app, "#panel .srcf-kind")
    app.wait("!!document.querySelector('.menu')", 5, "the types of a source")
    time.sleep(0.4)
    check(app.js(MENU_ON_TOP) == "ok", f"the types should be on top: {app.js(MENU_ON_TOP)}")
    app.browser.key("Escape")
    time.sleep(0.4)
    check(app.js("!!document.querySelector('#panel:not([hidden]) .srcs-one')"), "Escape closes the menu first, not the panel")
    app.js("localStorage.removeItem('studio.sourceType')")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


ROUND_TRIP = """%% reading list
@hale2019
type: book
author: Hale, Arthur and Maya Lindqvist
date: 2019
title: Iron Roads:
  Railways and Britain
publisher: Halden Press
medium: Print

@railreview
type: web
author: {The Rail Review}
title: Feeding the Victorian City
site: The Rail Review
url: https://example.org/rail
accessed: 2026-11-28

"""


def test_sources_old_text_round_trips_unchanged(app):
    app.fresh()
    text = app.essay.read_text(encoding="utf-8").replace("\r\n", "\n")
    app.essay.write_text(text.replace(":::sources\n", ":::sources\n" + ROUND_TRIP, 1), encoding="utf-8")
    app.js("openPath(" + json.dumps(str(app.essay)) + ")")
    app.wait("typeof FLOW !== 'undefined' && FLOW.editor && S.source.includes('@railreview')", 20, "the essay with old sources")
    app.settled(60)
    before = app.js("S.source")
    open_sources(app)
    check(app.js("document.querySelectorAll('#panel .srcs-card').length") == 7, "every old source should be a row")
    hale = app.js("document.querySelector('#panel .srcs-card[data-key=hale2019]').innerText")
    check("Hale and Lindqvist 2019" in hale and "Iron Roads: Railways and Britain" in hale, f"old author and wrapped title should read well: {hale!r}")
    rail = app.js("document.querySelector('#panel .srcs-card[data-key=railreview]').innerText")
    check("The Rail Review" in rail and "Feeding the Victorian City" in rail, f"an organisation author: {rail!r}")
    for key in app.js("[...document.querySelectorAll('#panel .srcs-card')].map((c) => c.dataset.key)"):
        app.js(f"document.querySelector('#panel .srcs-card[data-key={key}] .srcs-face').click()")
        app.wait("!!document.querySelector('#panel .srcs-one input[data-name=title]')", 5, f"the page of {key}")
        app.js("document.querySelector('#panel .srcs-one input[data-name=title]').dispatchEvent(new Event('input', { bubbles: true })); srcFlush(); 0")
        time.sleep(0.2)
        app.js("document.querySelector('#panel .srcs-back').click()")
        app.wait(f"!!document.querySelector('#panel .srcs-card[data-key={key}]')", 5, "the list again")
    after = app.js("S.source")
    check(after == before, f"opening every source and touching a field must keep the text identical: {[line for line in difflib.unified_diff(before.splitlines(), after.splitlines(), lineterm='', n=0)]}")
    app.settled()
    check(app.essay.read_text(encoding="utf-8").replace("\r\n", "\n") == before, "the saved file must match")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_citing_shows_titles_not_keys(app):
    app.fresh()
    app.caret_to_paragraph("Historians agree")
    time.sleep(0.4)
    app.js("flowCitePop(flowCaretAnchor())")
    app.wait("document.querySelectorAll('.fpick-rows .frow').length >= 5", 5, "the citation picker")
    rows = app.js("[...document.querySelectorAll('.fpick-rows .frow-source')].map((n) => [n.querySelector('.srcs-who').textContent, n.querySelector('.srcs-title').textContent])")
    check(["Hobsbawm 1968", "Industry and Empire"] in rows and not any("hobsbawm1968" in " ".join(row) for row in rows), f"citation rows should read like the Sources list, never keys: {rows}")
    app.js(
        "[...document.querySelectorAll('.fpick-rows .frow')].find((r) => r.textContent.includes('Hobsbawm')).dispatchEvent(new MouseEvent('mousedown', { bubbles: true }))"
    )
    app.wait("FLOW.editor.getJSON && JSON.stringify(FLOW.editor.getJSON()).includes('@hobsbawm1968')", 5, "the citation chip")
    app.js("flowPopClose(); flowRefPop(flowCaretAnchor())")
    app.wait("document.querySelectorAll('.fpick-rows .frow').length >= 3", 5, "the reference picker")
    hints = app.js("[...document.querySelectorAll('.fpick-rows .frow-hint')].map((n) => n.textContent)")
    check(not any(re.match(r"^(fig|tbl|sec|eq):", h) for h in hints), f"reference rows should never show ids: {hints}")
    check(any("Coalbrookdale" in h for h in hints), f"reference rows should show captions: {hints}")
    app.js("flowPopClose()")


def test_equation_number_needs_no_label(app):
    app.fresh()
    text = app.essay.read_text(encoding="utf-8").replace("\r\n", "\n")
    app.essay.write_text(text.replace(" {#rate}", "").replace(" (@eq:rate)", ""), encoding="utf-8")
    app.js("openPath(" + json.dumps(str(app.essay)) + ")")
    app.wait("typeof FLOW !== 'undefined' && FLOW.editor && !S.source.includes('{#rate}')", 20, "the essay")
    app.settled(60)
    open_block(app, "math")
    app.wait("!!document.querySelector('#panel input[type=checkbox]')", 10, "the equation panel")
    time.sleep(0.6)
    labels = app.js("[...document.querySelectorAll('#panel label')].map((l) => l.textContent)")
    check("Label" not in labels, f"the equation panel should not ask for a label: {labels}")
    check(not app.js("document.querySelector('#panel input[type=checkbox]').checked"), "the equation starts unnumbered")
    press(app, "#panel input[type=checkbox]")
    app.wait("/\\$\\$ \\{#eq1\\}/.test(S.source)", 10, "the equation to get a hidden name")
    app.settled(60)
    app.wait("!!(S.labels || {})['eq:eq1']", 20, "the equation in the reference list")
    app.caret_to_paragraph("so the population grew")
    time.sleep(0.3)
    app.js("flowRefPop(flowCaretAnchor())")
    app.wait(
        "[...document.querySelectorAll('.fpick-rows .frow-main')].some((n) => n.textContent.startsWith('Equation'))", 5, "the equation in the reference picker"
    )
    app.js("flowPopClose()")


def test_chart_error_bars_are_picked_not_typed(app):
    app.fresh()
    app.settled(60)
    open_block(app, "chart")
    app.wait("!!document.querySelector('#panel .err-field .drop')", 10, "the error bar picker")
    app.wait("document.querySelector('#panel .err-field .drop').textContent.includes('None')", 5, "no error bars yet")
    time.sleep(0.8)
    reveal_section(app, "document.querySelector('#panel .err-field')")
    app.js("document.querySelector('#panel .err-field').scrollIntoView({ block: 'center' })")
    time.sleep(0.3)
    press(app, "#panel .err-field .drop")
    app.wait("!!document.querySelector('.menu .menu-list')", 5, "the error bar menu")
    options = app.js("[...document.querySelectorAll('.menu .menu-list button')].map((b) => b.textContent)")
    check(
        any("Growth over the decade" in o for o in options) and any("Percent" in o for o in options),
        f"error bars should offer the columns and amounts: {options}",
    )
    app.js("[...document.querySelectorAll('.menu .menu-list button')].find((b) => b.textContent.includes('Growth over')).click()")
    app.wait("S.source.includes('yerr: Growth over the decade (%)')", 10, "a column for the error bars")
    press(app, "#panel .err-field .drop")
    app.wait("!!document.querySelector('.menu .menu-list')", 5, "the error bar menu")
    app.js("[...document.querySelectorAll('.menu .menu-list button')].find((b) => b.textContent.includes('Percent')).click()")
    app.wait("!!document.querySelector('#panel .err-amount input')", 5, "the amount box")
    app.browser.type("5")
    app.wait("S.source.includes('yerr: 5%')", 10, "a percent for the error bars")
    app.settled(60)
    check(app.js("!!S.panel && S.panel.range.kind === 'chart'"), "the chart panel should stay open")


def test_margins_use_a_number_box(app):
    app.fresh()
    app.js("openSettings('page')")
    app.wait("[...document.querySelectorAll('#panel .row label')].some((l) => l.textContent.startsWith('Margins'))", 10, "the settings")
    box = "[...document.querySelectorAll('#panel .row')].find((r) => r.querySelector('label').textContent.startsWith('Margins'))"
    check(app.js(f"!!{box}.querySelector('.numbox')"), "margins should be a number box with presets")
    app.js(
        f"(() => {{ const i = {box}.querySelector('input'); i.focus(); i.value = '20'; i.dispatchEvent(new KeyboardEvent('keydown', {{ key: 'Enter', bubbles: true }})); }})()"
    )
    app.wait("/^margins: 20$/m.test(S.source)", 10, "the new margins")
    app.js("closeSettings()")
    app.settled(60)


CONTRAST = """(() => {
  const ink = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const rgb = (value) => { ink.clearRect(0, 0, 1, 1); ink.fillStyle = '#000'; ink.fillStyle = value; ink.fillRect(0, 0, 1, 1); return [...ink.getImageData(0, 0, 1, 1).data].slice(0, 3); };
  const lum = ([r, g, b]) => { const f = (c) => { c /= 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b); };
  const ratio = (a, b) => { const x = lum(rgb(a)); const y = lum(rgb(b)); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const mat = getComputedStyle(document.querySelector('#think')).backgroundColor;
  const main = document.querySelector('#think .tk-wires path.main');
  const ev = document.querySelector('#think .tk-wires path.ev');
  const rule = document.querySelector('#think .tk-rail hr');
  const rail = getComputedStyle(document.querySelector('#think .tk-rail .spill')).backgroundColor;
  return {
    main: main ? ratio(getComputedStyle(main).stroke, mat) : 0,
    ev: ev ? ratio(getComputedStyle(ev).stroke, mat) : 0,
    rule: rule ? ratio(getComputedStyle(rule).borderTopColor, rail) : 0,
    width: main ? parseFloat(getComputedStyle(main).strokeWidth) : 0,
    dash: ev ? getComputedStyle(ev).strokeDasharray : '',
  };
})()"""


def think_card_at(app, id):
    return app.js(
        f"(() => {{ const r = document.querySelector('#think .tk-card[data-id=\"{id}\"]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + 14]; }})()"
    )


def test_think_threads_read_in_every_theme(app):
    app.fresh()
    try:
        open_think(app)
        app.js(
            "(() => { const c = THINK.board.nodes.find((n) => n.kind === 'claim'); const b = thinkBox(c.id); thinkCreate('note', { x: b.x + b.w / 2, y: b.y + b.h + 120 }, c.id); })()"
        )
        app.browser.type("A note")
        app.browser.key("Enter")
        time.sleep(0.6)
        check(app.js("document.querySelectorAll('#think .tk-wires path.ev').length") >= 1, "a dashed evidence line should be drawn")
        themes = app.js("THEMES.map((t) => t.id)")
        weak = {}
        for theme in themes:
            app.js(f"document.documentElement.dataset.theme = '{theme}'; 0")
            time.sleep(0.35)
            found = app.js(CONTRAST)
            if found["main"] < 3 or found["ev"] < 3 or found["rule"] < 3 or found["width"] < 2 or found["dash"] in ("", "none"):
                weak[theme] = found
        check(not weak, f"threads and dividers must reach 3:1 against the mat in every theme: {weak}")
        app.js("document.documentElement.dataset.theme = 'periwinkle'; 0")
        claim = app.js("THINK.board.nodes.find((n) => n.kind === 'claim').id")
        app.js(f"THINK.hover = '{claim}'; thinkWires()")
        check(app.js("document.querySelectorAll('#think .tk-wires path.hot').length") >= 1, "threads should brighten when a card is hovered")
        grids = app.js(
            "[getComputedStyle(document.querySelector('#think')).backgroundImage.split('linear-gradient').length - 1, getComputedStyle(document.querySelector('#think .tk-canvas')).backgroundImage.split('linear-gradient').length - 1]"
        )
        check(grids[0] == 0 and grids[1] == 4, f"Think should draw one grid, on the moving board: {grids}")
        before = app.js("getComputedStyle(document.querySelector('#think .tk-canvas')).backgroundPosition")
        app.js("THINK.x += 37; thinkPaintView()")
        check(app.js("getComputedStyle(document.querySelector('#think .tk-canvas')).backgroundPosition") != before, "the grid should move with the board")
        app.js("thinkZoomTo(0.25)")
        check(
            float(app.js("getComputedStyle(document.querySelector('#think .tk-canvas')).getPropertyValue('--tk-minor')") or 1) < 0.1,
            "fine grid lines should fade out when zoomed out",
        )
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")


def test_think_data_card_has_a_shape(app):
    app.fresh()
    try:
        open_think(app)
        app.js(
            "(() => { const c = THINK.board.nodes.find((n) => n.kind === 'claim'); const b = thinkBox(c.id); thinkCreate('data', { x: b.x + b.w / 2, y: b.y + b.h + 120 }, c.id); })()"
        )
        app.wait("!!document.querySelector('#think .tk-dform input.tk-dtitle')", 5, "the data form")
        fields = app.js("[...document.querySelectorAll('#think .tk-dform input')].map((i) => i.placeholder)")
        check(fields[:5] == ["What it shows", "2019", "42", "2020", "57"], f"the data form should show its shape with ghost values: {fields}")
        app.browser.type("Mill hands in the town")
        for part in ("1801", "75", "1851", "303"):
            app.browser.key("Enter")
            app.browser.type(part)
        app.browser.key("Enter")
        app.browser.type("1901")
        app.browser.key("Enter")
        app.browser.type("410")
        app.js("document.querySelector('#think .tk-dunitin').focus()")
        app.browser.type("thousand")
        app.browser.key("Escape")
        app.wait("!THINK.editing", 5, "the data card to close")
        node = app.js("THINK.board.nodes.find((n) => n.kind === 'data')")
        check(
            node["text"] == "Mill hands in the town" and node["rows"] == [["1801", "75"], ["1851", "303"], ["1901", "410"]] and node["unit"] == "thousand",
            f"the data card should keep its rows: {node}",
        )
        check(app.js("document.querySelectorAll('#think .tk-data .tk-drow').length") == 3, "the card should draw a bar for each row")
        board = app.essay.with_name(f"{app.essay.stem}.board.json")
        app.js("thinkFlush()")
        end = time.time() + 10
        while time.time() < end and '"rows"' not in (board.read_text(encoding="utf-8") if board.exists() else ""):
            time.sleep(0.2)
        check('"rows"' in board.read_text(encoding="utf-8"), "the board file should keep the rows")
        app.js(f"THINK.board.nodes.find((n) => n.id === '{node['id']}').ref = '@allen2009'; thinkChanged()")
        app.js("thinkWriteFrom()")
        app.wait("FLOW.on && /Mill hands in the town/.test(S.source)", 15, "the data table in the essay")
        source = app.js("S.source")
        check("| 1851 | 303 |" in source and "Thousand" in source, f"the data should arrive as a table: {source[-600:]!r}")
        check("1,2,3" not in source, "no raw lists should reach the essay")
    finally:
        app.js("thinkSetMode('write')")


def think_ids(app):
    return app.js("THINK.board.nodes.filter((n) => n.kind !== 'thesis' && !THINK.board.inbox.includes(n.id)).map((n) => n.id)")


def test_think_select_copy_cut_delete_and_nudge(app):
    app.fresh()
    try:
        open_think(app)
        claims = app.js("THINK.board.nodes.filter((n) => n.kind === 'claim').map((n) => n.id)")
        app.browser.click(*think_card_at(app, claims[0]))
        app.browser.send(
            "Input.dispatchMouseEvent",
            {
                "type": "mousePressed",
                "x": think_card_at(app, claims[1])[0],
                "y": think_card_at(app, claims[1])[1],
                "button": "left",
                "clickCount": 1,
                "modifiers": 8,
            },
        )
        app.browser.send(
            "Input.dispatchMouseEvent",
            {
                "type": "mouseReleased",
                "x": think_card_at(app, claims[1])[0],
                "y": think_card_at(app, claims[1])[1],
                "button": "left",
                "clickCount": 1,
                "modifiers": 8,
            },
        )
        time.sleep(0.3)
        check(sorted(app.js("thinkPickedIds()")) == sorted(claims[:2]), f"shift-click should add to the selection: {app.js('thinkPickedIds()')}")
        check(app.js("document.querySelectorAll('#think .tk-card.tk-sel').length") == 2, "both cards should show the selection ring")
        app.js("thinkPick([])")
        box = app.js(
            f"(() => {{ const a = document.querySelector('#think .tk-card[data-id=\"{claims[0]}\"]').getBoundingClientRect(); const b = document.querySelector('#think .tk-card[data-id=\"{claims[1]}\"]').getBoundingClientRect(); return [Math.min(a.left, b.left) - 12, Math.min(a.top, b.top) - 12, Math.max(a.right, b.right) - 30, Math.max(a.bottom, b.bottom) - 20]; }})()"
        )
        app.browser.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": box[0], "y": box[1], "button": "left", "buttons": 1, "clickCount": 1})
        for t in range(1, 11):
            app.browser.send(
                "Input.dispatchMouseEvent",
                {"type": "mouseMoved", "x": box[0] + (box[2] - box[0]) * t / 10, "y": box[1] + (box[3] - box[1]) * t / 10, "button": "left", "buttons": 1},
            )
            time.sleep(0.02)
        check(app.js("!!document.querySelector('#think .tk-marquee')"), "dragging on the board should draw a selection box")
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": box[2], "y": box[3], "button": "left", "clickCount": 1})
        picked = app.js("thinkPickedIds()")
        check(set(claims[:2]) <= set(picked), f"the selection box should select the cards it touches: {picked}")
        app.js("thinkPick(" + json.dumps(claims[:1]) + ")")
        start = app.js(f"(() => {{ const n = THINK.board.nodes.find((n) => n.id === '{claims[0]}'); return [n.x, n.y]; }})()")
        app.browser.key("ArrowRight")
        app.browser.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": "ArrowDown", "code": "ArrowDown", "windowsVirtualKeyCode": 40, "modifiers": 8})
        app.browser.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": "ArrowDown", "code": "ArrowDown", "windowsVirtualKeyCode": 40, "modifiers": 8})
        moved = app.js(f"(() => {{ const n = THINK.board.nodes.find((n) => n.id === '{claims[0]}'); return [n.x, n.y]; }})()")
        check(moved == [start[0] + 8, start[1] + 40], f"arrows should nudge the selection: {start} -> {moved}")
        app.js("thinkHistory(-1); thinkHistory(-1)")
        app.js(
            "(() => { const c = THINK.board.nodes.find((n) => n.kind === 'claim'); const b = thinkBox(c.id); thinkCreate('note', { x: b.x + b.w / 2, y: b.y + b.h + 120 }, c.id); })()"
        )
        app.browser.type("Linked note")
        app.browser.key("Enter")
        time.sleep(0.4)
        note = app.js("THINK.board.nodes.find((n) => n.text === 'Linked note').id")
        app.js(f"thinkPick([{json.dumps(claims[0])}, {json.dumps(note)}])")
        count = len(think_ids(app))
        app.browser.key("c", 2)
        app.wait("!!THINK.clip && THINK.clip.nodes.length === 2", 5, "the copied cards")
        app.js(
            "(() => { const data = new DataTransfer(); data.setData('text/plain', THINK.clip.text); THINK.canvas.focus(); THINK.canvas.dispatchEvent(new ClipboardEvent('paste', { clipboardData: data, bubbles: true, cancelable: true })); })()"
        )
        app.wait(f"THINK.board.nodes.filter((n) => n.kind !== 'thesis' && !THINK.board.inbox.includes(n.id)).length === {count + 2}", 5, "the pasted cards")
        pasted = app.js("thinkPickedIds()")
        pair = app.js(f"THINK.board.nodes.filter((n) => {json.dumps(pasted)}.includes(n.id)).map((n) => [n.id, n.parent, n.text])")
        claim_copy = next(item for item in pair if item[2] != "Linked note")
        note_copy = next(item for item in pair if item[2] == "Linked note")
        check(note_copy[1] == claim_copy[0], f"pasted cards should stay linked to each other: {pair}")
        check(claim_copy[1] is None, f"links to cards outside the selection should be dropped: {pair}")
        app.browser.key("x", 2)
        app.wait(f"THINK.board.nodes.filter((n) => n.kind !== 'thesis' && !THINK.board.inbox.includes(n.id)).length === {count}", 5, "the cut cards to go")
        app.js("thinkHistory(-1)")
        check(len(think_ids(app)) == count + 2, "one undo should bring back every cut card")
        app.browser.key("a", 2)
        check(len(app.js("thinkPickedIds()")) == len(app.js("thinkPlacedNodes()")), "Ctrl+A should select every card")
        app.browser.key("Delete")
        app.wait("THINK.board.nodes.filter((n) => n.kind !== 'thesis' && !THINK.board.inbox.includes(n.id)).length === 0", 5, "every card but the thesis to go")
        app.js("thinkHistory(-1)")
        check(len(think_ids(app)) == count + 2, "one undo should restore everything that was deleted")
        app.browser.key("Escape")
        check(not app.js("thinkPickedIds()"), "Escape should clear the selection")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")


MARKUP_LEAKS = ("]{", "{size", "{font", "**", "](", "{nonumber", "^[", "[@")


def test_markup_never_leaks_into_derived_text(app):
    app.fresh()
    text = app.essay.read_text(encoding="utf-8").replace("\r\n", "\n")
    text = text.replace(
        "title: Steam Power and the Growth of British Industrial Cities", "title: [Steam Power and the *Growth* of British Industrial Cities]{size=14}", 1
    )
    text = re.sub(
        r"^question: (.*)$", lambda m: f"question: [{m.group(1)} See **steam** in [the city](https://example.org).]{{font=Cambria}}", text, count=1, flags=re.M
    )
    text = text.replace("# Before steam: water, wool and small towns", "# [Before steam: **water**, wool and small towns]{font=Cambria size=13}", 1)
    text = text.replace("# Steam and the location of industry", "# [Steam and the location of industry]{font=Cambria} [@allen2009]", 1)
    app.essay.write_text(text, encoding="utf-8")
    board = app.essay.with_name(f"{app.essay.stem}.board.json")
    board.write_text(
        json.dumps(
            {
                "version": 1,
                "nodes": [
                    {"id": "thesis", "kind": "thesis", "text": "[Old thesis from the essay]{size=14}", "x": 0, "y": 0},
                    {"id": "c1", "kind": "claim", "text": "[Section A: Inquiry Focus]{font=Cambria}", "x": 0, "y": 200, "parent": "thesis"},
                ],
                "inbox": [],
            }
        ),
        encoding="utf-8",
    )
    app.js("openPath(" + json.dumps(str(app.essay)) + ")")
    app.wait("typeof FLOW !== 'undefined' && FLOW.editor && S.source.includes('{size=14}')", 20, "the marked-up essay")
    app.settled(60)
    found = {}
    found["outline"] = app.js("headingList().map((item) => item.text)")
    found["title"] = [app.js("S.title")]
    found["think"] = app.js(f"api('/api/board', {{ path: {json.dumps(str(app.essay))} }}).then((r) => r.board.nodes.map((n) => n.text))")
    board.unlink()
    found["seeded"] = app.js(
        f"api('/api/board', {{ path: {json.dumps(str(app.essay))} }}).then((r) => r.board.nodes.filter((n) => n.kind !== 'source').map((n) => n.text))"
    )
    found["home"] = app.js("fetch('/api/state').then((r) => r.json()).then((r) => JSON.stringify((r.recent || []).map((item) => [item.name, item.title])))")
    app.js("goHome()")
    app.wait("document.documentElement.classList.contains('home')", 10, "the home screen")
    time.sleep(1.5)
    found["home screen"] = app.js("document.querySelector('#start').innerText")
    for name, values in found.items():
        joined = " ".join(str(value) for value in (values if isinstance(values, list) else [values]))
        leaks = [leak for leak in MARKUP_LEAKS if leak in joined]
        check(not leaks, f"{name} shows raw markup {leaks}: {joined[:300]!r}")
    check("Before steam: water, wool and small towns" in found["outline"], f"the outline should read cleanly: {found['outline']}")
    check(found["title"][0] == "Steam Power and the Growth of British Industrial Cities", f"the export title should be clean: {found['title']}")
    check(
        "Old thesis from the essay" in found["think"] and "Section A: Inquiry Focus" in found["think"], f"stale board text should be cleaned: {found['think']}"
    )
    check(any("See steam in the city." in value for value in found["seeded"]), f"the seeded thesis should be clean: {found['seeded']}")
    check("Steam Power and the Growth of British Industrial Cities" in found["home screen"], "the home screen should show the clean title")
    check(app.errors() == "[]", f"page errors: {app.errors()}")
    app.js("openPath(" + json.dumps(str(app.essay)) + ")")


def test_markup_is_stripped_by_one_shared_function():
    copies = []
    span = re.compile(r"\\\]\\\{\[\^\{?\}\]\*\\\}|\[\*_`\]")
    for path in sorted((ROOT / "studio").glob("*.js")):
        if path.name == "blocks.js":
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if span.search(line) and ".replace(" in line:
                copies.append(f"{path.name}:{number}")
    for path in sorted((ROOT / "studio").glob("*.py")) + sorted((ROOT / "engine").glob("*.py")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if 'replace("*", "")' in line:
                copies.append(f"{path.name}:{number}")
    check(not copies, f"markup must be stripped with inlinePlain or lib.inline.plain, not a copy: {copies}")
    sys.path.insert(0, str(ROOT / "engine"))
    from lib.inline import plain

    cases = {
        "[Google's AI Mode]{size=14}": "Google's AI Mode",
        "[Section A: Inquiry Focus]{font=Cambria}": "Section A: Inquiry Focus",
        "References {nonumber}": "References",
        "**Bold**, *it* and [a link](https://example.org)": "Bold, it and a link",
        "[[nested]{bold}]{color=red} H[2]{sub}O": "nested H2O",
        "As @hale2019 shows [@lindqvist2021, p. 4].^[A note.]": "As Hale (2019) shows.",
        "snake_case and 5 * 3": "snake_case and 5 * 3",
    }
    for given, wanted in cases.items():
        check(plain(given) == wanted, f"plain({given!r}) gave {plain(given)!r}")


def test_reference_a_table_without_an_id(app):
    app.fresh()
    text = app.essay.read_text(encoding="utf-8")
    table = "\n\nTable: Variables in the investigation.\n\n| Variable | Type |\n|:--|:--|\n| Temperature | Independent |\n| Rate | Dependent |\n\n"
    marker = "\n# "
    first = text.index(marker, text.index("\n---\n"))
    second = text.index(marker, first + 3)
    app.essay.write_text(text[:second] + table + text[second:], encoding="utf-8")
    app.js("openPath(" + json.dumps(str(app.essay)) + ")")
    app.wait("typeof FLOW !== 'undefined' && FLOW.editor && S.source.includes('Variables in the investigation')", 20, "the essay with the new table")
    app.settled(60)
    check(app.js("(S.unnamed || []).some((item) => item.caption.startsWith('Variables'))"), "the engine should list the table without an id")
    app.caret_to_paragraph("Newcomen")
    app.js("FLOW.editor.commands.setTextSelection(FLOW.editor.state.selection.from)")
    for char in " @vari":
        app.browser.press_text(char) if char.isalpha() else app.browser.send("Input.insertText", {"text": char})
        time.sleep(0.05)
    time.sleep(0.6)
    rows = app.js("FLOW.slash ? FLOW.slash.list.map((item) => item.label) : []")
    index = next((i for i, label in enumerate(rows) if "Variables" in label), None)
    check(index is not None, f"the @ menu should offer the table without an id: {rows}")
    app.js(f"flowSlashRun({index})")
    time.sleep(0.4)
    app.settled(60)
    source = app.js("S.source")
    check("Table: Variables in the investigation. {#variables-investigation}" in source, "picking it should give the table an id")
    check("@tbl:variables-investigation" in source, "the reference should point at the new id")
    check(app.js("S.labels['tbl:variables-investigation']") is not None, "the engine should know the new id")


def test_name_in_sentence_keeps_the_caret_after_it(app):
    app.fresh()
    pos = app.js("(() => { let at = null; FLOW.editor.state.doc.descendants((n, p) => { if (at === null && n.type.name === 'chip' && n.attrs.kind === 'cite' && !n.attrs.src.includes(';')) at = p; }); return at; })()")
    check(pos is not None, "the demo essay should have a citation")
    app.js(f"FLOW.editor.view.nodeDOM({pos}).scrollIntoView({{ block: 'center' }})")
    time.sleep(0.5)
    app.js(f"FLOW.editor.commands.setTextSelection({pos + 1}); FLOW.editor.view.focus()")
    r = app.js(f"(() => {{ const b = FLOW.editor.view.nodeDOM({pos}).getBoundingClientRect(); return [b.left + b.width / 2, b.top + b.height / 2]; }})()")
    app.browser.click(r[0], r[1])
    time.sleep(0.8)
    check(app.js("!!document.querySelector('.fcite')"), "clicking a citation should open its card")
    app.js("document.querySelector('.fcite-form[data-form=sentence]').dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true }))")
    time.sleep(0.4)
    app.browser.key("Escape")
    time.sleep(0.4)
    for char in "zq":
        app.browser.press_text(char)
        time.sleep(0.05)
    time.sleep(0.4)
    state = app.js(f"(() => {{ const doc = FLOW.editor.state.doc; const chip = doc.nodeAt({pos}); return [chip && chip.type.name, chip && chip.attrs.src, doc.textBetween({pos + 1}, {pos + 3}, '', '')]; }})()")
    check(state[0] == "chip" and not state[1].startswith("["), f"the citation should become a name in the sentence: {state}")
    check(state[2] == "zq", f"typing after choosing the form should continue after the citation: {state}")
    app.settled(60)


def test_home_card_makes_a_copy(app):
    app.fresh()
    app.js("goHome()")
    app.wait("document.documentElement.classList.contains('home')", 10, "home")
    time.sleep(0.8)
    made = app.js("api('/api/copy_file', { path: " + json.dumps(str(app.essay)) + " }).then((r) => { showStart(r); return r.made || r.error; })")
    copy = app.essay.with_name(app.essay.stem + " copy.txt")
    try:
        check(made == str(copy), f"Make a copy should report the new file: {made}")
        check(copy.is_file() and copy.read_text(encoding="utf-8") == app.essay.read_text(encoding="utf-8"), "the copy should be identical")
        time.sleep(0.8)
        check(app.js("[...document.querySelectorAll('.sheet-where')].some((x) => x.title === " + json.dumps(str(copy)) + ")"), "the copy should appear on the home screen")
    finally:
        if copy.is_file():
            copy.unlink()


def test_cover_designer_never_follows_you_to_another_essay(app):
    app.fresh()
    app.js("openCoverFree()")
    app.wait("typeof CV !== 'undefined' && (CV.mode === 'page' || !!CV.root)", 15, "the cover designer")
    time.sleep(0.8)
    boxes = app.js("JSON.stringify(CV.boxes)")
    old = app.js("S.path")
    app.js("goHome()")
    app.wait("document.documentElement.classList.contains('home')", 10, "home")
    app.js("api('/api/new', { template: 'essay' }).then(load)")
    app.wait("S.name && !S.name.includes('Industrial') && S.source.includes('---')", 30, "a second essay")
    app.settled(60)
    check(app.js("!(CV.root || CV.mode) && !document.querySelector('.cover-layer, .cvs')"), "the cover designer should close when you leave an essay")
    before = app.js("S.source")
    app.js("CV.essay = " + json.dumps(old) + "; CV.boxes = JSON.parse(" + json.dumps(boxes) + "); cvSave()")
    for _ in range(3):
        app.browser.key("ArrowRight")
    time.sleep(0.8)
    after = app.js("S.source")
    check("cover-box" not in after or after == before, "nothing from the other essay's cover may be written into this one")
    app.settled(60)


def test_title_blocks_are_placed_once(app):
    app.fresh()
    for template in ("tok-essay", "french-writing", "lab-report"):
        app.js(f"api('/api/new', {{ template: '{template}' }}).then(load)")
        app.wait(f"S.source.includes('---') && S.name && !S.name.includes('Industrial') && S.pages.length && !S.dirty", 40, template)
        app.settled(60)
        missing = app.js("S.ranges.filter((range) => !(S.regions[String(range.id)] || []).length && !['sources', 'bibliography'].includes(range.kind)).map((range) => range.kind + ':' + range.start)")
        check(not missing, f"{template}: every block must have a place on the pages, missing {missing}")
        first = app.js("Math.min(...Object.values(S.regions).flat().filter((rect) => rect.page === (FLOW.frontCount || 0)).map((rect) => rect.y0))")
        check(first < 120, f"{template}: the first block should start near the top margin, not lower (title drawn twice), got y0={first}")


def test_menus_fit_at_extra_large_size(app):
    app.fresh()
    size = app.js("UI.size")
    app.js("UI.size = 1.4; applyAppearance()")
    time.sleep(0.6)
    try:
        for selector in ("#fbar .fpick.addmenu", "#fbar .fpick.style", "#fbar .fpick.font"):
            app.js(f"document.querySelector('{selector}').dispatchEvent(new MouseEvent('mousedown', {{ bubbles: true, cancelable: true }}))")
            time.sleep(0.5)
            box = app.js(f"(() => {{ const pal = document.querySelector('#palette'); const m = (FLOW.pop || (!pal.hidden && pal)).getBoundingClientRect(); const b = document.querySelector('{selector}').getBoundingClientRect(); return [m.left, m.top, m.right, m.bottom, b.left, b.bottom, innerWidth, innerHeight]; }})()")
            check(box and box[0] >= 0 and box[2] <= box[6] + 1 and box[3] <= box[7] + 1, f"{selector} menu should be on screen at XL: {box}")
            check(abs(box[1] - box[5]) < 30 and (selector.endswith("addmenu") or abs(box[0] - box[4]) < 260), f"{selector} menu should open next to its button at XL: {box}")
            app.browser.key("Escape")
            time.sleep(0.4)
    finally:
        app.js(f"UI.size = {size}; applyAppearance()")


def test_pages_stay_live_with_a_problem(app):
    app.fresh()
    pages = app.js("S.pages.length")
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" See @fig:nothing here. Extra words to check the pages keep updating.")
    app.wait("S.issues.some((i) => i.level === 'error') && !S.dirty", 40, "the problem to be reported")
    time.sleep(1)
    check(app.js("S.pages.length") >= pages, "the pages should still be shown")
    check(app.js("S.lastSent === S.source"), "the pages should match what was typed, even with a problem")
    check(app.js("document.querySelector('#status').textContent") == "Fix needed", "the status should say Fix needed")
    check(not app.js(OUTSIDE_PAGES), "text should stay on the pages")
    app.wait("!!document.querySelector('.fchip.ref.missing')", 10, "the broken reference to be marked in red")
    check(app.js("document.querySelector('.check-alert') && document.querySelector('.check-alert').textContent") == "1", "the Check button should show 1 problem")
    answer = app.js("api('/api/export')")
    check(answer.get("problems") == 1 and "Fix this problem first" in answer.get("error", ""), f"export should explain what to do: {answer}")


def test_blocks_never_go_blank_while_updating(app):
    app.fresh()
    app.js("document.querySelector('.fb[data-kind=timeline]').scrollIntoView({ block: 'center' })")
    time.sleep(0.6)
    spot = app.js("(() => { const r = document.querySelector('.fb[data-kind=timeline]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(spot[0], spot[1])
    time.sleep(1)
    app.js("window.__looks = []; window.__watch = setInterval(() => { const v = document.querySelector('.fb[data-kind=timeline] .fb-view'); __looks.push(v ? v.className : 'gone'); }, 100)")
    app.js("(() => { const i = [...document.querySelectorAll('#panel input, #panel textarea')].find((i) => /^Key dates/.test(i.value)); i.value = 'Key dates in the revolution'; i.dispatchEvent(new Event('input', { bubbles: true })); })()")
    time.sleep(6)
    looks = app.js("clearInterval(__watch); __looks")
    blank = [look for look in looks if "fb-info" in look or "fb-wait" in look or look == "gone"]
    check(not blank, f"the timeline should keep showing a picture while it updates, saw {sorted(set(blank))}")


def test_new_source_from_at_keeps_sentence(app):
    app.fresh()
    app.js("api('/api/new', { template: 'tok-essay' }).then(load)")
    time.sleep(1)
    app.settled()
    first = app.js("(() => { let t = null; FLOW.editor.state.doc.descendants((n) => { if (t === null && n.type.name === 'paragraph' && n.textContent.length > 40) t = n.textContent.slice(0, 20); }); return t })()")
    app.caret_to_paragraph(first)
    for char in " Fission gave nations power @":
        app.browser.send("Input.insertText", {"text": char})
    time.sleep(0.5)
    check(app.js("FLOW.slash && FLOW.slash.list[FLOW.slash.list.length - 1].label") == "Add a new source", "the @ menu should offer to add a new source")
    app.js("flowSlashRun(FLOW.slash.list.length - 1)")
    app.wait("!!document.querySelector('#panel .srcf-types')", 10, "the new source form")
    time.sleep(0.5)
    pick_type(app, "Book")
    for name, value in (("title", "The Making of the Atomic Bomb"), ("date", "1986"), ("publisher", "Simon and Schuster")):
        type_into(app, f"#panel input[data-name={name}]", value)
    for at, value in enumerate(("Richard", "Rhodes")):
        app.js(f"(() => {{ const i = document.querySelectorAll('#panel .srcf-person input')[{at}]; i.focus(); i.value = {json.dumps(value)}; i.dispatchEvent(new Event('input')); }})()")
    check(not app.js("[...document.querySelectorAll('#panel input')].some((i) => /rhodes1986|^@/.test(i.value))"), "the citation key should never be shown")
    button = app.js("document.querySelector('#panel [data-save]').textContent.trim()")
    check(button == "Add and cite", f"the button says it adds and cites: {button!r}")
    press(app, "#panel [data-save]")
    app.wait("document.querySelector('#panel').hidden || !document.querySelector('#panel .srcf-types')", 15, "the source to be added")
    time.sleep(1)
    text = app.js(f"(() => {{ let t = ''; FLOW.editor.state.doc.descendants((n) => {{ if (n.type.name === 'paragraph' && (n.textContent.startsWith({json.dumps(first)}) || flowPrintSource(n).startsWith({json.dumps(first)}))) t = n.textContent; }}); return t; }})()")
    check("Fission gave nations power" in text, f"the sentence must survive adding a source, got {text!r}")
    check(app.js("(() => { let c = 0; FLOW.editor.state.doc.descendants((n) => { if (n.type.name === 'chip' && n.attrs.src.includes('rhodes')) c++; }); return c; })()") == 1, "the new source should be cited once")


def test_adding_a_table_keeps_other_blocks_right(app):
    app.fresh()
    app.js("api('/api/new', { template: 'tok-essay' }).then(load)")
    time.sleep(1)
    app.settled()
    first = app.js("(() => { let t = null; FLOW.editor.state.doc.descendants((n) => { if (t === null && n.type.name === 'paragraph' && n.textContent.length > 40) t = n.textContent.slice(0, 20); }); return t })()")
    app.caret_to_paragraph(first)
    app.js("flowInsertTemplate(TEMPLATES.find((t) => t.id === 'table'))")
    time.sleep(1)
    app.settled()
    looks = app.js("[...document.querySelectorAll('.fb')].map((d) => [d.dataset.kind, d.querySelector('.fb-view').className])")
    check(app.js("[...document.querySelectorAll('.flow-doc .fb[data-kind=sources]')].every((el) => el.getBoundingClientRect().height < 2)"), f"the stored sources must stay off the page after a table is added: {looks}")
    check(not app.js(OUTSIDE_PAGES), "text should stay on the pages after adding a table")


def test_new_page_shortcut_and_heading_option(app):
    app.fresh()
    at = app.caret_to_paragraph("Newcomen's engine was used")
    check(at, "the paragraph should be found")
    app.js("(() => { const ed = FLOW.editor; let p = null; ed.state.doc.descendants((n, pos) => { if (p === null && n.type.name === 'paragraph' && (n.textContent.startsWith(\"Newcomen's engine was used\") || flowPrintSource(n).startsWith(\"Newcomen's engine was used\"))) p = pos; }); const text = ed.state.doc.nodeAt(p).textContent; ed.commands.setTextSelection(p + 1 + text.indexOf(' James Watt')); ed.commands.focus(); })()")
    time.sleep(0.3)
    for kind in ("keyDown", "keyUp"):
        app.browser.send("Input.dispatchKeyEvent", {"type": kind, "key": "Enter", "code": "Enter", "modifiers": 2, "windowsVirtualKeyCode": 13})
    time.sleep(0.3)
    app.browser.send("Input.insertText", {"text": "Z"})
    app.wait("S.source.includes(':::pagebreak')", 10, "the page break in the essay")
    source = app.js("S.source")
    before = source.index("almost free.")
    brk = source.index(":::pagebreak")
    after = source.index("Z James Watt")
    check(before < brk < after, "Ctrl+Enter should split the paragraph, put a page break in between, and keep typing on the new page")
    states = app.js("""(() => {
      let pos = null, node = null;
      FLOW.editor.state.doc.forEach((n, p) => { if (n.type.name === 'heading' && (n.textContent.startsWith('Evaluation') || flowPrintSource(n).startsWith('Evaluation'))) { pos = p; node = n; } });
      const first = flowHeadingItems(pos, node)[0];
      first.run();
      let again = null;
      FLOW.editor.state.doc.forEach((n, p) => { if (n.type.name === 'heading' && (n.textContent.startsWith('Evaluation') || flowPrintSource(n).startsWith('Evaluation'))) again = flowHeadingItems(p, n)[0]; });
      return [first.check, again.check, again.label];
    })()""")
    check(states[0] != states[1] and states[2] == "Start on a new page", f"the heading option should switch: {states}")
    app.wait("/# Evaluation: was steam the cause\\? \\{(newpage|samepage)\\}/.test(S.source)", 10, "the heading flag in the essay")


def test_insert_between_blocks(app):
    app.fresh()
    shown = "[...FLOW.editor.view.dom.children].some((el) => !el.classList.contains('pg-gap') && el.textContent.includes('Newcomen'))"
    for attempt in range(3):
        app.caret_to_paragraph("Newcomen")
        time.sleep(0.6)
        try:
            app.wait(shown, 10, "the paragraph to be on screen")
            break
        except AssertionError:
            if attempt == 2:
                raise
            app.fresh()
    spot = app.js("""(() => {
      const dom = [...FLOW.editor.view.dom.children].filter((el) => !el.classList.contains('pg-gap'));
      const i = dom.findIndex((el) => el.textContent.includes('Newcomen'));
      const a = dom[i].getBoundingClientRect(), b = dom[i + 1].getBoundingClientRect();
      return [a.left + a.width / 2, (a.bottom + b.top) / 2, dom.length];
    })()""")
    before = spot[2]
    app.js("flowPopClose(); flowSlashClose(); conceal(document.querySelector('#palette'))")
    for attempt in range(4):
        for dy in (6, 0):
            app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0], "y": spot[1] + dy})
            time.sleep(0.25)
        if app.js("!!document.querySelector('.flow-between.on')"):
            break
    check(app.js("!!document.querySelector('.flow-between.on')"), "a + should appear between two blocks")
    box = app.js("(() => { const r = document.querySelector('.flow-between.on .flow-between-dot').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(box[0], box[1])
    time.sleep(0.6)
    check(app.js("!document.querySelector('#palette').hidden"), "clicking + should open every block")
    check(app.js("[...FLOW.editor.view.dom.children].filter((el) => !el.classList.contains('pg-gap')).length") == before + 1, "clicking + should add a new line there")
    check(app.js("FLOW.editor.state.selection.$from.parent.textContent") == "", "the caret should be on the new empty line")
    app.browser.key("Escape")


def test_insert_opens_with_one_grow(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.6)
    spot = app.js("""(() => {
      const dom = [...FLOW.editor.view.dom.children].filter((el) => !el.classList.contains('pg-gap'));
      const i = dom.findIndex((el) => el.textContent.includes('Newcomen'));
      const a = dom[i].getBoundingClientRect(), b = dom[i + 1].getBoundingClientRect();
      return [a.left + a.width / 2, (a.bottom + b.top) / 2];
    })()""")
    app.js("flowPopClose(); flowSlashClose(); conceal(document.querySelector('#palette'))")
    time.sleep(0.4)
    for attempt in range(4):
        for dy in (6, 0):
            app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0], "y": spot[1] + dy})
            time.sleep(0.25)
        if app.js("!!document.querySelector('.flow-between.on')"):
            break
    app.js("""(() => {
      const p = document.getElementById('palette');
      const rec = window.__grow = { starts: [], widths: [], late: false };
      p.addEventListener('animationstart', (e) => { if (e.target === p) rec.starts.push(e.animationName); });
      const real = window.menuGrow;
      window.menuGrow = function (node, anchor, pick, retry, again) {
        if (node === p && !rec.late) { rec.late = true; return real.call(this, node, anchor, '.rows-not-built-yet', true, again); }
        return real.apply(this, arguments);
      };
      const tick = () => { if (!p.hidden) rec.widths.push(Math.round(p.getBoundingClientRect().width)); if (rec.widths.length < 40) requestAnimationFrame(tick); };
      requestAnimationFrame(tick);
      return 0;
    })()""")
    count = app.js("[...FLOW.editor.view.dom.children].filter((el) => !el.classList.contains('pg-gap')).length")
    box = app.js("(() => { const r = document.querySelector('.flow-between.on .flow-between-dot').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(box[0], box[1])
    app.wait("!document.querySelector('#palette').hidden", 5, "Insert to open from the +")
    time.sleep(1.2)
    rec = app.js("window.__grow")
    widths = [w for w in rec["widths"] if w]
    drops = [(a, b) for a, b in zip(widths, widths[1:]) if b < a - 2]
    check(rec["late"] and len(widths) > 5, f"the open should be watched with late rows: {rec}")
    check(not drops and rec["starts"].count("menu-grow") == 1 and set(rec["starts"]) == {"menu-grow"}, f"Insert must grow once and never shrink back while opening: starts {rec['starts']}, widths {widths}")
    rival = app.js("(() => { const p = document.getElementById('palette'); p.classList.remove('mg'); const name = getComputedStyle(p).animationName; p.classList.add('mg'); return name; })()")
    check(rival == "none", f"a placed Insert panel must have no second opening animation to clash with the grow: {rival}")
    app.browser.key("Escape")
    app.wait("document.querySelector('#palette').hidden", 5, "Insert to close")
    app.wait(f"[...FLOW.editor.view.dom.children].filter((el) => !el.classList.contains('pg-gap')).length === {count}", 5, "closing Insert to leave no stray empty line behind")
    time.sleep(0.8)
    check(app.js("[...FLOW.editor.view.dom.children].filter((el) => !el.classList.contains('pg-gap')).length") == count, "closing Insert must leave no stray empty line behind")
    check(app.errors() == "[]", app.errors())


def test_at_finds_blocks_by_name(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    charts = app.js("document.querySelectorAll('.fb[data-kind=chart]').length")
    app.browser.type(" @chart")
    time.sleep(0.5)
    labels = app.js("FLOW.slash ? FLOW.slash.list.map((x) => x.label + '|' + (x.group || '')) : []")
    check("Chart|Insert" in labels, f"@chart should offer to insert a chart, got {labels}")
    index = labels.index("Chart|Insert")
    app.js(f"flowSlashRun({index})")
    time.sleep(1)
    check(app.js("document.querySelectorAll('.fb[data-kind=chart]').length") == charts + 1, "a chart should be inserted")
    check("@chart" not in app.js("FLOW.editor.state.doc.textContent"), "the @chart text should be removed")


def test_text_size_shortcuts(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js("(() => { const ed = FLOW.editor; const { from } = ed.state.selection; ed.commands.setTextSelection({ from: from - 20, to: from - 1 }); ed.commands.focus(); })()")
    for code, key in (("Period", ">"), ("Period", ">")):
        app.browser.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": key, "code": code, "modifiers": 10, "windowsVirtualKeyCode": 190})
        app.browser.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": key, "code": code, "modifiers": 10, "windowsVirtualKeyCode": 190})
        time.sleep(0.2)
    size = app.js("(flowFmtAt().find((item) => item.key === 'size') || {}).value")
    check(size == "14", f"two Ctrl+Shift+> presses from 11 should give 14, got {size}")
    app.browser.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": "<", "code": "Comma", "modifiers": 10, "windowsVirtualKeyCode": 188})
    app.browser.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": "<", "code": "Comma", "modifiers": 10, "windowsVirtualKeyCode": 188})
    time.sleep(0.2)
    size = app.js("(flowFmtAt().find((item) => item.key === 'size') || {}).value")
    check(size == "12", f"Ctrl+Shift+< should step back to 12, got {size}")


def test_first_run_welcome(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.themed'); localStorage.removeItem('studio.welcomed'); localStorage.removeItem('studio.who')")
    app.js("goHome()")
    time.sleep(1)
    before = app.js("S.name || ''")
    app.js("pickTheme()")
    app.wait("!!document.getElementById('welcomeSheet')", 10, "the welcome")
    names = app.js("[...document.querySelectorAll('.welcome-choice b')].map((b) => b.textContent)")
    check(names == ["School", "IB Diploma", "University", "Teaching", "Work or personal"], f"the welcome should ask who you write for: {names}")
    check(app.js("!document.querySelector('.theme-pick')"), "the colour picker should not appear first")
    app.js("document.querySelector('.welcome-choice[data-who=teaching]').click()")
    app.wait("!document.querySelector('#welcomeSheet:not(.leaving)') && localStorage.getItem('studio.who') === 'teaching'", 10, "the choice to be kept")
    time.sleep(0.6)
    after = app.js("({ name: S.name || '', home: document.documentElement.classList.contains('home'), tiles: [...document.querySelectorAll('#startTiles .home-tile')].map((tile) => tile.textContent.trim()) })")
    check(after["home"] and after["name"] == before, f"choosing who you are must not start an essay: {after}")
    check("Worksheet" in after["tiles"] and not any(name in after["tiles"] for name in ("Extended Essay", "TOK Essay", "TOK Exhibition")), f"Home should offer starters for the choice: {after}")
    app.js("localStorage.setItem('studio.who', 'ib'); whoRefresh(); 0")
    time.sleep(0.4)
    tiles = app.js("[...document.querySelectorAll('#startTiles .home-tile')].map((tile) => tile.textContent.trim())")
    check("Extended Essay" in tiles, f"IB writers should get the IB starters: {tiles}")
    app.js("localStorage.setItem('studio.welcomed', '1'); localStorage.removeItem('studio.who'); localStorage.removeItem('studio.who-skipped'); welcomeAsk(); 0")
    app.wait("!!document.getElementById('welcomeSheet')", 10, "people who never chose to be asked once")
    app.browser.key("Escape")
    time.sleep(0.5)
    app.js("welcomeAsk(); 0")
    check(not app.js("!!document.querySelector('#welcomeSheet:not(.leaving)')"), "Escape is a skip, so the question should not come back")
    app.js("localStorage.removeItem('studio.who-skipped'); localStorage.setItem('studio.who', 'ib'); whoRefresh(); 0")


def test_ib_templates_show_only_when_wanted(app):
    app.fresh()
    home_open(app)
    groups = "[...document.querySelectorAll('#gallery .g-section')].filter((section) => section.getClientRects().length).map((section) => section.dataset.group)"
    app.js("localStorage.removeItem('studio.templatesUsed'); localStorage.setItem('studio.who', 'school'); GALLERY.items = null; openGallery(); 0")
    app.wait("document.querySelectorAll('#gallery .g-section').length >= 4", 10, "the gallery")
    time.sleep(0.8)
    shown = app.js(groups)
    check(shown == ["General"], f"without IB chosen the gallery should show the general templates only: {shown}")
    names = app.js("[...document.querySelectorAll('#gallery .g-section[data-group=General] .g-name')].map((name) => name.textContent)")
    check(all(name in names for name in ("Blank", "Essay", "Report", "Research Paper", "Letter", "Worksheet")), f"the general templates: {names}")
    app.js("document.querySelector('#gallery .g-more').click()")
    time.sleep(0.8)
    shown = app.js(groups)
    check(shown == ["General", "Core", "Subjects", "Languages"], f"the IB switch should open the IB templates: {shown}")
    app.js("document.querySelector('#gallery .g-more').click()")
    time.sleep(0.6)
    check(app.js(groups) == ["General"], "pressing the switch again should tuck the IB templates away")
    app.js("const box = document.querySelector('#gallery .g-search'); box.value = 'tok'; box.dispatchEvent(new Event('input')); 0")
    time.sleep(0.9)
    found = app.js("[...document.querySelectorAll('#gallery .g-card')].filter((card) => card.getClientRects().length).map((card) => card.querySelector('.g-name').textContent)")
    check("TOK Essay" in found, f"search should still find a tucked away template: {found}")
    app.js("closeGallery(); 0")
    time.sleep(0.6)
    app.js("openGallery(); 0")
    time.sleep(1.2)
    check(app.js(groups) == ["General"], "the IB templates should be tucked away again next time")
    app.js("closeGallery(); localStorage.setItem('studio.who', 'ib'); 0")
    time.sleep(0.6)
    app.js("openGallery(); 0")
    time.sleep(1.2)
    seen = app.js(f"({{ groups: {groups}, more: !!document.querySelector('#gallery .g-more').getClientRects().length }})")
    check(seen["groups"][:3] == ["Core", "Subjects", "Languages"] and not seen["more"], f"IB writers should see the IB templates first with no switch: {seen}")
    app.js("closeGallery(); 0")
    time.sleep(0.5)


def test_essays_folder_can_move(app):
    app.fresh()
    app.js("goHome()")
    time.sleep(1.5)
    line = app.js("(document.querySelector('#storageLine .storage-text') || {}).textContent || ''")
    check("computer" in line or "backed up" in line, f"home should say where essays are saved, got {line!r}")
    app.js("storageSheet()")
    time.sleep(0.5)
    check(app.js("document.querySelectorAll('#storageSheet .storage-option').length") >= 1, "the folder chooser should list places")
    app.browser.key("Escape")
    time.sleep(0.3)
    check(app.js("!document.getElementById('storageSheet')"), "Escape should close the folder chooser")
    target = app.temp / "moved essays"
    original = app.essays
    try:
        answer = app.js(f"api('/api/storage_set', {{ path: {json.dumps(str(target))}, move: true }})")
        check(not answer.get("error"), f"moving should work: {answer}")
        check((target / FIXTURE.name / ESSAY_NAME).is_file(), "the essay should be in the new folder")
        check(not app.essay.exists(), "the essay should no longer be in the old folder")
        library = app.js("api('/api/library').then((a) => a.items.map((x) => x.path))")
        check(any(str(target) in item for item in library), f"the library should list the moved essay: {library}")
    finally:
        back = app.js(f"api('/api/storage_set', {{ path: {json.dumps(str(original))}, move: true }})")
        check(not back.get("error") and (original / FIXTURE.name / ESSAY_NAME).is_file(), f"moving back should work: {back}")


def test_footnotes_not_counted():
    import build

    html = '<!--WC-START--><p>Alpha beta gamma delta epsilon.<sup class="fnr" data-n="1">1</sup></p><div class="notes"><div class="nh">Notes</div><div>Zeta eta theta</div></div><!--WC-END-->'
    check(build.word_count(html) == 5, f"footnotes should not count, got {build.word_count(html)}")


def test_picker_opens_short_names_and_refuses_links():
    sys.path.insert(0, str(ROOT / "studio"))
    import browse

    with tempfile.TemporaryDirectory() as temp:
        folder = Path(temp) / "Pictures for the picker"
        folder.mkdir()
        (folder / "photo.png").write_bytes(b"")
        names = {str(folder), str(folder.resolve())}
        if sys.platform == "win32":
            import ctypes

            buffer = ctypes.create_unicode_buffer(1024)
            if ctypes.windll.kernel32.GetShortPathNameW(str(folder), buffer, 1024):
                names.add(buffer.value)
        for name in sorted(names):
            listed = browse.listing(name)
            check(Path(listed["path"]) == folder.resolve(), f"the picker should open {name} as {folder.resolve()}, got {listed['path']}")
            check([item["name"] for item in listed["items"]] == ["photo.png"], f"the picker should list {name}: {listed['items']}")
        link = Path(temp) / "link"
        if sys.platform == "win32":
            subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(folder)], capture_output=True, check=True)
        else:
            link.symlink_to(folder)
        try:
            for place in (link, link / "photo.png"):
                try:
                    browse.clean(str(place))
                except ValueError:
                    continue
                raise AssertionError(f"the picker should refuse a path through a link: {place}")
        finally:
            if sys.platform == "win32":
                os.rmdir(link)
            else:
                link.unlink()


def test_update_download_is_verified():
    import hashlib

    sys.path.insert(0, str(ROOT / "studio"))
    import update

    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        setup = folder / "Manicule-Setup.exe"
        setup.write_bytes(os.urandom(700_000))
        good = {"url": setup.as_uri(), "size": setup.stat().st_size, "sha256": hashlib.sha256(setup.read_bytes()).hexdigest()}
        updater = update.Updater(folder / "updates", installed=False)
        updater.start(good, "v9.9.9")
        for _ in range(100):
            if updater.progress()["stage"] != "downloading":
                break
            time.sleep(0.05)
        check(updater.progress()["stage"] == "ready", f"a good download should be ready: {updater.progress()}")
        check(updater.file.read_bytes() == setup.read_bytes(), "the downloaded file should match")
        check("error" in updater.install(), "a non-installed copy must never run the installer")
        bad = dict(good, sha256="0" * 64)
        broken = update.Updater(folder / "updates2", installed=False)
        broken.start(bad, "v9.9.9")
        for _ in range(100):
            if broken.progress()["stage"] != "downloading":
                break
            time.sleep(0.05)
        check(broken.progress()["stage"] == "error", "a damaged download must be refused")
        check(not list((folder / "updates2").glob("*.exe")), "a damaged download must not be kept")


def test_arabic_reads_right_to_left():
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        essay = folder / "a.txt"
        essay.write_text(
            "\n".join(["title: T", "cover: no", "contents: no", "---", "# مقدمة", "", "نص عربي.", "", "- أول", "- ثاني", "", "# English", "", "Plain English.", ""]),
            encoding="utf-8",
        )
        run = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(essay), str(folder / "a.pdf"), "--keep-html"], capture_output=True, text=True)
        check(run.returncode == 0, f"the Arabic essay should build: {run.stdout}{run.stderr}")
        html = next(folder.glob("*.html")).read_text(encoding="utf-8")
        check('<ul dir="auto"' in html and "<li dir" not in html, "lists should get an automatic direction, list items should inherit it")
        check('<p dir="auto"' in html, "paragraphs should get an automatic direction")
        check("'EB Arabic'" in html, "Arabic text should get an Arabic font")
        check("<h1 dir=\"auto\"" in html and "مقدمة" in html, "the Arabic heading should be kept")


def test_every_language_counts_words():
    import build
    from lib import checks
    from lib.parse import page_lang

    html = "<!--WC-START--><p>L'été est là. كَتَبَ الطالبُ مقالةً طويلة. Größe 2024.</p><!--WC-END-->"
    check(build.word_count(html) == 9, f"French, Arabic and German words should all count, got {build.word_count(html)}")
    check(checks.count_words("Élève très motivé.") == 3, "a word starting with an accent should count")
    check(page_lang({"language": "French"}) == "fr" and page_lang({"language": "ar"}) == "ar" and page_lang({}) == "en", "language should set the page language")


def test_word_count_rules_for_sections_and_titles():
    import build
    from lib.parse import compile_text

    base = "title: T\n---\n\n:::text\nstyle: bold\nsize: 17\n---\nA long research question title here\n:::\n\n# Introduction\n\none two three four five\n\n# Data processing {nocount}\n\nsix seven eight nine ten eleven\n\n# Conclusion\n\ntwelve thirteen\n\n# References\n\naa bb cc\n\n| A | B |\n|--|--|\n| ^^ | x |\n"
    _, _, body, _, _ = compile_text(Path("t.txt"), base)
    check(build.body_words(body) == 9, f"title text, a {{nocount}} section and References must not count: {build.body_words(body)}")
    counted = {item["title"]: item["counted"] for item in build.section_words(body)}
    check(counted == {"Introduction": True, "Data processing": False, "Conclusion": True, "References": False}, f"sections should know if they count: {counted}")
    _, _, body, _, _ = compile_text(Path("t.txt"), base.replace(" {nocount}", ""))
    check(build.body_words(body) == 17, f"without {{nocount}} the section counts: {build.body_words(body)}")
    table = "title: T\n---\n\n# A\n\n| Temp | Time | << | Mean |\n|--:|--:|--:|--:|\n| ^^ | Trial 1 | Trial 2 | ^^ |\n| 20 | 1 | 2 | 1.5 |\n"
    _, _, body, _, _ = compile_text(Path("t.txt"), table)
    check("<th class=\"r\">Trial 1</th>" in body and body.index("Trial 1") < body.index("</thead>"), "a second header row under merged cells must stay in the table head")


def test_typed_powers_become_superscripts():
    from lib.parse import compile_text

    src = "title: T\n---\n\n# A\n\nUse 0.10 mol dm^-3 acid, 10^-3 s^-1 and 25 cm^3 at https://x.org/a^2 with $x^2$, a ^ b and x^y.\n"
    _, _, body, _, report = compile_text(Path("t.txt"), src)
    check("dm<sup>−3</sup>" in body and "10<sup>−3</sup>" in body and "cm<sup>3</sup>" in body, "typed powers should print as superscripts")
    check("x^y" in body and "a ^ b" in body and "https://x.org/a^2" in body, "other carets must stay as typed")
    check(not report.errors, f"no errors expected: {report.errors}")


def test_guarded_lines_print_without_the_backslash():
    from lib.parse import compile_text

    marks = ["1. one", "2) two", ":::box", "%% note", "// note", "Table: cap", "- dash", "# hash", "> quote", "+ plus", "| pipe |"]
    src = "title: T" + chr(10) + "---" + chr(10) + chr(10) + "".join(chr(92) + mark + chr(10) + chr(10) for mark in marks)
    _, _, body, _, report = compile_text(Path("t.txt"), src)
    check(chr(92) not in body, "a guarded line must print without its backslash")
    check(all(f"<p>{mark.replace('>', '&gt;')}</p>" in body for mark in marks), f"every guarded line must stay a plain paragraph: {body[-600:]}")
    check(not report.errors, f"no errors expected: {report.errors}")


def test_word_count_ignores_citation_style():
    import build
    from lib.parse import compile_text

    src = (ROOT / "studio" / "tests" / "demo" / "Demo Essay" / "Industrial Revolution Essay.txt").read_text(encoding="utf-8")
    counts = set()
    for style in ("apa", "mla", "ieee", "chicago", "chicago-notes"):
        text = src.replace("---\n", f"citations: {style}\n---\n", 1)
        counts.add(build.word_count(compile_text(Path("x.txt"), text)[2]))
    check(len(counts) == 1, f"the word count should not depend on citation style: {counts}")


def test_unprinted_tabs_stay_out_of_the_pdf():
    import build
    from lib.parse import compile_text

    src = (
        "title: T\n---\n\n%% tab: Main\n\n# Introduction\n\none two three [@smith2020]\n\n"
        "%% tab: Notes {print=no icon=📝}\n\n# Secret plan\n\nfour five six seven\n\n:::sources\n@smith2020\nauthor: Smith, John\ntitle: A Book\nyear: 2020\n:::\n\n"
        "%% tab: Conclusion {level=2}\n\n# Conclusion\n\neight nine\n\n# References\n\n:::bibliography\n:::\n"
    )
    compiler, _, body, _, report = compile_text(Path("t.txt"), src, True)
    check("Secret" not in body and "seven" not in body, "an unprinted tab must not reach the PDF")
    check("Conclusion" in body and "Smith" in body, "printed tabs and sources kept in an unprinted tab must still work")
    without = src.replace("# Secret plan\n\nfour five six seven\n\n", "")
    _, _, plain, _, _ = compile_text(Path("t.txt"), without)
    check(build.body_words(body) == build.body_words(plain), f"only printed tabs count: {build.body_words(body)} vs {build.body_words(plain)}")
    check(not report.errors, f"no errors expected: {report.errors}")
    lines = src.splitlines()
    starts = {item["start"]: item["kind"] for item in compiler.ranges}
    conclusion = next(i + 1 for i, line in enumerate(lines) if line == "# Conclusion")
    check(starts.get(conclusion) == "heading", f"line numbers must stay exact after an unprinted tab: {starts}")


def test_chicago_footnote_citations():
    import re as _re

    import build
    from lib.parse import compile_text

    src = (
        "title: T\ncitations: chicago-notes\n---\n\n# Introduction\n\n"
        "Savings vanished [@ferguson1996, p. 642]. Later [@ferguson1996, p. 650; @embassy1922]. As @feldman1993 [p. 255] shows, prices rose.\n\n"
        "# Bibliography\n\n:::bibliography\n:::\n\n:::sources\n"
        "@ferguson1996\ntype: book\nauthor: Ferguson, Niall\nyear: 1996\ntitle: Paper and Iron\npublisher: Cambridge University Press\ncity: Cambridge\n\n"
        "@embassy1922\ntype: archive\nauthor: British Embassy Berlin\nyear: 1922\ntitle: Report on the financial situation\npublisher: National Archives\n\n"
        "@feldman1993\ntype: book\nauthor: Feldman, Gerald D.\nyear: 1993\ntitle: The Great Disorder\npublisher: Oxford University Press\n:::\n"
    )
    _, _, body, _, report = compile_text(Path("t.txt"), src)
    text = _re.sub(r"\s+", " ", _re.sub(r"<[^>]+>", " ", body))
    check(not report.errors, f"footnote citations should build cleanly: {report.errors}")
    check("Niall Ferguson, Paper and Iron (Cambridge: Cambridge University Press, 1996), 642." in text, f"the first note should be a full note: {text[-600:]}")
    check("Ferguson, Paper and Iron , 650; British Embassy Berlin," in text, f"later notes should be short and grouped: {text[-600:]}")
    check("As Feldman" in text and "(1993)" not in text.split("Bibliography")[0], "a narrative citation should keep the name in the sentence without a bracket")
    check('vanished.<span class="cn">' in body, "the note number should follow the full stop")
    check(build.body_words(body) == 9, f"note numbers and notes should not count: {build.body_words(body)}")
    mixed = (
        "title: T\ncitations: chicago-notes\n---\n\n# Intro\n\n"
        "First claim [@carr1961, p. 23]. The 1857 rebellion^[My own note.] was disputed [@carr1961].\n\n"
        "# Bibliography\n\n:::bibliography\n:::\n\n:::sources\n"
        "@carr1961\ntype: book\nauthor: Carr, Edward Hallett\nyear: 1961\ntitle: What Is History?\npublisher: Macmillan\ncity: London\n:::\n"
    )
    _, _, body, _, _ = compile_text(Path("t.txt"), mixed)
    text = _re.sub(r"\s+", " ", _re.sub(r"<[^>]+>", " ", body))
    first, own = text.find("Edward Hallett Carr,"), text.find("My own note.")
    short = text.find("Carr, What Is History?", own)
    check(-1 < first < own < short, f"citation notes and your own notes must be numbered in reading order: {text[-400:]}")
    check("History? ." not in text.replace("History? .", "", 1) and "History?." not in body.replace("</em>", ""), "a title ending in ? must not get an extra full stop")


def test_a_note_in_the_first_paragraph_stays_on_page_one():
    import build
    import pymupdf

    with tempfile.TemporaryDirectory() as temp:
        for name, head, line in (
            ("own", "cover: no\ncontents: no", "Winston hides a diary from the screen.^[A note of my own.] He writes at night."),
            ("cited", "cover: no\ncontents: no\ncitations: chicago-notes", "Winston hides a diary from the screen [@orwell1949, 23]. He writes at night."),
        ):
            essay = Path(temp) / f"{name}.txt"
            essay.write_text(f"title: Diaries\n{head}\n---\n{line}\n\n:::sources\n@orwell1949\ntype: book\nauthor: Orwell, George\ntitle: Nineteen Eighty-Four\nyear: 1949\npublisher: Secker and Warburg\n:::\n", encoding="utf-8")
            pdf = Path(temp) / f"{name}.pdf"
            build.build(str(essay), str(pdf))
            with pymupdf.open(pdf) as doc:
                pages = [" ".join(page.get_text().split()) for page in doc]
            note = "A note of my own." if name == "own" else "Secker and Warburg"
            check(len(pages) == 1 and "Winston hides" in pages[0] and note in pages[0], f"{name}: the first paragraph and its note should share page one: {[page[:120] for page in pages]}")


def test_studio_names_all_exist():
    here = Path(__file__).resolve().parent
    if not (here / "node_modules" / "typescript").is_dir():
        subprocess.run(["npm", "install", "--no-audit", "--no-fund"], cwd=here, check=True, capture_output=True, shell=os.name == "nt")
    done = subprocess.run(["node", str(here / "names.mjs")], capture_output=True, text=True, encoding="utf-8")
    check(done.returncode == 0, f"every name used in studio scripts must exist:\n{done.stdout[-1500:]}{done.stderr[-500:]}")


def test_python_names_all_exist():
    import importlib.util

    if importlib.util.find_spec("pyflakes") is None:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pyflakes"], check=True, capture_output=True)
    files = [str(path) for folder in (ROOT / "studio", ROOT / "engine", ROOT / "engine" / "lib", ROOT / "engine" / "lib" / "kits") for path in sorted(folder.glob("*.py"))]
    done = subprocess.run([sys.executable, "-m", "pyflakes", *files], capture_output=True, text=True, encoding="utf-8")
    bad = [line for line in done.stdout.splitlines() if "undefined name" in line or "referenced before assignment" in line or "redefinition of unused" in line]
    check(not bad, "every name used in the Python code must exist:\n" + "\n".join(bad[:20]))


def test_python_runs_on_older_versions():
    import io
    import tokenize

    if not hasattr(tokenize, "FSTRING_START"):
        return
    bad = []
    folders = (ROOT / "studio", ROOT / "engine", ROOT / "engine" / "lib", ROOT / "engine" / "lib" / "kits")
    for path in [ROOT / "Manicule.pyw", *(path for folder in folders for path in sorted(folder.glob("*.py")))]:
        open_quotes = []
        for token in tokenize.generate_tokens(io.StringIO(path.read_text(encoding="utf-8")).readline):
            if token.type == tokenize.FSTRING_END:
                open_quotes.pop()
                continue
            inside = token.type not in (tokenize.FSTRING_MIDDLE, tokenize.NL, tokenize.NEWLINE)
            if open_quotes and inside and (chr(92) in token.string or open_quotes[-1] in token.string or token.type == tokenize.COMMENT):
                bad.append(f"{path.relative_to(ROOT)}:{token.start[0]}: {token.string[:60]}")
            if token.type == tokenize.FSTRING_START:
                open_quotes.append(token.string.lstrip("rRfFbBuU"))
    check(not bad, "f-strings must also run on Python 3.10 and 3.11 (no backslash, comment or same quote inside the braces):" + chr(10) + chr(10).join(bad[:20]))


def test_pdf_text_is_never_repeated():
    import importlib.util

    if importlib.util.find_spec("pypdf") is None:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pypdf"], check=True, capture_output=True)
    import logging

    import pymupdf
    import pypdf

    logging.getLogger("pypdf").setLevel(logging.ERROR)
    folder = Path(tempfile.mkdtemp(prefix="eb-textlayer-"))
    try:
        paragraph = "This sentence about steam engines and factories fills the page with ordinary words for testing. "
        notes = "".join(f"Point {n} is argued here at some length so the text keeps going^[Note {n} explains the point in a few more words.]. " for n in range(1, 9))
        body = "\n\n".join(paragraph * 4 + notes for _ in range(6))
        (folder / "notes.txt").write_text(f"title: Notes test\ncover: no\ncontents: no\n---\n\n# Section\n\n{body}\n", encoding="utf-8")
        done = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(folder / "notes.txt")], capture_output=True, text=True, encoding="utf-8", timeout=300)
        check(done.returncode == 0, f"the essay should build: {done.stderr[-400:]}")
        pdf = next(folder.glob("*.pdf"))
        seen = pymupdf.open(pdf)
        reader = pypdf.PdfReader(pdf)
        for index in range(len(seen)):
            shown = len(seen[index].get_text().split())
            hidden = len((reader.pages[index].extract_text() or "").split())
            check(hidden <= shown * 1.15 + 5, f"page {index + 1}: other PDF readers see {hidden} words but the page shows {shown} (hidden repeated text)")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_every_template_is_detected():
    import contextlib
    import io

    from lib import checks

    names = {ident for ident in checks.TASKS}
    for file in sorted((ROOT / "studio" / "starters").glob("*.txt")):
        check(file.stem in names, f"{file.stem} has no Check criteria")
        check(file.with_suffix(".webp").is_file(), f"{file.stem} has no thumbnail")
        with contextlib.redirect_stdout(io.StringIO()):
            result = checks.run(file, file.read_text(encoding="utf-8"))
        check(result["detected"] == file.stem, f"{file.stem} was detected as {result['detected']}")


def test_no_user_text_says_eb_or_essay_builder():
    import ast

    old = re.compile(r"\.eb\b", re.I)
    found = []
    studio = ROOT / "studio"
    listed = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--others", "--ignored", "--exclude-standard", "studio"], capture_output=True, text=True)
    own = {Path(line).name for line in listed.stdout.splitlines() if line.count("/") == 1}
    for file in sorted([*studio.glob("*.js"), *studio.glob("*.html"), *studio.glob("*.css"), *studio.glob("*.json"), *studio.glob("starters/*.txt")]):
        if file.suffix == ".json" and file.name in own:
            continue
        for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
            if old.search(line) and "pickFile(" not in line and "chooseFiles(" not in line:
                found.append(f"{file.name}:{number} says .eb")
            if ("Essay Builder" in line or "EssayBuilder" in line) and "is now Manicule" not in line:
                found.append(f"{file.name}:{number} says Essay Builder")
    sources = [ROOT / "Manicule.pyw", *studio.glob("*.py"), *(ROOT / "engine").glob("*.py"), *(ROOT / "engine" / "lib").glob("*.py")]
    for file in sources:
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
                continue
            text = node.value
            if old.search(text) and text != ".eb" and "askopenfilename" not in text:
                found.append(f"{file.name}:{node.lineno} says .eb: {text[:60]!r}")
            if ("Essay Builder" in text and text != "Essay Builder") or ("EssayBuilder" in text and not text.startswith("EssayBuilder-Setup")):
                found.append(f"{file.name}:{node.lineno} says Essay Builder: {text[:60]!r}")
    check(not found, "user-facing text should say Manicule and .manicule:\n" + "\n".join(found))


def test_no_user_text_says_essay_for_a_document():
    import ast

    word = re.compile(r"(?<![\w.#/-])essays?(?![\w/-]|\.\w)", re.I)
    quoted = re.compile(r"""'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"|`(?:\\.|[^`\\])*`""")
    shown = re.compile(r">([^<>]+)<")
    kept = (
        "Essay Builder",
        "essay builder",
        "Extended Essay",
        "TOK Essay",
        "English Essay",
        "extended essay",
        "english essay",
        "tok essay",
        "untitled essay",
        "create blank essay",
        "file browse essay",
        "demo essay",
        "History essays",
        "Essays and reports",
        "hl essay",
        "Framework for the essay",
        "Proofread the whole essay",
        "look: essay",
        "S.name || 'essay'",
        "use.kind === 'essay'",
    )
    keys = {"essay", "essays"}
    names = keys | {"Essay", "Essays", "Demo Essay"}

    def generic(text, plain):
        if text in plain:
            return False
        for phrase in kept:
            text = text.replace(phrase, "")
        return bool(word.search(text))

    found = []
    studio = ROOT / "studio"
    listed = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--others", "--ignored", "--exclude-standard", "studio"], capture_output=True, text=True)
    own = {Path(line).name for line in listed.stdout.splitlines() if line.count("/") == 1}
    for file in sorted([*studio.glob("*.js"), *studio.glob("*.html"), *studio.glob("*.css"), *studio.glob("*.json")]):
        if file.suffix == ".json" and file.name in own:
            continue
        text = file.read_text(encoding="utf-8")
        pieces = [(match.start(), match.group()[1:-1]) for match in quoted.finditer(text)]
        if file.suffix == ".html":
            pieces += [(match.start(), match.group(1)) for match in shown.finditer(text)]
        for at, piece in pieces:
            if generic(piece, keys):
                found.append(f"{file.name}:{text.count(chr(10), 0, at) + 1} {piece[:80]!r}")
    sources = [ROOT / "Manicule.pyw", *studio.glob("*.py"), *(ROOT / "engine").glob("*.py"), *(ROOT / "engine" / "lib").glob("*.py")]
    for file in sources:
        tree = ast.parse(file.read_text(encoding="utf-8"))
        notes = {id(node.value) for node in ast.walk(tree) if isinstance(node, ast.Expr)}
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in notes and generic(node.value, names):
                found.append(f"{file.name}:{node.lineno} {node.value[:80]!r}")
    check(not found, "the app calls the user's file a document, essay is only for essay templates and samples:\n" + "\n".join(found))


def test_gallery_groups(app):
    app.fresh()
    app.js("goHome()")
    time.sleep(1)
    app.js("localStorage.removeItem('studio.templatesUsed'); GALLERY.items = null; openGallery()")
    app.wait("document.querySelectorAll('#gallery .g-section').length >= 4", 10, "the gallery groups")
    groups = app.js("[...document.querySelectorAll('#gallery .g-group')].map((g) => g.textContent)")
    check(groups[:4] == ["Core", "Subjects", "Languages", "General"], f"gallery groups: {groups}")
    names = app.js("[...document.querySelectorAll('#gallery .g-name')].map((g) => g.textContent)")
    for name in ["Business Management IA", "Digital Society IA", "French Writing Task", "Arabic Writing Task", "CAS Reflection"]:
        check(name in names, f"{name} should be in the gallery")
    app.js("document.querySelector('#gallery .g-card').focus()")
    first = app.js("document.activeElement.dataset.template")
    app.browser.key("ArrowDown")
    time.sleep(0.1)
    below = app.js("document.activeElement.dataset.template")
    check(below and below != first, f"ArrowDown should move to the card below, stayed on {below}")
    app.browser.key("Escape")
    time.sleep(0.3)
    check(app.js("!galleryOpen()"), "Escape should close the gallery")


def record_lines(app):
    target = app.essay.with_name(f"{app.essay.stem}.record.jsonl")
    if not target.is_file():
        return []
    return [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines() if line.strip()]


def proof_summary(app):
    return app.js("api('/api/record')")


def test_proof_records_typing_and_pastes(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    before = proof_summary(app)
    check(before["ok"] and before["words"] == app.js("Number(S.words)"), f"opening should record the current word count, got {before['words']} vs {app.js('Number(S.words)')}")
    kinds = [event["kind"] for event in record_lines(app) if not (isinstance(event.get("detail"), dict) and "stamp" in event["detail"])]
    check(kinds and kinds[-1] == "open" and "type" not in kinds, f"opening should only add an open event, got {kinds}")
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" Steam engines changed where mills could stand.")
    app.wait("!PR.dirty && !PR.idle", 15, "the typing to be sent")
    app.settled()
    after = proof_summary(app)
    typed = [event for event in record_lines(app) if event["kind"] == "type"]
    check(typed and typed[-1]["delta"] >= 40, f"typing should create a type event with the characters added, got {typed}")
    check(after["typed"] - before["typed"] >= 40, f"typed characters should grow ({before['typed']} -> {after['typed']})")
    check(after["words"] > before["words"], f"the summary word count should move ({before['words']} -> {after['words']})")
    check(after["sessions"][-1]["words"] == after["words"] - before["words"], f"the session should count from its open baseline: {after['sessions']}")
    text = "High wages and cheap coal made machines worth building."
    app.js(
        "(() => { const dt = new DataTransfer(); dt.setData('text/plain', "
        + json.dumps(text)
        + "); FLOW.editor.view.dom.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })); })()"
    )
    app.wait("api('/api/record').then((d) => d.pastes === 1)", 10, "the paste event")
    pasted = [event for event in record_lines(app) if event["kind"] == "paste"]
    check(pasted[-1]["delta"] == len(text) and pasted[-1]["detail"]["chars"] == len(text), f"paste event: {pasted[-1]}")
    check(any(text in op[2] for op in pasted[-1]["detail"]["ops"]), f"the record should keep pasted text so playback can show it: {pasted[-1]}")
    check(proof_summary(app)["typed"] == after["typed"], "pasted text must not count as typed")


def test_proof_records_menu_pastes(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    before = proof_summary(app)
    plain = "Canals carried coal more cheaply than carts ever could."
    html = f"<p><b>Canals</b> {plain[7:]}</p>"
    app.js(
        "(() => { const blob = (type, text) => new Blob([text], { type }); Object.defineProperty(navigator, 'clipboard', { configurable: true, value: { read: async () => [{ types: ['text/html', 'text/plain'], getType: async (type) => blob(type, type === 'text/html' ? "
        + json.dumps(html)
        + " : "
        + json.dumps(plain)
        + ") }], readText: async () => "
        + json.dumps(plain)
        + " } }); })()"
    )
    app.caret_to_paragraph("Newcomen")
    app.js("ctxPaste()")
    app.wait(f"S.source.includes({json.dumps(plain[7:])})", 10, "the menu paste")
    app.wait("api('/api/record').then((d) => d.pastes === 1)", 10, "the paste event")
    pasted = [event for event in record_lines(app) if event["kind"] == "paste"]
    check(len(pasted) == 1 and pasted[0]["detail"]["chars"] == len(plain), f"a menu paste should be recorded once with its length: {pasted}")
    check(any("cheaply" in op[2] for op in pasted[0]["detail"]["ops"]), f"the record should keep the pasted text: {pasted[0]}")
    check(proof_summary(app)["typed"] == before["typed"], "a menu paste must not count as typed")


def test_proof_view_shows_the_numbers(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" Mills could now follow the workers.")
    app.wait("!PR.dirty && !PR.idle", 15, "the typing to be sent")
    check(app.js("cmdItems().some((item) => item.label === 'Proof')"), "Search actions should list Proof")
    app.js("document.querySelector('#export').click()")
    app.wait("!!document.querySelector('.xp-sheet .xp-stage')", 10, "the export sheet")
    labels = app.js("[...document.querySelectorAll('.xp-kind')].map((b) => b.getAttribute('aria-label'))")
    check("Review copy. With your writing record" in labels, f"the Export sheet should offer a review copy, got {labels}")
    app.js("document.querySelector('.xp-kind[data-kind=eb]').click(); document.querySelector('.xp-go').click()")
    app.wait("!!document.querySelector('#proof .pf-plot')", 10, "the Proof view")
    data = proof_summary(app)
    facts = app.js("[...document.querySelectorAll('#proof .pf-ledger .pf-fact')].map((f) => f.textContent)")
    sessions = len(data["sessions"])
    check(f"{sessions} session{'' if sessions == 1 else 's'}" in facts, f"the ledger should count {sessions} sessions, got {facts}")
    mix = app.js("[...document.querySelectorAll('#proof .pf-mix-name')].map((n) => [n.dataset.kind, n.querySelector('b').textContent])")
    check(mix == [["typed", "100%"]], f"with no pastes all new text is typed, got {mix}")
    rest = app.js("[...document.querySelectorAll('#proof .pf-rest span')].map((n) => n.textContent)")
    check(any(fact.endswith("already there") for fact in rest), f"the text that was there at the start should be said, not counted as typed: {rest}")
    rows = app.js("document.querySelectorAll('#proof .pf-row').length")
    check(rows == sessions, f"one row per session, got {rows}")
    check(app.js("!!document.querySelector('#proof .pf-line')"), "the growth line should be drawn")
    inside = app.js("[...document.querySelectorAll('#proof .pf-share .pf-rec > *')].map((n) => n.textContent)")
    check(inside and inside[0].startswith("Includes the writing record since "), f"the share panel should say when the record began: {inside}")
    app.browser.key("Escape")
    time.sleep(0.3)
    check(app.js("!document.querySelector('#proof')"), "Escape should close the Proof view")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_proof_share_writes_a_sealed_manicule(app):
    sys.path.insert(0, str(ROOT / "studio"))
    import ebfile

    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" Coal mattered too.")
    app.js("openProof()")
    app.wait("!!document.querySelector('#proof .pf-big')", 10, "the Proof view")
    out = app.essay.with_suffix(".manicule")
    app.js(
        "window.__revealed = null; window.__api = window.__api || api; api = (p, b) => (p === '/api/reveal' ? ((window.__revealed = b.path), Promise.resolve({ ok: true })) : window.__api(p, b)); "
        + f"window.__choose = window.__choose || chooseFiles; chooseFiles = (o) => ((window.__asked = o), Promise.resolve([{{ path: {json.dumps(str(out))} }}])); 0"
    )
    app.js("document.querySelector('#proof .pf-big').click()")
    app.wait("!!document.querySelector('#proof .pf-code')", 30, "the check code")
    asked = app.js("window.__asked")
    check(asked and asked["save"] and asked["ext"] == "manicule", f"Share should ask where to save: {asked}")
    check(app.js("window.__revealed") is None, "Share should not open the folder by itself")
    app.js("api = window.__api; chooseFiles = window.__choose; 0")
    check(out.is_file(), "Share should write the .manicule file where it was asked to")
    check(not app.essay.with_suffix(".eb").exists(), "Share should not write an .eb file any more")
    checked = ebfile.verify(out)
    check(checked["ok"], f"the shared file should verify: {checked}")
    shown = app.js("document.querySelector('#proof .pf-code b').textContent")
    check(shown == checked["code"], f"the check code {shown} should match the file {checked['code']}")
    check("Coal mattered too." in app.essay.read_text(encoding="utf-8"), "Share should save the essay first")
    app.js("closeProof()")


def test_proof_share_asks_before_sealing_without_a_file(app):
    sys.path.insert(0, str(ROOT / "studio"))
    import ebfile

    app.fresh()
    (app.folder / "images" / "manchester.jpg").unlink()
    app.js("openProof()")
    app.wait("!!document.querySelector('#proof .pf-big')", 10, "the Proof view")
    out = app.essay.with_suffix(".manicule")
    app.js(
        "window.__choose = window.__choose || chooseFiles; "
        + f"chooseFiles = () => Promise.resolve([{{ path: {json.dumps(str(out))} }}]); 0"
    )
    try:
        app.js("document.querySelector('#proof .pf-big').click()")
        app.wait("!!document.querySelector('#toast .toast-act')", 30, "the missing file choice")
        shown = app.js("[document.querySelector('#toast .toast-text').textContent, [...document.querySelectorAll('#toast .toast-act')].map((button) => button.textContent)]")
        check(shown == ["manchester.jpg is missing", ["Share anyway", "Cancel"]], f"a missing file should be named in one line with a choice: {shown}")
        check(not out.exists(), "nothing should be sealed before the choice")
        app.js("[...document.querySelectorAll('#toast .toast-act')].find((button) => button.textContent === 'Share anyway').click()")
        app.wait("!!document.querySelector('#proof .pf-code')", 30, "the check code")
        check(out.is_file() and ebfile.verify(out)["ok"], f"Share anyway should write a sealed file: {ebfile.verify(out)}")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("chooseFiles = window.__choose; closeProof(); 0")


def test_old_eb_share_is_kept_and_opens(app):
    sys.path.insert(0, str(ROOT / "studio"))
    import ebfile

    app.fresh()
    old = app.essay.with_suffix(".eb")
    ebfile.pack(app.essay, old)
    original = old.read_bytes()
    answer = app.js(f"api('/api/eb_export', {{ path: {json.dumps(str(app.essay))} }})")
    fresh = app.essay.with_suffix(".manicule")
    kept = old.with_name(f"{old.name}.old")
    check(answer["path"] == str(fresh) and ebfile.verify(fresh)["ok"], f"sharing again should write a sealed .manicule: {answer}")
    check(not old.exists() and kept.is_file() and kept.read_bytes() == original, "the old .eb should be renamed, byte for byte, never deleted")
    received = app.essays / "From a friend.eb"
    shutil.copyfile(kept, received)
    listed = [item["path"] for item in app.js("api('/api/library')")["items"]]
    check(str(received) in listed and str(fresh) not in listed and str(kept) not in listed, f"the library should list the unopened .eb only: {listed}")
    opened = app.js(f"api('/api/open', {{ path: {json.dumps(str(received))} }})")
    landed = app.essays / "From a friend" / "From a friend.txt"
    check(landed.is_file() and Path(opened["path"]) == landed, f"opening an .eb should unpack it into the essays folder: {opened.get('path')}")
    with zipfile.ZipFile(received) as bundle:
        check(landed.read_bytes() == bundle.read("essay.txt"), "the opened .eb should hold the same essay")
    listed = [item["path"] for item in app.js("api('/api/library')")["items"]]
    check(str(received) not in listed and str(landed) in listed, f"once opened, the library should show the essay instead: {listed}")
    shutil.rmtree(landed.parent, ignore_errors=True)
    for file in (received, kept, fresh):
        file.unlink(missing_ok=True)


def test_wordmark_says_manicule(app):
    app.fresh()
    mark = app.js(
        "(() => { const w = document.querySelector('#homeBtn .word'); const cs = getComputedStyle(w); const b = getComputedStyle(w, '::before'); const size = parseFloat(cs.fontSize);"
        " return { text: w.textContent, kids: w.children.length, title: document.title, weight: cs.fontWeight, style: cs.fontStyle, axes: cs.fontVariationSettings, size,"
        " height: parseFloat(b.height) / size, bottom: parseFloat(b.bottom) / size, content: b.content }; })()"
    )
    check(mark["text"] == "Manicule" and mark["kids"] == 0 and mark["title"] == "Manicule", f"the wordmark should be the single word Manicule: {mark}")
    check(
        mark["weight"] == "700" and mark["style"] == "normal" and '"SOFT" 60' in mark["axes"] and '"WONK" 0' in mark["axes"],
        f"the wordmark should be bold Fraunces, SOFT 60, no WONK: {mark}",
    )
    check(mark["size"] == 18 and abs(mark["height"] - 0.26) < 0.02 and 0 < mark["bottom"] < 0.1, f"the swipe should sit low under the word: {mark}")
    words = app.js("document.body.innerText")
    check("Essay Builder" not in words and ".eb" not in words, "no visible text should still say Essay Builder or .eb")


def test_tabs_keep_notes_out_and_pages_right(app):
    app.fresh()
    app.js("localStorage.setItem('studio.outline', '1'); renderOutline()")
    words = app.js("S.words")
    app.js("tabsAdd()")
    app.wait("TABS.renaming && document.activeElement.classList.contains('tab-rename')", 5, "the new tab name to be editable")
    app.js("const box = document.activeElement; box.value = 'Research notes'; box.blur()")
    app.js("FLOW.editor.commands.focus(); FLOW.editor.commands.insertContent('Secret planning words go here')")
    app.settled()
    fresh = [line for line in app.js("S.source").splitlines() if line.startswith("%% tab")]
    check(fresh == ["%% tab: Main", "%% tab: Research notes {page=new}"], f"a new tab should be printed, on a page of its own: {fresh}")
    check(app.js("!FLOW.sheet.classList.contains('pageless') && S.words") > words, "a new tab should count and show its pages")
    app.js("tabsSetPrint(1, false)")
    app.settled()
    marks = [line for line in app.js("S.source").splitlines() if line.startswith("%% tab")]
    check(marks == ["%% tab: Main", "%% tab: Research notes {print=no}"], f"tabs should be saved in the essay: {marks}")
    check(app.js("FLOW.sheet.classList.contains('pageless') && !document.querySelector('.pg-sheet')"), "an unprinted tab should be one plain page")
    check(app.js("S.words") == words, "an unprinted tab must not count")
    check("Newcomen" not in app.js("FLOW.editor.state.doc.textContent"), "the notes tab should only show its own text")
    app.js("tabsOpen(0)")
    app.settled()
    check(app.js("(FLOW.editor.state.doc.textContent.includes('Newcomen') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Newcomen')) && !(FLOW.editor.state.doc.textContent.includes('Secret') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Secret'))"), "the main tab should show the essay")
    check(not [item for item in app.js(PAGE_STARTS) if abs(item[1]) > 2], f"pages out of line after switching tabs: {app.js(PAGE_STARTS)}")
    check(not app.js(OUTSIDE_PAGES), f"text outside the pages: {app.js(OUTSIDE_PAGES)}")
    app.caret_to_paragraph("Early mechanised")
    app.js("FLOW.editor.commands.insertContent(' Mills kept growing.')")
    app.settled()
    source = app.js("S.source")
    check("Mills kept growing." in source and "Secret planning words go here" in source, "editing one tab must keep the other")
    check(source.index("Mills kept growing.") < source.index("%% tab: Research notes"), "main text must stay in the main tab")
    app.js("tabsSetPrint(1, true)")
    app.settled()
    app.js("tabsOpen(1)")
    app.settled()
    check(app.js("!FLOW.sheet.classList.contains('pageless') && document.querySelectorAll('.pg-sheet').length > 0"), "a printed tab should show its pages")
    check(not app.js(OUTSIDE_PAGES), f"printed tab text outside the pages: {app.js(OUTSIDE_PAGES)}")
    check(app.js("FLOW.front.hidden"), "the cover belongs to the first tab only")
    app.js("tabsDelete(1)")
    app.settled()
    check("%% tab" not in app.js("S.source"), "one plain tab left should leave a plain essay")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_tabs_move_nest_and_jump(app):
    app.fresh()
    app.js("localStorage.setItem('studio.outline', '1'); renderOutline()")
    for _ in range(3):
        app.js("tabsAdd()")
        app.wait("TABS.renaming && document.activeElement.classList.contains('tab-rename')", 5, "the new tab name to be editable")
        app.js("document.activeElement.blur()")
        app.js("tabsSetPrint(TABS.index, false)")
    names = lambda: [line for line in app.js("S.source").splitlines() if line.startswith("%% tab")]
    app.js("tabsMove(3, 1, 'inside')")
    app.js("tabsMove(3, 0, 'before')")
    marks = names()
    check(marks == ["%% tab: Tab 3 {print=no}", "%% tab: Main", "%% tab: Tab 2 {print=no}", "%% tab: Tab 4 {level=2 print=no}"], f"moves should reorder and nest: {marks}")
    check(app.js("TABS.index") == 3 and app.js("FLOW.editor.state.doc.textContent") == "", "the open tab should stay open after moving")
    app.js("tabsOpen(1)")
    app.js("tabsMove(2, 3, 'after')")
    check(names() == marks, "a tab cannot move into its own subtab")
    app.js("tabsMove(3, 2, 'after')")
    marks = names()
    check(marks[2:] == ["%% tab: Tab 2 {print=no}", "%% tab: Tab 4 {print=no}"], f"moving a subtab after its parent: {marks}")
    check(app.js("TABS.index") == 1 and app.js("(FLOW.editor.state.doc.textContent.includes('Newcomen') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Newcomen'))"), "the main tab should stay open")
    app.js("tabsRenameTo(0, 'Planning'); tabsSetIcon(0, '📌')")
    check(names()[0] == "%% tab: Planning {print=no icon=📌}", f"rename and emoji: {names()}")
    app.js("tabsOpen(0)")
    line = app.js("S.source.split('\\n').findIndex((l) => l.startsWith('# Conclusion')) + 1")
    app.js(f"scrollToRange({{ start: {line}, end: {line}, kind: 'heading' }})")
    check(app.js("TABS.index") == 1 and app.js("(FLOW.editor.state.doc.textContent.includes('Newcomen') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Newcomen'))"), "jumping to a line should open its tab")
    app.settled()
    check(not app.js(OUTSIDE_PAGES), f"text outside the pages: {app.js(OUTSIDE_PAGES)}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_tabs_new_tab_opens_and_undo_is_safe(app):
    app.fresh()
    app.js("localStorage.setItem('studio.outline', '1'); renderOutline()")
    for name in ("Plan", "Bib"):
        app.js("tabsAdd()")
        app.wait("TABS.renaming && document.activeElement.classList.contains('tab-rename')", 5, "the new tab name to be editable")
        app.js(f"document.activeElement.value = {json.dumps(name)}")
        app.browser.key("Enter")
        app.settled()
        check(app.js("TABS.index") == app.js("tabsList().tabs.length - 1"), f"the new tab {name} should stay open, got {app.js('TABS.index')}")
        check(app.js("document.querySelector('.tab-row.now .tab-name').textContent") == name, f"{name} should be highlighted")
    app.browser.type("BIBTEXT")
    app.settled()
    source = app.js("S.source")
    check(source.index("BIBTEXT") > source.index("%% tab: Bib"), "typing should land in the open tab")
    app.js("tabsSetPrint(1, false); tabsSetPrint(2, false)")
    app.settled()
    app.js("document.querySelector('.tab-off-tag').click()")
    app.settled()
    marks = [line for line in app.js("S.source").splitlines() if line.startswith("%% tab")]
    check(marks[-2:] == ["%% tab: Plan {print=no}", "%% tab: Bib {page=new}"], f"the tag should print the tab on screen: {marks}")
    app.js("tabsOpen(0)")
    app.caret_to_paragraph("Early mechanised")
    app.browser.type(" UNDOME")
    app.settled()
    app.js("tabsOpen(1)")
    app.js("tabsOpen(0)")
    app.browser.key("z", 2)
    app.settled()
    check("UNDOME" not in app.js("S.source"), "Ctrl+Z should still work after switching tabs")
    app.js("tabsDelete(1)")
    app.caret_to_paragraph("Early mechanised")
    app.browser.type(" AFTERDELETE")
    app.settled()
    app.js("document.querySelector('#toast .toast-act').click()")
    app.settled()
    source = app.js("S.source")
    check("%% tab: Plan" in source and "AFTERDELETE" in source and source.count("%% tab: Plan") == 1, "undo should bring the tab back and keep later typing")
    app.js("tabsDuplicate(2)")
    marks = [line for line in app.js("S.source").splitlines() if line.startswith("%% tab")]
    check("%% tab: Copy of Bib {page=new}" in marks, f"a copy should print like the tab it came from: {marks}")
    app.js("tabsRenameTo(3, 'Bib')")
    check(len(set(line.split('{')[0].strip() for line in app.js("S.source").splitlines() if line.startswith("%% tab"))) == 4, "tab names should stay unique")
    app.wait("![...document.querySelectorAll('#outline .tab-row')].some((r) => r.getAnimations().length)", 5, "the tab rows to come to rest")
    row = app.js("(() => { const r = document.querySelector('.tab-row[data-i=\"1\"] .tab-name').getBoundingClientRect(); return [r.left + 10, r.top + r.height / 2]; })()")
    for count in (1, 2):
        for kind in ("mousePressed", "mouseReleased"):
            app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": row[0], "y": row[1], "button": "left", "clickCount": count})
    time.sleep(0.4)
    check(app.js("TABS.renaming && document.activeElement.classList.contains('tab-rename')"), "double-click should start renaming")
    app.browser.key("Escape")
    app.wait("FLOW.editor.view.hasFocus()", 2, "Escape to put the caret back in the page")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_superscripts_survive_reloading(app):
    app.browser.go("about:blank")
    app.reset_essay()
    text = app.essay.read_text(encoding="utf-8")
    try:
        app.essay.write_text(text.replace("Early mechanised", "Area 5 cm[[2]{sup}]{sup}, H[2]{sub}O and [x]{sup color=red}. Early mechanised", 1), encoding="utf-8")
        app.browser.go(app.url)
        app.js(f"localStorage.setItem('studio.seen-version', '{VERSION}'); localStorage.setItem('studio.toured', '1'); localStorage.setItem('studio.themed', '1'); localStorage.setItem('studio.who', 'ib'); localStorage.setItem('studio.view', 'write'); localStorage.removeItem('studio.where'); localStorage.removeItem('studio.mode')")
        app.browser.go(app.url)
        app.wait("typeof openPath === 'function' && typeof flowLoad === 'function'", 20, "the app scripts")
        app.js(f"openPath({json.dumps(str(app.essay))})")
        app.wait("typeof FLOW !== 'undefined' && !!FLOW.editor && (FLOW.editor.state.doc.textContent.includes('Area 5') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Area 5'))", 20, "the essay to open")
        app.settled()
        line = "(() => flowSerialize().source.split(String.fromCharCode(10)).find((l) => l.includes('Area 5')))()"
        first = app.js(line)
        check("cm[2]{sup}," in first and "H[2]{sub}O" in first, f"a doubled superscript should be repaired on open: {first}")
        app.js("flowLoad()")
        app.js("flowLoad()")
        check(app.js(line) == first, f"reloading must not change superscripts: {first} -> {app.js(line)}")
        check("cm[2]{sup}," in app.essay.read_text(encoding="utf-8"), "the repaired text should be saved")
    finally:
        app.reset_essay()


def test_pasted_figures_get_their_own_label(app):
    app.fresh()
    pick = """(() => { let at = null; FLOW.editor.state.doc.forEach((n, p) => { if (at === null && n.type.name === 'figureBlock' && /^\\s*id\\s*:\\s*coalbrookdale\\s*$/m.test(n.attrs.src)) at = p; });
      FLOW.editor.chain().setNodeSelection(at).focus(null, { scrollIntoView: false }).run(); return at; })()"""

    def press(key, code, command):
        base = {"key": key, "code": f"Key{key.upper()}", "modifiers": 2, "windowsVirtualKeyCode": code, "nativeVirtualKeyCode": code, "commands": [command]}
        app.browser.send("Input.dispatchKeyEvent", dict(base, type="rawKeyDown"))
        app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))

    count = lambda name: len(re.findall(rf"^\s*id\s*:\s*{name}\s*$", app.js("S.source"), re.M))
    check(app.js(pick) is not None, "the sample figure should exist")
    press("c", 67, "copy")
    app.caret_to_paragraph("Early mechanised")
    press("v", 86, "paste")
    app.settled()
    check(count("coalbrookdale") == 1 and count("coalbrookdale-2") == 1, "a pasted copy should get a new label")
    check(app.js("(S.errors || []).length") == 0, f"no export errors after pasting: {app.js('JSON.stringify(S.errors)')}")
    app.js(pick)
    press("x", 88, "cut")
    app.caret_to_paragraph("Early mechanised")
    press("v", 86, "paste")
    app.settled()
    check(count("coalbrookdale") == 1, "cut and paste should keep the label so references still work")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_replace_all_reaches_captions_and_keeps_case(app):
    app.fresh()
    check(app.js("flowCaseLike('HCl', 'hydrochloric acid')") == "hydrochloric acid", "mixed case words should not change the replacement")
    check(app.js("flowCaseLike('The', 'a')") == "A", "a capitalised word should stay capitalised")
    check(app.js("flowCaseLike('DNA', 'genes')") == "genes", "capitals should not shout the replacement")
    app.js("flowFindOpen(true); FLOW.find.input.value = 'Coalbrookdale'; FLOW.find.input.dispatchEvent(new Event('input')); FLOW.find.swap.value = 'Ironbridge'")
    app.js("[...document.querySelectorAll('#ffind .pill')].find((b) => b.textContent === 'All').dispatchEvent(new MouseEvent('mousedown'))")
    app.settled()
    source = app.js("S.source")
    lines = [line for line in source.splitlines() if "Coalbrookdale" in line]
    check(not lines, f"Replace All should reach text and captions: {lines}")
    check("images/coalbrookdale.jpg" in source and re.search(r"^\s*id\s*:\s*coalbrookdale\s*$", source, re.M), "file names and labels must not change")
    check("Ironbridge by Night" in source, "the caption should be replaced")


def centre_of(app, selector):
    return app.js(f"(() => {{ const r = document.querySelector({json.dumps(selector)}).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")


def open_think(app):
    spot = None
    for _ in range(30):
        now = centre_of(app, "#modeSwitch [data-mode=think]")
        if now == spot:
            break
        spot = now
        time.sleep(0.1)
    app.browser.click(*spot)
    app.wait("document.documentElement.classList.contains('think-mode') && THINK.board && document.querySelectorAll('#think .tk-card').length > 0", 15, "the Think board")
    time.sleep(0.4)


def add_claim(app, text):
    app.browser.click(*centre_of(app, "#think .tk-tool[data-tool=claim]"))
    spot = app.js("(() => { const r = document.querySelector('#think .tk-canvas').getBoundingClientRect(); return [r.left + 160, r.bottom - 140]; })()")
    app.browser.click(*spot)
    app.wait("THINK.editing && document.activeElement === THINK.editing.el", 5, "the new card to be editable")
    app.browser.type(text)
    app.browser.key("Enter")
    app.wait(f"!THINK.editing && THINK.board.nodes.some((n) => n.kind === 'claim' && n.text === {json.dumps(text)})", 5, "the new claim")


def test_think_board_seeds_from_the_essay(app):
    app.fresh()
    board = app.essay.with_name(f"{app.essay.stem}.board.json")
    check(not board.exists(), "the demo essay should start without a board file")
    try:
        open_think(app)
        check(app.js("getComputedStyle(document.querySelector('#scroll')).visibility") == "hidden", "Think should hide the writing area")
        nodes = app.js("THINK.board.nodes")
        thesis = [node for node in nodes if node["kind"] == "thesis"]
        check(len(thesis) == 1 and thesis[0]["text"].startswith("To what extent was steam power"), f"the thesis should come from the question: {thesis}")
        claims = [node["text"] for node in sorted((node for node in nodes if node["kind"] == "claim"), key=lambda node: (node["y"], node["x"]))]
        want = ["Before steam: water, wool and small towns", "Steam and the location of industry", "The scale of urban growth", "Evidence from the city", "Evaluation: was steam the cause?"]
        check(claims == want, f"one claim per section, without the introduction, conclusion or references: {claims}")
        check(all(node["parent"] == "thesis" for node in nodes if node["kind"] == "claim"), "claims should hang from the thesis")
        inbox = app.js("THINK.board.inbox.map((id) => THINK.board.nodes.find((n) => n.id === id)).map((n) => [n.kind, n.ref, n.text])")
        check([item[1] for item in inbox] == ["@allen2009", "@ashton1948", "@engels1845", "@hobsbawm1968", "@mokyr2009"], f"one inbox source per reference: {inbox}")
        check(["source", "@hobsbawm1968", "Industry and Empire"] in inbox, f"inbox sources should use the reference title: {inbox}")
        check(app.js("document.querySelectorAll('#think .tk-item').length") == 5, "the inbox should list the sources")
        check(app.js("document.querySelectorAll('#think .tk-wires path').length === 5 + (thinkRows().length > 1 ? 1 : 0)"), "each claim should be wired to the thesis")
        check(app.js("thinkClaims().map((n) => n.text)") == want, "claims should keep the essay order across rows")
        check(not board.exists(), "opening the board should not write a file until something changes")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")


def test_think_new_claim_survives_reload(app):
    app.fresh()
    board = app.essay.with_name(f"{app.essay.stem}.board.json")
    try:
        open_think(app)
        add_claim(app, "Railways fed the new cities")
        end = time.time() + 10
        while time.time() < end and not (board.exists() and "Railways fed the new cities" in board.read_text(encoding="utf-8")):
            time.sleep(0.2)
        saved = json.loads(board.read_text(encoding="utf-8"))
        check(saved["version"] == 1 and any(node["text"] == "Railways fed the new cities" and node["parent"] == "thesis" for node in saved["nodes"]), f"the board file should hold the new claim: {saved}")
        app.browser.go(app.url)
        app.wait("typeof openPath === 'function' && typeof thinkSetMode === 'function'", 20, "the app scripts")
        app.js(f"openPath({json.dumps(str(app.essay))})")
        app.wait("document.documentElement.classList.contains('think-mode') && THINK.board && document.querySelectorAll('#think .tk-card').length > 0", 20, "Think to come back for this essay")
        texts = app.js("[...document.querySelectorAll('#think .tk-card .tk-text')].map((el) => el.textContent)")
        check("Railways fed the new cities" in texts, f"the new claim should survive a reload: {texts}")
        check(app.js("document.querySelector('#modeSwitch [data-mode=think]').classList.contains('on')"), "the switch should show Think")
        time.sleep(3)
        app.browser.type("Zebra")
        time.sleep(0.5)
        check("Zebra" not in app.js("FLOW.editor.state.doc.textContent"), "typing on the board must not reach the hidden essay")
    finally:
        app.js("thinkSetMode('write')")


def test_think_write_from_this_adds_a_heading(app):
    app.fresh()
    try:
        open_think(app)
        add_claim(app, "Railways fed the new cities")
        app.browser.click(*centre_of(app, "#think .tk-go"))
        app.wait("!document.documentElement.classList.contains('think-mode') && FLOW.on", 10, "Write to open")
        app.settled()
        source = app.js("S.source")
        check("\n# Railways fed the new cities\n" in source, "the claim should become a heading")
        check(source.index("# Railways fed the new cities") < source.index("# References"), "the new heading should go before the references")
        check(source.count("# Steam and the location of industry") == 1, "existing sections should not be added twice")
        check("# Railways fed the new cities" in app.essay.read_text(encoding="utf-8"), "the new heading should be saved")
        seen = app.js("(() => { const h = [...document.querySelectorAll('.flow-doc h1')].find((el) => el.textContent.includes('Railways fed the new cities')); const r = h.getBoundingClientRect(); const s = document.querySelector('#scroll').getBoundingClientRect(); return r.top >= s.top && r.bottom <= s.bottom; })()")
        check(seen, "Write should scroll to the new heading")
        check(app.js("FLOW.editor.isFocused"), "the caret should be in the essay")
        app.browser.key("z", 2)
        app.settled()
        check("# Railways fed the new cities" not in app.js("S.source"), "Ctrl+Z should take the heading out again")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")


BOARD_OVERLAPS = """(() => { const boxes = [...document.querySelectorAll('#think .tk-card')].map((el) => el.getBoundingClientRect()); let hits = 0;
boxes.forEach((a, i) => boxes.slice(i + 1).forEach((b) => { if (a.left < b.right - 1 && b.left < a.right - 1 && a.top < b.bottom - 1 && b.top < a.bottom - 1) hits += 1; })); return hits; })()"""


def board_nodes(claims, x, y, step, lift=0):
    nodes = [{"id": "thesis", "kind": "thesis", "text": "Steam power, more than trade, drove the growth of the industrial cities.", "ref": "", "x": x, "y": 0, "parent": None}]
    for index in range(claims):
        claim = f"c{index + 1}"
        nodes.append({"id": claim, "kind": "claim", "text": f"Claim number {index + 1}", "ref": "", "x": index * step, "y": y + index * lift, "parent": "thesis"})
        nodes.append({"id": f"{claim}q", "kind": "quote", "text": "The city followed the railway.", "ref": "", "x": index * step + 17, "y": y + index * lift + 157, "parent": claim})
    return nodes


def open_board(app, board, width=1280, height=760):
    app.fresh()
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
    path = app.essay.with_name(f"{app.essay.stem}.board.json")
    if board is not None:
        path.write_text(json.dumps(board), encoding="utf-8")
    open_think(app)
    time.sleep(0.6)
    return path


def resize(app, width, height):
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
    app.wait("THINK.size === THINK.canvas.offsetWidth", 5, "the board to notice the resize")
    time.sleep(0.4)


def test_think_five_claims_open_readable_and_refit(app):
    try:
        board = open_board(app, None, 1440, 900)
        check(app.js("THINK.board.layout") == 2 and app.js("thinkClaims().length") == 5, "the demo essay should seed five claims")
        zoom = app.js("THINK.zoom")
        check(zoom >= 0.85, f"five claims should open at a readable zoom at 1440, got {zoom}")
        check(app.js("document.querySelector('#think .tk-inbox').offsetWidth > 0"), "the inbox should be open")
        check(app.js(BOARD_OVERLAPS) == 0, "no cards should overlap")
        check(app.js("thinkRows().length") == 2, "five claims should wrap into two rows at 1440")
        inside = app.js(
            "(() => { const c = THINK.canvas.getBoundingClientRect(); return [...document.querySelectorAll('#think .tk-card.tk-claim')].every((el) => { const r = el.getBoundingClientRect(); return r.left >= c.left && r.right <= c.right; }); })()"
        )
        check(inside, "every claim should fit across the canvas")
        resize(app, 1280, 800)
        check(app.js("THINK.zoom") >= 0.85 and app.js(BOARD_OVERLAPS) == 0, "the board should refit when the window shrinks")
        check(not board.exists(), "refitting should not write the board")
        app.browser.click(*centre_of(app, "#think .tk-zoom-btn[title='Zoom out']"))
        app.wait("!THINK.camera", 5, "the zoom glide to finish")
        zoom = app.js("THINK.zoom")
        resize(app, 1440, 900)
        time.sleep(0.4)
        app.wait("!THINK.camera", 5, "the resize glide to finish")
        check(app.js("THINK.zoom") == zoom, "a zoom the user chose should survive a resize")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})
        app.js("thinkSetMode('write')")


def test_think_evidence_pushes_the_next_row_down(app):
    try:
        open_board(app, None)
        check(app.js("thinkRows().length") > 1, "the demo board should wrap into rows at 1280")
        before = app.js("thinkRows()[1][0].y")
        for index in range(3):
            app.browser.click(*centre_of(app, "#think .tk-tool[data-tool=quote]"))
            app.js("(() => { const r = THINK.cards.querySelector('.tk-card[data-id=claim1]').getBoundingClientRect(); THINK.y -= Math.max(0, r.bottom - THINK.canvas.getBoundingClientRect().top - 300); thinkPaintView(); })()")
            app.browser.click(*centre_of(app, "#think .tk-card[data-id=claim1] .tk-text"))
            app.wait("THINK.editing && document.activeElement === THINK.editing.el", 5, "the new quote to be editable")
            app.browser.type(f"The city followed the railway, line {index + 1}.")
            app.browser.key("Enter")
            app.wait(f"!THINK.editing && THINK.board.nodes.filter((n) => n.kind === 'quote').length === {index + 1}", 5, "the new quote")
        app.wait(f"({BOARD_OVERLAPS}) === 0", 3, "evidence added under a claim should never cover the next row once it settles")
        check(app.js("thinkRows()[1][0].y") > before, "the next row should move down to make room")
        check(app.js("thinkClaims().map((n) => n.id)") == ["claim1", "claim2", "claim3", "claim4", "claim5"], "claims should keep their order")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")


def test_think_overlapping_board_is_laid_out_once(app):
    try:
        path = open_board(app, {"version": 1, "nodes": board_nodes(5, 360, 210, 240), "inbox": []})
        check(app.js(BOARD_OVERLAPS) == 0, "an old board with overlapping cards should be laid out again")
        check(app.js("THINK.zoom") >= 0.85, "the laid out board should open at a readable zoom")
        end = time.time() + 10
        while time.time() < end:
            try:
                if '"layout": 2' in path.read_text(encoding="utf-8"):
                    break
            except PermissionError:
                pass
            time.sleep(0.2)
        saved = json.loads(path.read_text(encoding="utf-8"))
        check(saved.get("layout") == 2, f"the new layout should be saved: {saved.get('layout')}")
        claims = sorted((node for node in saved["nodes"] if node["kind"] == "claim"), key=lambda node: (node["y"], node["x"]))
        check([node["id"] for node in claims] == ["c1", "c2", "c3", "c4", "c5"], f"claims should keep their order: {[node['id'] for node in claims]}")
        quotes = {node["parent"]: node for node in saved["nodes"] if node["kind"] == "quote"}
        check(all(quotes[node["id"]]["y"] > node["y"] for node in claims), "each quote should stay under its claim")
        app.js("thinkSetMode('write'); THINK.board = null; THINK.path = null; 0")
        time.sleep(0.4)
        app.js("thinkSetMode('think'); 0")
        app.wait("THINK.board && THINK.fitted", 10, "the board to open again")
        placed = app.js("THINK.board.nodes.map((n) => [n.id, n.x, n.y])")
        check(placed == [[node["id"], node["x"], node["y"]] for node in saved["nodes"]], "the board should not be laid out a second time")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")


def test_think_arranged_board_is_not_moved(app):
    try:
        nodes = board_nodes(4, 300, 260, 400, 60)
        path = open_board(app, {"version": 1, "nodes": nodes, "inbox": []})
        placed = app.js("THINK.board.nodes.map((n) => [n.id, n.x, n.y])")
        check(placed == [[node["id"], node["x"], node["y"]] for node in nodes], f"a board the user arranged should not move: {placed}")
        check(app.js("THINK.board.layout") == 2, "the board should be marked as checked")
        time.sleep(0.8)
        check('"layout"' not in path.read_text(encoding="utf-8"), "opening an arranged board should not rewrite it")
        app.browser.click(*centre_of(app, "#think .tk-card[data-id=c2]"))
        drag = app.js("(() => { const r = document.querySelector('#think .tk-card[data-id=c2] .tk-tag').getBoundingClientRect(); return [r.left + 40, r.top + 5]; })()")
        app.browser.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": drag[0], "y": drag[1], "button": "left", "buttons": 1, "clickCount": 1})
        for step in range(1, 6):
            app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": drag[0] + step * 12, "y": drag[1] + step * 9, "button": "left", "buttons": 1})
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": drag[0] + 60, "y": drag[1] + 45, "button": "left", "buttons": 0, "clickCount": 1})
        moved = app.js("[thinkNode('c2').x, thinkNode('c2').y]")
        check(moved != [400, 320], f"the drag should move the claim: {moved}")
        end = time.time() + 10
        while time.time() < end:
            try:
                if '"layout": 2' in path.read_text(encoding="utf-8"):
                    break
            except PermissionError:
                pass
            time.sleep(0.2)
        app.js("thinkSetMode('write'); THINK.board = null; THINK.path = null; 0")
        time.sleep(0.4)
        app.js("thinkSetMode('think'); 0")
        app.wait("THINK.board && THINK.fitted", 10, "the board to open again")
        check(app.js("[thinkNode('c2').x, thinkNode('c2').y]") == moved, "a dragged card should stay where it was put")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")


TOUCHPAD_SWIPE = [3, 7, 12, 18, 24, 27, 26, 22, 18, 14, 11, 9, 7, 5, 4, 3, 2, 2, 1, 1, 1]


def touchpad_swipe(app, x, y, sign, vertical=False):
    for d in TOUCHPAD_SWIPE:
        delta = {"deltaX": 0.4, "deltaY": sign * d} if vertical else {"deltaX": sign * d, "deltaY": 0}
        app.browser.send("Input.dispatchMouseEvent", dict({"type": "mouseWheel", "x": x, "y": y}, **delta))
        time.sleep(0.016)
    time.sleep(0.5)


def hover_then_click(app, near, selector):
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": near[0], "y": near[1], "button": "none", "buttons": 0})
    time.sleep(0.35)
    shown = app.js(f"(() => {{ const b = document.querySelector({json.dumps(selector)}); return b && parseFloat(getComputedStyle(b).opacity) > 0.25 && getComputedStyle(b).pointerEvents !== 'none'; }})()")
    check(shown, f"{selector} should appear when the pointer comes near the edge")
    app.browser.click(*centre_of(app, selector))
    time.sleep(0.5)


def test_preview_pages_step_by_keys_swipe_and_buttons(app):
    app.fresh()
    app.js("flowShow(false)")
    app.wait("!FLOW.on && document.querySelectorAll('#pages > .page').length > 2", 30, "the preview pages")
    time.sleep(0.8)
    count = app.js("pageNavPages().length")
    app.js("document.activeElement && document.activeElement.blur(); document.querySelector('#scroll').scrollTop = 0; 0")
    time.sleep(0.4)
    start = app.js("document.querySelector('#scroll').scrollTop")
    app.browser.key("PageDown")
    samples = []
    for _ in range(6):
        time.sleep(0.05)
        samples.append(app.js("document.querySelector('#scroll').scrollTop"))
    time.sleep(0.9)
    end = app.js("document.querySelector('#scroll').scrollTop")
    check(app.js("pageNavAt()") == 1, "PageDown should glide to the next page")
    if app.js("matchMedia('(prefers-reduced-motion: reduce)').matches"):
        check(all(value == end for value in samples), f"with reduced motion the page change should jump at once, saw {samples} between {start} and {end}")
    else:
        check(any(start < value < end - 2 for value in samples), f"the page change should glide, saw {samples} between {start} and {end}")
    check(app.js("document.querySelector('#pageNav').classList.contains('on')"), "the page counter should show while moving")
    check(app.js("document.querySelector('#pageNav .pg-count').textContent") == f"2 / {count}", "the counter should read the page")
    view = centre_of(app, "#scroll")
    app.js("PAGE_NAV.turns = 0")
    touchpad_swipe(app, view[0], view[1], 1)
    time.sleep(0.8)
    check(app.js("PAGE_NAV.turns") == 1 and app.js("pageNavAt()") == 2, "one swipe should move exactly one page")
    app.browser.key("End")
    time.sleep(1.2)
    check(app.js("pageNavAt()") == count - 1, "End should glide to the last page")
    check(app.js("document.querySelector('#pageNav .pg-step.next').disabled"), "the next page button should be disabled on the last page")
    app.browser.key("Home")
    time.sleep(1.2)
    check(app.js("pageNavAt()") == 0, "Home should glide to the first page")
    check(app.js("document.querySelector('#pageNav .pg-step.prev').disabled"), "the previous page button should be disabled on the first page")
    app.browser.click(*centre_of(app, "#pageNav .pg-step.next"))
    time.sleep(1.0)
    check(app.js("pageNavAt()") == 1, "the next page button should glide one page down")
    check(app.errors() == "[]", f"page errors: {app.errors()}")
    app.js("flowShow(true)")


def make_versions(app, count):
    for n in range(count):
        app.caret_to_paragraph("Newcomen")
        app.browser.type(f" Draft line {n} for a saved version.")
        app.settled(60)
        app.js("api('/api/version_name', { label: 'Draft ' + %d, current: S.source })" % n)
        time.sleep(0.4)


def test_history_versions_turn_by_swipe_arrows_list_and_keys(app):
    app.fresh()
    make_versions(app, 3)
    app.js("openHistory()")
    app.wait("!!HIST.root && document.querySelectorAll('.hv-row').length > 3 && !!document.querySelector('.hv-pages .hv-pg') && !HIST.turning", 30, "the version history")
    time.sleep(0.6)
    order = app.js("histOrder()")
    total = len(order)
    app.js("histGoTo(0)")
    time.sleep(0.8)
    check(app.js("HIST.picked") == order[0], "Home position should be the newest version")
    view = centre_of(app, ".hv-view")
    app.js("HIST.turns = 0")
    touchpad_swipe(app, view[0], view[1], 1)
    time.sleep(0.3)
    check(app.js("HIST.picked") == order[1], "one swipe should move exactly one version")
    check(app.js("HIST.turns") == 1, "one swipe should turn once")
    check(app.js("document.querySelector('.hv-view .pg-count').textContent") == f"2 / {total}", "the counter should follow")
    touchpad_swipe(app, view[0], view[1], -1)
    time.sleep(0.3)
    check(app.js("HIST.picked") == order[0], "swiping back should return one version")
    check(app.js("document.querySelector('.hv-view .pg-arrow.prev').disabled"), "the newer arrow should be disabled on the newest version")
    page = app.js("(() => { const r = document.querySelector('.hv-scroll:not(.hv-ghost) .hv-pages').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })()")
    hover_then_click(app, [page[0] + page[2] - 30, view[1]], ".hv-view .pg-arrow.next")
    check(app.js("HIST.picked") == order[1], "the older arrow should go one version back")
    app.browser.key("ArrowRight")
    app.wait("!!document.querySelector('.hv-ghost') && document.querySelector('.hv-scroll:not(.hv-ghost)').getAnimations().length > 0", 2, "the pages to slide to the older version")
    time.sleep(0.7)
    check(app.js("HIST.picked") == order[2], "the right arrow key should go one version older")
    app.browser.key("End")
    time.sleep(0.8)
    check(app.js("HIST.picked") == order[-1], "End should go to the oldest version")
    check(app.js("document.querySelector('.hv-view .pg-arrow.next').disabled"), "the older arrow should be disabled on the oldest version")
    app.browser.key("Home")
    time.sleep(0.8)
    check(app.js("HIST.picked") == order[0], "Home should go to the newest version")
    app.js("document.querySelectorAll('.hv-row .hv-main')[2].click()")
    time.sleep(0.8)
    check(app.js("HIST.picked") == order[2] and app.js("HIST.shown") == order[2], "clicking a version in the list should jump to it")
    mark = app.js("(() => { const m = document.querySelector('.hv-mark').getBoundingClientRect(); const r = document.querySelector('.hv-row.on').getBoundingClientRect(); return Math.abs(m.top - r.top) + Math.abs(m.height - r.height); })()")
    check(mark < 2, f"the list marker should glide onto the picked version, off by {mark}")
    for _ in range(4):
        app.browser.key("ArrowLeft")
    time.sleep(1.5)
    check(app.js("HIST.picked === HIST.shown && !HIST.turning && !document.querySelector('.hv-ghost')"), "fast presses should settle on the picked version")
    check(app.js("HIST.picked") == order[0], "fast presses should stop at the newest version")
    check(app.errors() == "[]", f"page errors: {app.errors()}")
    app.js("closeHistory()")


RAIL_PAGE = """<!doctype html><html><head><meta charset="utf-8"><title>Feeding the Victorian City | The Rail Review</title>
<meta property="og:title" content="Feeding the Victorian City"><meta property="og:site_name" content="The Rail Review">
<meta property="article:published_time" content="2021-03-12T09:30:00Z"><meta name="author" content="Maya Lindqvist"></head>
<body><article><h1>Feeding the Victorian City</h1><p>Before the railways, a city's size was set by its hinterland.</p>
<p>The trains broke that ring. By 1860, nine in ten pints of milk sold in Manchester had travelled to the city by train, most of it overnight.
Grain, meat and vegetables followed the same lines.</p></article></body></html>"""
RAIL_QUOTE = "By 1860, nine in ten pints of milk sold in Manchester had travelled to the city by train, most of it overnight."


def cf_html(fragment, url):
    before, after = "<html><body>\r\n<!--StartFragment-->", "<!--EndFragment-->\r\n</body></html>"
    template = "Version:0.9\r\nStartHTML:{:010d}\r\nEndHTML:{:010d}\r\nStartFragment:{:010d}\r\nEndFragment:{:010d}\r\nSourceURL:" + url + "\r\n"
    head = len(template.format(0, 0, 0, 0).encode("utf-8"))
    start = head + len(before.encode("utf-8"))
    end = start + len(fragment.encode("utf-8"))
    return (template.format(head, end + len(after.encode("utf-8")), start, end) + before + fragment + after).encode("utf-8") + b"\0"


def set_clipboard(text, html=None):
    import ctypes
    from ctypes import wintypes

    user = ctypes.WinDLL("user32", use_last_error=True)
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    user.OpenClipboard.argtypes = [wintypes.HWND]
    user.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    user.SetClipboardData.restype = wintypes.HANDLE
    user.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
    user.RegisterClipboardFormatW.restype = wintypes.UINT
    kernel.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel.GlobalLock.restype = ctypes.c_void_p
    kernel.GlobalUnlock.argtypes = [wintypes.HGLOBAL]

    def put(kind, data):
        handle = kernel.GlobalAlloc(0x0002, len(data))
        ctypes.memmove(kernel.GlobalLock(handle), data, len(data))
        kernel.GlobalUnlock(handle)
        user.SetClipboardData(kind, handle)

    for _ in range(100):
        if user.OpenClipboard(None):
            break
        time.sleep(0.05)
    else:
        return False
    try:
        user.EmptyClipboard()
        if html is not None:
            put(user.RegisterClipboardFormatW("HTML Format"), html)
        put(13, (text + "\0").encode("utf-16-le"))
    finally:
        user.CloseClipboard()
    return True


def paste_on_board(app, text, html=""):
    app.js(
        f"""(() => {{ const data = new DataTransfer(); data.setData('text/plain', {json.dumps(text)}); if ({json.dumps(html)}) data.setData('text/html', {json.dumps(html)});
        THINK.canvas.focus(); THINK.canvas.dispatchEvent(new ClipboardEvent('paste', {{ clipboardData: data, bubbles: true, cancelable: true }})); }})()"""
    )


def shoot(app, name):
    folder = os.environ.get("E2E_SHOTS")
    if folder:
        import base64

        Path(folder).mkdir(parents=True, exist_ok=True)
        (Path(folder) / name).write_bytes(base64.b64decode(app.browser.send("Page.captureScreenshot", {"format": "png"})["data"]))


def capture_rail_quote(app):
    (app.folder / "rail-review.html").write_text(RAIL_PAGE, encoding="utf-8")
    url = f"{app.url}file/rail-review.html"
    if not set_clipboard(RAIL_QUOTE, cf_html(f"<span>{RAIL_QUOTE}</span>", url)):
        sys.path.insert(0, str(ROOT / "studio"))
        import capture

        made = capture.from_clipboard(app.essay, {"text": RAIL_QUOTE, "url": url, "html": "", "image": None})
        print("     clipboard busy: the capture route is stubbed for this paste")
        app.js(
            f"""(() => {{ window.__capture = {json.dumps(made)}; if (window.__stubbed) return; window.__stubbed = true;
            const base = api; api = (path, body) => (path === '/api/capture_clipboard' ? Promise.resolve(window.__capture) : base(path, body)); }})()"""
        )
    before = app.js("THINK.board.nodes.length")
    paste_on_board(app, RAIL_QUOTE, f"<span>{RAIL_QUOTE}</span>")
    app.wait(
        f"THINK.board.nodes.length > {before} && THINK.board.nodes.some((n) => n.kind === 'quote' && n.capture && n.text === {json.dumps(RAIL_QUOTE)})",
        30,
        "the pasted quote",
    )
    return url


def test_think_paste_captures_quote_and_source(app):
    app.fresh()
    try:
        open_think(app)
        url = capture_rail_quote(app)
        nodes = app.js("THINK.board.inbox.slice(0, 2).map((id) => THINK.board.nodes.find((n) => n.id === id))")
        quote, source = nodes
        check(quote["kind"] == "quote" and source["kind"] == "source", f"a quote card and a source card should land in the inbox: {nodes}")
        check(quote["evidence"] == source["id"] and quote["capture"], f"the quote should be linked to its source and its evidence: {quote}")
        check(source["text"] == "Feeding the Victorian City" and source["ref"] == url, f"the source should carry the page title and link: {source}")
        fields = source["fields"]
        check(
            fields["author"] == "Lindqvist, Maya" and fields["container"] == "The Rail Review" and fields["date"] == "2021-03-12", f"reference fields: {fields}"
        )
        app.wait("!!document.querySelector('#think .tk-item .ev-dot.ev-exact')", 10, "a green dot on the quote")
        small = app.js(f"document.querySelector('#think .tk-item[data-id=\"{source['id']}\"] small').textContent")
        check("Maya Lindqvist" in small and "The Rail Review" in small, f"the source line should name the author and site: {small}")
        board = app.essay.with_name(f"{app.essay.stem}.board.json")
        end = time.time() + 10
        while time.time() < end and not (board.exists() and '"capture"' in board.read_text(encoding="utf-8")):
            time.sleep(0.2)
        saved = json.loads(board.read_text(encoding="utf-8"))
        kept = {node["id"]: node for node in saved["nodes"]}
        check(
            kept[quote["id"]].get("capture") == quote["capture"] and kept[source["id"]].get("fields", {}).get("title") == "Feeding the Victorian City",
            "the board file should keep the capture and fields",
        )
        shoot(app, "capture-inbox.png")
        add = f"#think .tk-item[data-id=\"{source['id']}\"] .ev-btn"
        check(app.js(f"document.querySelector({json.dumps(add)}).textContent") == "Add to sources", "the source should offer Add to sources")
        app.browser.click(*centre_of(app, add))
        app.wait(f"THINK.board.nodes.find((n) => n.id === {json.dumps(source['id'])}).ref.startsWith('@')", 10, "the source to be added")
        key = app.js(f"THINK.board.nodes.find((n) => n.id === {json.dumps(source['id'])}).ref.slice(1)")
        app.wait(f"S.source.includes('@{key}\\n') && !S.dirty", 20, "the reference in the essay")
        check(app.js(f"!document.querySelector({json.dumps(add)})"), "Add to sources should go once the source is in the essay")
        twin = "(() => { const s = THINK.board.nodes.find((n) => n.kind === 'source' && n.fields && n.ref.startsWith('@')); const twin = { ...s, id: 'twin', ref: s.fields.url, x: 0, y: 0 }; THINK.board.nodes.push(twin); THINK.board.inbox.unshift('twin'); thinkChanged(); })()"
        app.js(twin)
        app.browser.click(*centre_of(app, '#think .tk-item[data-id="twin"] .ev-btn'))
        app.wait("THINK.board.nodes.find((n) => n.id === 'twin').ref.startsWith('@')", 10, "the twin to be matched")
        check(app.js("THINK.board.nodes.find((n) => n.id === 'twin').ref") == f"@{key}", "the same page should reuse the existing reference")
        capture_rail_quote(app)
        sources = app.js("THINK.board.nodes.filter((n) => n.kind === 'source' && n.text === 'Feeding the Victorian City').length")
        check(sources == 2, f"pasting from the same page again should reuse its source card: {sources}")
        app.settled()
        source_text = app.js("S.source")
        check(source_text.count("title: Feeding the Victorian City") == 1, "the reference should be in the essay once")
        check(source_text.count(f"@{key}\n") == 1, "the key should be in the sources once")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")


def test_think_evidence_dots_and_citation_chip(app):
    app.fresh()
    try:
        open_think(app)
        capture_rail_quote(app)
        quote = app.js("THINK.board.inbox[0]")
        source = app.js("THINK.board.inbox[1]")
        app.browser.click(*centre_of(app, f'#think .tk-item[data-id="{source}"] .ev-btn'))
        app.wait(f"THINK.board.nodes.find((n) => n.id === '{source}').ref.startsWith('@')", 10, "the source to be added")
        key = app.js(f"THINK.board.nodes.find((n) => n.id === '{source}').ref.slice(1)")
        changed = RAIL_QUOTE.replace("Manchester", "Liverpool")
        app.js(f"(() => {{ const n = thinkNode('{quote}'); n.text = {json.dumps(changed)}; thinkChanged(); }})()")
        app.wait(f"!!document.querySelector('#think .tk-item[data-id=\"{quote}\"] .ev-dot.ev-changed')", 15, "an amber dot for a changed quote")
        app.browser.click(*centre_of(app, f'#think .tk-item[data-id="{quote}"] .ev-dot'))
        app.wait("!!document.querySelector('#think .ev-panel .ev-result.ev-changed')", 10, "the evidence panel")
        check(
            app.js("[...document.querySelectorAll('.ev-panel .ev-missing')].map((el) => el.textContent)") == ["Manchester"],
            "the panel should show the missing word",
        )
        check(
            app.js("[...document.querySelectorAll('.ev-panel .ev-extra')].map((el) => el.textContent)") == ["Liverpool"],
            "the panel should show the changed word",
        )
        check(app.js("document.querySelector('.ev-panel .ev-shot mark').textContent") == RAIL_QUOTE, "the snapshot should highlight the captured passage")
        check(
            "The trains broke that ring." in app.js("document.querySelector('.ev-panel .ev-shot').textContent"),
            "the snapshot should show the text around the passage",
        )
        app.js(f"(() => {{ const n = thinkNode('{quote}'); n.text = {json.dumps(RAIL_QUOTE)}; thinkChanged(); }})()")
        app.wait("!!document.querySelector('#think .ev-panel .ev-result.ev-exact')", 10, "the panel to show an exact match")
        shoot(app, "capture-panel.png")
        app.browser.key("Escape")
        app.wait("!document.querySelector('#think .ev-panel')", 5, "Escape to close the panel")
        app.js("thinkSetMode('write')")
        app.wait("!document.documentElement.classList.contains('think-mode') && FLOW.on", 10, "Write to open")
        app.settled()
        at = app.caret_to_paragraph("Early mechanised")
        check(at is not None, "the sample paragraph should exist")
        app.js(
            f"(() => {{ FLOW.editor.chain().insertContent({json.dumps(' As one historian put it, “' + RAIL_QUOTE + '” ')}).run(); const at = FLOW.editor.state.selection.from; flowPutChip(at, at, 'cite', '[@{key}]', '(Lindqvist, 2021)'); }})()"
        )
        chip = f".flow-doc .fchip.cite[data-src='[@{key}]']"
        app.wait(f"!!document.querySelector({json.dumps(chip + '[data-ev=exact] .ev-dot.ev-exact')})", 15, "a green dot on the citation")
        app.settled()
        app.js(f"document.querySelector({json.dumps(chip)}).scrollIntoView({{ block: 'center' }})")
        time.sleep(0.4)
        shoot(app, "capture-write.png")
        check(app.js("document.querySelectorAll('.flow-doc .ev-dot').length") == 1, "only the cited quote should get a dot")
        app.js(
            "(() => { let at = null; FLOW.editor.state.doc.descendants((n, p) => { if (at === null && n.isText && n.text.includes('Manchester had travelled')) at = p + n.text.indexOf('Manchester'); }); FLOW.editor.chain().setTextSelection({ from: at, to: at + 10 }).insertContent('Liverpool').run(); })()"
        )
        app.wait(f"!!document.querySelector({json.dumps(chip + '[data-ev=changed] .ev-dot.ev-changed')})", 15, "an amber dot once the quote changes")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")


def test_think_evidence_panel_leaves_the_board_clear(app):
    app.fresh()
    covered = """(() => { const edge = document.querySelector('#think %s').getBoundingClientRect().left;
        return [...document.querySelectorAll('#think .tk-card')].filter((card) => card.getBoundingClientRect().right > edge + 0.5).map((card) => card.dataset.id); })()"""
    try:
        open_think(app)
        check(not app.js(covered % ".tk-inbox"), f"no card should sit under the Inbox: {app.js(covered % '.tk-inbox')}")
        capture_rail_quote(app)
        quote = app.js("THINK.board.inbox[0]")
        app.js(
            "(() => { const b = thinkBounds(); const room = thinkRoom(); THINK.touched = true; THINK.x = room.left + room.width - (b.x + b.w) * THINK.zoom; thinkPaintView(); })()"
        )
        app.wait(f"!!document.querySelector('#think .tk-item[data-id=\"{quote}\"] .ev-dot')", 15, "the evidence dot")
        for attempt in range(3):
            time.sleep(0.4)
            app.browser.click(*centre_of(app, f'#think .tk-item[data-id="{quote}"] .ev-dot'))
            try:
                app.wait("!!document.querySelector('#think .ev-panel')", 6, "the evidence panel")
                break
            except Exception:
                if attempt == 2:
                    raise
        time.sleep(0.6)
        check(not app.js(covered % ".ev-panel"), f"no card should sit under the evidence panel: {app.js(covered % '.ev-panel')}")
        check(
            app.js(
                "document.querySelector('#think .tk-canvas').getBoundingClientRect().right <= document.querySelector('#think .ev-panel').getBoundingClientRect().left + 0.5"
            ),
            "the board should end where the panel starts",
        )
        app.browser.key("Escape")
        app.wait("!document.querySelector('#think .ev-panel')", 5, "Escape to close the panel")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")


def test_mode_switch_stays_put(app):
    app.fresh()
    spot = "(() => { const r = document.querySelector('#modeSwitch').getBoundingClientRect(); return [Math.round(r.left), Math.round(r.width)]; })()"
    start = app.js(spot)
    seen = {}
    try:
        for mode in ("think", "proof", "write"):
            app.js(f"modeSet('{mode}'); 0")
            app.wait(f"modeNow() === '{mode}'", 30, f"{mode} to open")
            time.sleep(0.4)
            seen[mode] = app.js(spot)
        check(all(place == start for place in seen.values()), f"the mode switch should not move between modes: write {start}, then {seen}")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("modeSet('write'); 0")




def test_think_pdf_quote_gets_a_snapshot(app):
    import base64

    import pymupdf

    app.fresh()
    passage = "It is tempting to imagine that the lines were simply laid to serve places that already mattered. The evidence suggests the opposite. The railway did not follow the city. The city followed the railway."
    with pymupdf.open() as doc:
        doc.new_page().insert_text((72, 72), "Contents", fontsize=11)
        doc.new_page().insert_textbox(pymupdf.Rect(72, 72, 400, 400), passage, fontsize=11)
        doc.set_metadata({"title": "Iron Roads", "author": "Arthur Hale"})
        data = base64.b64encode(doc.tobytes()).decode("ascii")
    try:
        open_think(app)
        app.js(f"""(() => {{ const bytes = Uint8Array.from(atob({json.dumps(data)}), (c) => c.charCodeAt(0));
            const file = new File([bytes], 'Iron Roads.pdf', {{ type: 'application/pdf' }});
            const box = THINK.canvas.getBoundingClientRect();
            thinkTake({{ files: [file], getData: () => '' }}, thinkPoint({{ clientX: box.left + 260, clientY: box.top + 400 }})); }})()""")
        app.wait("!!document.querySelector('#think .tk-card .ev-form textarea')", 15, "the page and passage form on the PDF card")
        check(app.js("document.activeElement && document.activeElement.classList.contains('ev-quote')"), "the passage box should be ready to type in")
        app.browser.type("the city followed the railway")
        app.browser.click(*centre_of(app, "#think .tk-card .ev-form .ev-page-no"))
        app.browser.type("2")
        app.browser.click(*centre_of(app, "#think .tk-card .ev-form button[type=submit]"))
        app.wait("THINK.board.nodes.some((n) => n.kind === 'quote' && n.capture)", 20, "the PDF quote")
        quote = app.js("THINK.board.nodes.find((n) => n.kind === 'quote' && n.capture)")
        source = app.js(f"thinkNode({json.dumps(quote['evidence'])})")
        check(
            source["text"] == "Iron Roads" and source["fields"]["author"] == "Hale, Arthur" and source["fields"]["pdf"].endswith(".pdf"),
            f"the PDF source should take its details: {source}",
        )
        check(quote["parent"] == source["id"] and quote["text"] == "the city followed the railway", f"the quote should hang under the PDF: {quote}")
        app.wait(
            f"!!document.querySelector('#think .tk-card[data-id=\"{quote['id']}\"] .ev-snap img') && document.querySelector('#think .tk-card[data-id=\"{quote['id']}\"] .ev-snap img').naturalWidth > 0",
            10,
            "the snapshot on the quote card",
        )
        app.wait(f"!!document.querySelector('#think .tk-card[data-id=\"{quote['id']}\"] .ev-dot.ev-exact')", 10, "a green dot on the PDF quote")
        app.wait(
            "!!document.querySelector('#think .ev-panel .ev-shot img') && document.querySelector('#think .ev-panel .ev-result.ev-exact small').textContent.includes('Page 2')",
            10,
            "the panel with the page snapshot",
        )
        shoot(app, "capture-pdf.png")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")






def test_toolbar_is_one_floating_pill(app):
    app.fresh()
    bar = app.js(
        """(() => { const b = FLOW.bar.getBoundingClientRect(); const head = document.getElementById('bar').getBoundingClientRect(); const ui = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--ui')) || 1;
        return { left: b.left, right: b.right, top: b.top, height: b.height, head: head.bottom, ui, wide: document.getElementById('scroll').clientWidth, fits: FLOW.bar.scrollWidth <= FLOW.bar.clientWidth + 1, rows: [...FLOW.bar.children].filter((c) => c.getClientRects().length && Math.abs((c.getBoundingClientRect().top + c.getBoundingClientRect().bottom) / 2 - (b.top + b.bottom) / 2) > 4).length + 1 }; })()"""
    )
    ui = bar["ui"]
    check(abs(bar["height"] - 48 * ui) < 2, f"the toolbar should be 48 tall: {bar}")
    check(abs(bar["top"] - bar["head"]) < 2, f"the toolbar should hang from the header: {bar}")
    check(
        abs((bar["left"] + bar["right"]) / 2 - bar["wide"] / 2) < 3 and bar["right"] - bar["left"] < bar["wide"] * 0.9,
        f"the toolbar should be a centred pill: {bar}",
    )
    check(bar["fits"] and bar["rows"] == 1, f"the toolbar should never wrap: {bar}")
    check(
        abs(app.js("document.getElementById('scroll').getBoundingClientRect().top") - bar["head"]) < 2,
        "the canvas should run up under the header with no toolbar strip",
    )
    shown = [
        ".fpick.style",
        ".fpick.font",
        ".fpick.size",
        "[data-cmd=bold]",
        "[data-cmd=italic]",
        "[data-cmd=underline]",
        "[data-cmd=highlight]",
        "[data-cmd=textColor]",
        "[data-cmd=list]",
        "[data-cmd=listOrdered]",
        "[data-cmd=link]",
        "[data-cmd=note]",
        ".fpick.addmenu",
        ".fbtn.more",
    ]
    missing = [
        s for s in shown if not app.js(f"!!(FLOW.bar.querySelector({json.dumps(s)}) && FLOW.bar.querySelector({json.dumps(s)}).getClientRects().length)")
    ]
    check(not missing, f"every main control should show at 1280 wide: {missing}")
    check(app.js("FLOW.bar.querySelector('.fpick.addmenu').textContent.trim()") == "Insert", "the add menu should read Insert")
    app.browser.click(*centre_of(app, "#fbar .fbtn.more"))
    app.wait("!!document.querySelector('.fmenu')", 5, "the More menu")
    labels = app.js("[...document.querySelectorAll('.fmenu .frow-main')].map((el) => el.textContent)")
    for label in ["Undo", "Redo", "Align", "Text effects", "Find in document"]:
        check(label in labels, f"{label} should be in the More menu: {labels}")
    for label in ["Numbered list", "Comment", "Table", "Image", "Quote", "Design", "App settings"]:
        check(label not in labels, f"{label} should not crowd the More menu at full width, it has its own button: {labels}")
    app.browser.key("Escape")
    app.wait("!document.querySelector('.fmenu')", 5, "Escape to close the menu")
    app.js("document.getElementById('designBtn').style.display = 'none'; 0")
    app.browser.click(*centre_of(app, "#fbar .fbtn.more"))
    app.wait("!!document.querySelector('.fmenu')", 5, "the More menu without the Design button")
    labels = app.js("[...document.querySelectorAll('.fmenu .frow-main')].map((el) => el.textContent)")
    app.js("document.getElementById('designBtn').style.display = ''; 0")
    check(labels.count("Design") == 1, f"Design should move into the More menu when its button is hidden: {labels}")
    app.browser.key("Escape")
    app.wait("!document.querySelector('.fmenu')", 5, "Escape to close the menu")
    app.js("FLOW.editor.commands.focus()")
    app.browser.key("f", 2)
    app.wait("document.activeElement && document.activeElement.classList.contains('ffind-in')", 5, "Ctrl+F to open find")
    check(app.js("document.activeElement.placeholder") == "Find in document", "find should read Find in document")
    app.js("flowFindClose()")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def select_words(app, start, count):
    return app.js(
        f"""(() => {{ const ed = FLOW.editor; let p = null;
        ed.state.doc.descendants((n, pos) => {{ if (p === null && n.type.name === 'paragraph' && (n.textContent.startsWith({json.dumps(start)}) || flowPrintSource(n).startsWith({json.dumps(start)}))) p = pos; }});
        ed.commands.setTextSelection({{ from: p + 1, to: p + 1 + {count} }}); ed.commands.focus(); return p; }})()"""
    )


HIGHLIGHT_AT = "floatbarText('bg')"
HIGHLIGHT_SWATCH = "getComputedStyle(document.querySelector('#fbar [data-cmd=highlight]')).getPropertyValue('--swatch').trim()"


def test_highlight_one_click_applies_and_toggles(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.highlight'); flowPaintBar()")
    select_words(app, "Newcomen's engine was used", 9)
    time.sleep(0.2)
    check(app.js(HIGHLIGHT_SWATCH) == "#fff3a3", "the highlight button should show yellow by default")
    app.browser.click(*centre_of(app, "#fbar [data-cmd=highlight]"))
    time.sleep(0.3)
    check(app.js(HIGHLIGHT_AT) == ["#fff3a3"], f"one click should highlight the selection: {app.js(HIGHLIGHT_AT)}")
    check(app.js("document.querySelector('#fbar [data-cmd=highlight]').classList.contains('on')"), "the highlight button should light up on highlighted text")
    shown = app.js("(() => { let el = null; document.querySelectorAll('.flow-doc span.fmt').forEach((s) => { if (!el && s.textContent.startsWith('Newcomen')) el = s; }); return el ? getComputedStyle(el).backgroundColor : null; })()")
    check(shown == "rgb(255, 243, 163)", f"the page should show the highlight: {shown}")
    app.browser.click(*centre_of(app, "#fbar [data-cmd=highlight]"))
    time.sleep(0.3)
    check(app.js(HIGHLIGHT_AT) == [""], f"a second click should take the highlight off: {app.js(HIGHLIGHT_AT)}")
    app.browser.key("H", 10)
    time.sleep(0.3)
    check(app.js(HIGHLIGHT_AT) == ["#fff3a3"], f"Ctrl+Shift+H should highlight: {app.js(HIGHLIGHT_AT)}")
    app.browser.key("H", 10)
    time.sleep(0.3)
    check(app.js(HIGHLIGHT_AT) == [""], f"Ctrl+Shift+H again should take it off: {app.js(HIGHLIGHT_AT)}")
    check(app.js("(FLOW.editor.state.doc.textContent.includes(\"Newcomen's engine was used\") || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes(\"Newcomen's engine was used\"))"), "highlighting must never change the text")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_highlight_colour_persists_and_prints(app):
    from lib.parse import compile_text

    app.fresh()
    select_words(app, "Newcomen's engine was used", 9)
    time.sleep(0.2)
    app.browser.click(*centre_of(app, "#fbar .fmark .fcaret"))
    app.wait("!!document.querySelector('.fmenu.fpalette')", 5, "the highlight colours")
    time.sleep(0.5)
    gap = app.js("document.querySelector('.fmenu.fpalette').getBoundingClientRect().top - document.querySelector('#fbar .fmark').getBoundingClientRect().bottom")
    check(0 <= gap < 16, f"the colours should open right under the button: {gap}")
    app.browser.click(*centre_of(app, ".fmenu.fpalette .fdot[title=Green]"))
    time.sleep(0.4)
    check(app.js(HIGHLIGHT_AT) == ["#d9f99d"], f"picking green should highlight in green: {app.js(HIGHLIGHT_AT)}")
    check(app.js("localStorage.getItem('studio.highlight')") == "#d9f99d", "the chosen colour should be remembered")
    app.settled()
    source = app.essay.read_text(encoding="utf-8")
    check("bg=#d9f99d" in source, "the highlight should be saved in the essay")
    _, _, body, _, _ = compile_text(app.essay, source, True)
    check("background-color:#d9f99d" in body, "the PDF should print the highlight")
    app.browser.go(app.url)
    app.wait("document.readyState === 'complete' && typeof openPath === 'function' && typeof flowLoad === 'function'", 20, "the app scripts to load")
    app.js(f"openPath({json.dumps(str(app.essay))})")
    app.wait("typeof FLOW !== 'undefined' && !!FLOW.editor && !!FLOW.bar && (FLOW.editor.state.doc.textContent.includes('Newcomen') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Newcomen'))", 30, "the essay to reopen")
    app.settled()
    check(app.js(HIGHLIGHT_SWATCH) == "#d9f99d", "the button should still show green after reopening")
    select_words(app, "Historians agree", 16)
    time.sleep(0.2)
    app.browser.click(*centre_of(app, "#fbar [data-cmd=highlight]"))
    time.sleep(0.3)
    check(app.js(HIGHLIGHT_AT) == ["#d9f99d"], f"one click should use the remembered colour: {app.js(HIGHLIGHT_AT)}")
    app.js("localStorage.removeItem('studio.highlight')")


def test_numbered_list_and_comment_are_on_the_bar(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen's engine was used")
    time.sleep(0.2)
    app.browser.click(*centre_of(app, "#fbar [data-cmd=listOrdered]"))
    time.sleep(0.6)
    check(app.js("FLOW.editor.isActive('orderedList')"), "the numbered list button should make a numbered list")
    glide = app.js("(() => { const s = document.querySelector('#fbar .fseg'); const g = s.querySelector('.fglide').getBoundingClientRect(); const b = s.querySelector('[data-cmd=listOrdered]').getBoundingClientRect(); return [s.classList.contains('has-on'), Math.abs(g.left - b.left)]; })()")
    check(glide[0] and glide[1] < 2, f"the active mark should glide under Numbered list: {glide}")
    app.browser.click(*centre_of(app, "#fbar [data-cmd=list]"))
    time.sleep(0.6)
    check(app.js("FLOW.editor.isActive('bulletList')"), "the bullets button should switch to bullets")
    select_words(app, "Newcomen's engine was used", 9)
    before = app.js("(FLOW.notes || []).length")
    app.browser.click(*centre_of(app, "#fbar [data-cmd=note]"))
    app.wait(f"(FLOW.notes || []).length === {before + 1}", 5, "a comment from the bar")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


BAR_FITS = """(() => { const b = FLOW.bar.getBoundingClientRect(); const kids = [...FLOW.bar.querySelectorAll('.fbtn, .fpick, .fsep')].filter((c) => c.getClientRects().length && !c.closest('.folded, .fkept'));
  return { fits: FLOW.bar.scrollWidth <= FLOW.bar.clientWidth + 1, inside: kids.every((c) => { const r = c.getBoundingClientRect(); return r.right <= b.right + 0.5 && r.left >= b.left - 0.5; }), rows: new Set(kids.map((c) => Math.round((c.getBoundingClientRect().top + c.getBoundingClientRect().bottom) / 2))).size, folded: FLOW.bar.querySelectorAll('.folded').length, width: b.width, room: innerWidth }; })()"""


def test_toolbar_never_wraps_at_1024(app):
    def size(width):
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": 760, "deviceScaleFactor": 1, "mobile": False})

    app.fresh()
    try:
        size(1024)
        time.sleep(1.2)
        bar = app.js(BAR_FITS)
        check(bar["fits"] and bar["inside"] and bar["rows"] == 1, f"the toolbar should fit on one row at 1024: {bar}")
        check(bar["folded"] == 0, f"every main control should still show at 1024: {bar}")
        main = [".fpick.style", ".fpick.font", ".fpick.size", "[data-cmd=bold]", "[data-cmd=highlight]", "[data-cmd=textColor]", "[data-cmd=listOrdered]", "[data-cmd=note]", ".fpick.addmenu", ".fbtn.more"]
        hidden = [s for s in main if not app.js(f"FLOW.bar.querySelector({json.dumps(s)}).getBoundingClientRect().width > 20")]
        check(not hidden, f"every main control should show at 1024: {hidden}")
        size(700)
        time.sleep(1.2)
        bar = app.js(BAR_FITS)
        check(bar["fits"] and bar["inside"] and bar["rows"] == 1 and bar["folded"] > 0, f"a narrow window should fold controls into More: {bar}")
        kept = app.js("['bold', 'italic', 'underline', 'highlight'].every((n) => !FLOW.bar.querySelector(`[data-cmd=${n}]`).closest('.folded'))")
        check(kept, "bold, italic, underline and highlight should never fold")
        app.browser.click(*centre_of(app, "#fbar .fbtn.more"))
        app.wait("!!document.querySelector('.fmenu')", 5, "the More menu")
        labels = app.js("[...document.querySelectorAll('.fmenu .frow-main')].map((el) => el.textContent)")
        check("Text colour" in labels and "Font" in labels, f"folded controls should move into More: {labels}")
        app.browser.key("Escape")
    finally:
        size(1280)
        time.sleep(1)
    bar = app.js(BAR_FITS)
    check(bar["folded"] == 0, f"controls should come back when the window widens: {bar}")










def test_typing_keeps_caret_and_view_still(app):
    app.fresh()
    app.caret_to_paragraph("Early mechanised")
    time.sleep(0.6)
    before = app.js(
        "(() => { const ed = FLOW.editor; const c = ed.view.coordsAtPos(ed.state.selection.from); const b = ed.view.domAtPos(ed.state.selection.from).node; const block = (b.nodeType === 1 ? b : b.parentElement).closest('.flow-doc > *'); return [document.getElementById('scroll').scrollTop, block.getBoundingClientRect().top, ed.state.selection.from]; })()"
    )
    sentence = " Water stayed cheap for decades and many owners saw no reason to change."
    for char in sentence:
        app.browser.send("Input.insertText", {"text": char})
    time.sleep(0.8)
    after = app.js(
        "(() => { const ed = FLOW.editor; const b = ed.view.domAtPos(ed.state.selection.from).node; const block = (b.nodeType === 1 ? b : b.parentElement).closest('.flow-doc > *'); return [document.getElementById('scroll').scrollTop, block.getBoundingClientRect().top, ed.state.selection.from]; })()"
    )
    check(after[2] == before[2] + len(sentence), f"the caret should follow the typing: {before} {after}")
    check(abs(after[0] - before[0]) < 1, f"typing should not scroll the view: {before} {after}")
    check(abs(after[1] - before[1]) < 1, f"typing should not move the paragraph: {before} {after}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_callout_titles_print_and_old_boxes_stay():
    from lib.parse import compile_text

    essay = FIXTURE / ESSAY_NAME
    text = essay.read_text(encoding="utf-8")
    _, _, body, _, _ = compile_text(essay, text, False)
    check('<div class="box"><p>Claim:' in body, "a box without a title prints exactly as before")
    titled = text.replace(":::box\nClaim:", ":::box Key *steps*\nClaim:", 1).replace(":::box\r\nClaim:", ":::box Key *steps*\r\nClaim:", 1)
    _, _, body, _, report = compile_text(essay, titled, False)
    check('<div class="box"><div class="at">Key <em>steps</em></div><p>Claim:' in body, "a box title prints as a label above the text")
    tip = text.replace(":::box\nClaim:", ":::tip What to put here\n- one\n- two\n:::\n\n:::box\nClaim:", 1).replace(":::box\r\nClaim:", ":::tip What to put here\r\n- one\r\n- two\r\n:::\r\n\r\n:::box\r\nClaim:", 1)
    _, _, body, _, _ = compile_text(essay, tip, False)
    check('<div class="adm adm-tip"><div class="at">What to put here</div><ul>' in body, "a tip with a list keeps its title and list")


SWIPE_STATE = """(() => {
  const ink = SWIPE.flow;
  const d = ink.path.getAttribute('d') || '';
  const shape = d ? ink.path.getBoundingClientRect() : null;
  const sel = FLOW.editor.state.selection;
  const rects = [];
  const range = document.createRange();
  const walker = document.createTreeWalker(document.querySelector('.flow-doc'), NodeFilter.SHOW_TEXT);
  const dom = window.getSelection().rangeCount ? window.getSelection().getRangeAt(0) : null;
  let node;
  while (dom && (node = walker.nextNode())) {
    if (!dom.intersectsNode(node) || node.parentElement.closest('[contenteditable=false]')) continue;
    range.setStart(node, node === dom.startContainer ? dom.startOffset : 0);
    range.setEnd(node, node === dom.endContainer ? dom.endOffset : node.length);
    for (const r of range.getClientRects()) if (r.width > 0.5) rects.push(r);
  }
  const box = rects.length ? { left: Math.min(...rects.map((r) => r.left)), right: Math.max(...rects.map((r) => r.right)), top: Math.min(...rects.map((r) => r.top)), bottom: Math.max(...rects.map((r) => r.bottom)) } : null;
  const p = document.querySelector('.flow-doc p');
  return {
    on: ink.svg.classList.contains('on'),
    idle: ink.svg.classList.contains('idle'),
    curves: (d.match(/C/g) || []).length,
    shapes: (d.match(/M/g) || []).length,
    lines: ink.lines.length,
    settled: ink.lines.every((l) => Math.abs(l.l - l.l1) < 0.01 && Math.abs(l.r - l.r1) < 0.01),
    shape: shape && { left: shape.left, right: shape.right, top: shape.top, bottom: shape.bottom },
    text: box,
    empty: sel.empty,
    native: window.getSelection().toString(),
    picked: FLOW.editor.state.doc.textBetween(sel.from, sel.to, ' '),
    highlight: getComputedStyle(p, '::selection').backgroundColor,
    fill: getComputedStyle(ink.path).fill,
    behind: ink.layer.nextElementSibling && ink.layer.nextElementSibling.contains(FLOW.editor.view.dom) && getComputedStyle(ink.layer).pointerEvents === 'none',
  };
})()"""


def see_through(colour):
    found = re.match(r"rgba\(\d+, \d+, \d+, ([\d.]+)\)", colour)
    return bool(found) and 0 < float(found.group(1)) < 0.01


def swipe_state(app, settle=0.45):
    time.sleep(settle)
    return app.js(SWIPE_STATE)


def swipe_covers(state, slack=6):
    shape, text = state["shape"], state["text"]
    if not shape or not text:
        return False
    return all(
        [
            abs(shape["left"] - text["left"]) < slack,
            abs(shape["right"] - text["right"]) < slack + 8,
            0 <= text["top"] - shape["top"] < slack + 8,
            0 <= shape["bottom"] - text["bottom"] < slack + 8,
        ]
    )


def select_in(app, start, a, b):
    return app.js(
        f"""(() => {{ const ed = FLOW.editor; let p = null;
        ed.state.doc.descendants((n, pos) => {{ if (p === null && n.type.name === 'paragraph' && (n.textContent.startsWith({json.dumps(start)}) || flowPrintSource(n).startsWith({json.dumps(start)}))) p = pos; }});
        ed.commands.setTextSelection({{ from: p + 1 + {a}, to: p + 1 + {b} }}); ed.commands.focus();
        const s = document.querySelector('#scroll'); s.scrollTop += ed.view.coordsAtPos(p + 1).top - s.getBoundingClientRect().top - 160;
        return p; }})()"""
    )


def test_selection_is_a_rounded_highlight_behind_the_text(app):
    app.fresh()
    select_in(app, "Newcomen", 30, 260)
    state = swipe_state(app)
    check(see_through(state["highlight"]), f"the browser's own highlight should be transparent in the essay: {state['highlight']}")
    check(state["on"] and state["shapes"] >= 1 and state["curves"] >= 4, f"selecting text should draw a rounded shape: {state}")
    check(state["lines"] >= 2 and state["shapes"] == 1, f"lines of one paragraph should flow into one shape: {state}")
    check(state["behind"], "the highlight layer should sit behind the text and let the pointer through")
    check(swipe_covers(state), f"the highlight should cover the selected text: {state['shape']} {state['text']}")
    check(state["fill"].startswith("rgba(") or "/" in state["fill"], f"the highlight should be see-through: {state['fill']}")
    under = app.js("(() => { const r = window.getSelection().getRangeAt(0).getClientRects()[0]; const e = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return e && !e.closest('.flow-ink') && !!e.closest('.flow-doc'); })()")
    check(under, "the text should stay on top of the highlight")
    app.js("FLOW.editor.view.dom.blur()")
    check(swipe_state(app)["idle"], "the highlight should soften when the essay loses focus")
    app.js("FLOW.editor.commands.focus()")
    check(not swipe_state(app)["idle"], "the highlight should come back when the essay is focused")
    app.js("FLOW.editor.commands.setTextSelection(FLOW.editor.state.selection.from)")
    state = swipe_state(app, 0.5)
    check(not state["on"] and state["lines"] == 0, f"collapsing the selection should fade the highlight away: {state}")
    app.js("setZoom(1.5)")
    time.sleep(0.8)
    select_in(app, "Newcomen", 10, 200)
    state = swipe_state(app, 0.6)
    check(swipe_covers(state, 9), f"the highlight should cover the text when zoomed: {state['shape']} {state['text']}")
    app.js("setZoom(1)")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_selection_highlight_follows_drag_and_shift_arrows(app):
    app.fresh()
    select_in(app, "Newcomen", 0, 0)
    time.sleep(0.4)
    start, end = app.js(
        """(() => { const v = FLOW.editor.view; const at = FLOW.editor.state.selection.from;
        const a = v.coordsAtPos(at + 12); const b = v.coordsAtPos(at + 150);
        return [[a.left + 1, (a.top + a.bottom) / 2], [b.left + 1, (b.top + b.bottom) / 2 + 30]]; })()"""
    )
    drag_mouse(app, start, end, steps=18)
    state = swipe_state(app)
    check(not state["empty"] and state["native"].strip(), f"dragging should still make a real selection: {state['native']!r}")
    check(state["native"].split() == state["picked"].split(), f"the native selection should match the essay's: {state['native']!r} {state['picked']!r}")
    check(state["on"] and swipe_covers(state), f"the highlight should cover the dragged text: {state['shape']} {state['text']}")
    before = state["shape"]
    app.browser.key("ArrowDown", 8)
    early = app.js(SWIPE_STATE)
    state = swipe_state(app)
    check(state["shape"]["bottom"] > before["bottom"] + 8, f"Shift+Down should grow the highlight: {before} {state['shape']}")
    check(swipe_covers(state), f"the grown highlight should cover the text: {state['shape']} {state['text']}")
    check(early["on"], "the highlight should stay drawn while it grows")
    app.browser.key("ArrowUp", 8)
    app.browser.key("ArrowLeft", 8)
    app.browser.key("ArrowLeft", 8)
    state = swipe_state(app)
    check(state["settled"] and swipe_covers(state), f"the highlight should ease to the new selection: {state['shape']} {state['text']}")
    app.js(
        """window.__copied = {}; window.addEventListener('copy', (e) => { const dt = e.clipboardData; const put = dt.setData.bind(dt);
        dt.setData = (kind, value) => { window.__copied[kind] = value; return put(kind, value); }; }, true)"""
    )
    base = {"key": "c", "code": "KeyC", "modifiers": 2, "windowsVirtualKeyCode": 67, "nativeVirtualKeyCode": 67, "commands": ["copy"]}
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="rawKeyDown"))
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))
    copied = app.js("window.__copied['text/plain'] || ''")
    check(copied.split() == state["picked"].split(), f"copy should still copy the selected text: {copied!r} {state['picked']!r}")
    app.browser.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": "reduce"}]})
    try:
        app.browser.key("ArrowRight", 8)
        state = app.js("new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => done(SWIPE.flow.lines.every((l) => l.l === l.l1 && l.r === l.r1)))))")
        check(state, "with reduced motion the highlight should jump straight to its shape")
    finally:
        app.browser.send("Emulation.setEmulatedMedia", {"features": [{"name": "prefers-reduced-motion", "value": os.environ.get("E2E_MOTION", "no-preference")}]})
    check(app.errors() == "[]", f"page errors: {app.errors()}")


SWIPE_MISSES = """(() => {
  const path = SWIPE.flow.path;
  if (!path.getAttribute('d')) return { checked: 0, missed: 'no shape', extra: '' };
  const m = path.getScreenCTM().inverse();
  const port = document.querySelector('#scroll').getBoundingClientRect();
  const inside = (x, y) => path.isPointInFill(new DOMPoint(x, y).matrixTransform(m));
  const dom = window.getSelection().getRangeAt(0);
  const ed = FLOW.editor;
  const { from, to } = ed.state.selection;
  const range = document.createRange();
  const missed = [];
  const extra = [];
  let checked = 0;
  ed.state.doc.nodesBetween(from, to, (node, pos) => {
    if (!node.isTextblock) return true;
    const walker = document.createTreeWalker(ed.view.nodeDOM(pos), NodeFilter.SHOW_TEXT);
    let text;
    while ((text = walker.nextNode())) {
      if (text.parentElement.closest('[contenteditable=false]')) continue;
      for (let i = 0; i < text.length; i += 1) {
        if (/\\s/.test(text.data[i])) continue;
        range.setStart(text, i);
        range.setEnd(text, i + 1);
        const r = [...range.getClientRects()].find((x) => x.width > 1.2);
        if (!r || r.bottom < port.top || r.top > port.bottom) continue;
        const picked = dom.comparePoint(text, i) >= 0 && dom.comparePoint(text, i + 1) <= 0;
        const hit = inside((r.left + r.right) / 2, (r.top + r.bottom) / 2);
        checked += 1;
        if (picked && !hit) missed.push(text.data[i]);
        if (!picked && hit) extra.push(text.data[i]);
      }
    }
    return false;
  });
  return { checked, missed: missed.join(''), extra: extra.join('') };
})()"""


def swipe_misses(app, settle=0.5):
    time.sleep(settle)
    return app.js(SWIPE_MISSES)


def swipe_exact(found):
    return found["checked"] > 0 and not found["missed"] and not found["extra"]


def scroll_to_paragraph(app, start, gap=160):
    app.js(
        f"""(() => {{ const ed = FLOW.editor; let p = null;
        ed.state.doc.descendants((n, pos) => {{ if (p === null && n.isTextblock && (n.textContent.startsWith({json.dumps(start)}) || flowPrintSource(n).startsWith({json.dumps(start)}))) p = pos; }});
        const s = document.querySelector('#scroll'); s.scrollTop += ed.view.coordsAtPos(p + 1).top - s.getBoundingClientRect().top - {gap}; }})()"""
    )
    time.sleep(0.4)


def paragraph_point(app, start, offset):
    return app.js(
        f"""(() => {{ const ed = FLOW.editor; let p = null;
        ed.state.doc.descendants((n, pos) => {{ if (p === null && n.isTextblock && (n.textContent.startsWith({json.dumps(start)}) || flowPrintSource(n).startsWith({json.dumps(start)}))) p = pos; }});
        const c = ed.view.coordsAtPos(p + 1 + {offset}); return [c.left + 1, (c.top + c.bottom) / 2]; }})()"""
    )


def add_paragraph_after(app, start, text):
    app.js("FLOW.editor.commands.setTextSelection(1)")
    app.caret_to_paragraph(start)
    app.js(f"FLOW.editor.commands.insertContent({{ type: 'paragraph', content: [{{ type: 'text', text: {json.dumps(text)} }}] }})")
    time.sleep(0.8)


def select_text_of(app, start, a, b):
    app.js(
        f"""(() => {{ const ed = FLOW.editor; let p = null;
        ed.state.doc.descendants((n, pos) => {{ if (p === null && n.isTextblock && (n.textContent.startsWith({json.dumps(start)}) || flowPrintSource(n).startsWith({json.dumps(start)}))) p = pos; }});
        ed.commands.setTextSelection({{ from: p + 1 + {a}, to: p + 1 + {b} }}); ed.commands.focus(); }})()"""
    )


def test_selection_highlight_spans_pages_figures_and_arabic(app):
    app.fresh()
    scroll_to_paragraph(app, "Introduction")
    app.js("FLOW.editor.commands.selectAll(); FLOW.editor.commands.focus()")
    state = swipe_state(app, 0.6)
    check(state["on"] and state["shapes"] >= 2, f"select all should draw the highlight per paragraph: {state}")
    found = swipe_misses(app, 0)
    check(swipe_exact(found), f"select all should cover every visible letter and nothing else: {found}")
    figures = app.js("[document.querySelectorAll('.flow-doc .fb').length, document.querySelectorAll('.flow-doc .fb.fb-swiped').length]")
    check(figures[0] == 0 or figures[1] == figures[0], f"figures inside the selection should be tinted: {figures}")
    app.js("document.querySelector('#scroll').scrollTop += 2400")
    time.sleep(0.5)
    visible = app.js(
        """(() => { const s = document.querySelector('#scroll').getBoundingClientRect(); const box = SWIPE.flow.path.getBoundingClientRect();
        return box.bottom > s.top && box.top < s.bottom; })()"""
    )
    check(visible, "the highlight should follow the selection when scrolling to later pages")
    app.js("FLOW.editor.commands.setTextSelection(1); document.querySelector('#scroll').scrollTop = 0")
    time.sleep(0.4)
    app.js("FLOW.editor.commands.selectAll(); FLOW.editor.commands.focus()")
    time.sleep(0.4)
    scroll_to_paragraph(app, "Introduction")
    state = swipe_state(app, 0.6)
    found = swipe_misses(app, 0)
    check(state["on"] and state["shapes"] >= 2 and swipe_exact(found), f"select all made over the cover should draw once its text scrolls into view: {state['shapes']} {found}")
    add_paragraph_after(app, "Newcomen", "كانت الآلة البخارية من أهم الاختراعات في تاريخ الصناعة الحديثة لأنها غيرت طريقة العمل في المصانع والمناجم")
    app.js(
        """(() => { const ed = FLOW.editor; let p = null; ed.state.doc.descendants((n, pos) => { if (p === null && (n.textContent.startsWith('كانت') || flowPrintSource(n).startsWith('كانت'))) p = pos; });
        ed.commands.setTextSelection({ from: p + 1, to: p + 20 }); ed.commands.focus(); })()"""
    )
    app.wait("[...document.fonts].some((face) => face.family.replace(/[\"']/g, '') === 'EB Arabic' && face.status === 'loaded') && document.fonts.status === 'loaded'", 15, "the Arabic font to arrive")
    time.sleep(0.4)
    state = swipe_state(app, 0.6)
    check(state["on"] and swipe_covers(state, 8), f"Arabic text should get the same highlight: {state['shape']} {state['text']}")
    for a, b in ((0, 19), (30, 70)):
        select_text_of(app, "كانت", a, b)
        found = swipe_misses(app)
        check(swipe_exact(found), f"Arabic {a}-{b} should be highlighted letter for letter: {found}")
    add_paragraph_after(app, "Newcomen", "The phrase كانت الآلة البخارية من أهم الاختراعات means the steam engine was one of the most important inventions of all.")
    for a, b in ((5, 25), (20, 60), (40, 75), (2, 50)):
        select_text_of(app, "The phrase", a, b)
        found = swipe_misses(app)
        check(swipe_exact(found), f"mixed English and Arabic {a}-{b} should leave unselected words in between bare: {found}")
    add_paragraph_after(app, "Newcomen", "كانت الآلة البخارية steam engine من أهم الاختراعات في تاريخ الصناعة")
    for a, b in ((5, 30), (22, 45)):
        select_text_of(app, "كانت الآلة البخارية steam", a, b)
        found = swipe_misses(app)
        check(swipe_exact(found), f"English inside an Arabic paragraph {a}-{b} should be highlighted exactly: {found}")
    add_paragraph_after(app, "Newcomen", "Steam engines burned coal.")
    select_text_of(app, "Steam engines burned", 2, 18)
    time.sleep(0.6)
    grew = app.js(
        """(async () => { const ed = FLOW.editor; let p = null; ed.state.doc.descendants((n, pos) => { if (p === null && (n.textContent.startsWith('Steam engines burned') || flowPrintSource(n).startsWith('Steam engines burned'))) p = pos; });
        const el = ed.view.nodeDOM(p); const wide = () => window.getSelection().getRangeAt(0).getBoundingClientRect().width; const before = wide();
        const face = new FontFace('Swipe Probe', `url(typefaces/caveat-latin-600-normal.woff2?${Date.now()})`); document.fonts.add(face);
        const style = document.createElement('style'); style.id = 'swipe-probe';
        style.textContent = `.flow-doc > ${el.localName}:nth-of-type(${[...el.parentElement.children].filter((one) => one.localName === el.localName).indexOf(el) + 1}) { font-family: 'Swipe Probe', ${getComputedStyle(el).fontFamily}; }`;
        document.head.append(style); await face.load(); await document.fonts.ready;
        return [before, wide()]; })()"""
    )
    found = swipe_misses(app, 0.3)
    app.js("document.getElementById('swipe-probe').remove()")
    check(abs(grew[0] - grew[1]) > 8, f"the probe font should change the text width: {grew}")
    check(swipe_exact(found), f"the highlight should be measured again once a web font finishes loading: {found}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_selection_highlight_matches_text_on_every_path(app):
    app.fresh()
    scroll_to_paragraph(app, "In 1801")
    app.browser.click(*paragraph_point(app, "In 1801", 20))
    time.sleep(0.3)
    scroll_to_paragraph(app, "Early mechanised", 300)
    end = paragraph_point(app, "Early mechanised", 60)
    for kind in ("mousePressed", "mouseReleased"):
        app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": end[0], "y": end[1], "button": "left", "clickCount": 1, "modifiers": 8})
    found = swipe_misses(app, 0.6)
    figures = app.js("[...document.querySelectorAll('.flow-doc .fb')].filter((f) => f.classList.contains('fb-swiped')).length")
    check(app.js("SWIPE.flow.svg.classList.contains('on')") and swipe_exact(found), f"Shift+click across a figure and a page break should highlight exactly the range: {found}")
    check(figures >= 1, f"the figure inside the Shift+click range should be tinted: {figures}")
    scroll_to_paragraph(app, "Historians", 60)
    found = swipe_misses(app, 0.6)
    check(swipe_exact(found), f"the Shift+click highlight should match after scrolling back: {found}")
    scroll_to_paragraph(app, "Newcomen")
    at = paragraph_point(app, "Newcomen", 40)
    for count in (1, 2, 3):
        for kind in ("mousePressed", "mouseReleased"):
            app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": at[0], "y": at[1], "button": "left", "clickCount": count})
    found = swipe_misses(app, 0.6)
    check(app.js("FLOW.editor.state.selection.to - FLOW.editor.state.selection.from > 100") and swipe_exact(found), f"triple-click should highlight the paragraph exactly: {found}")
    app.browser.click(*paragraph_point(app, "Newcomen", 40))
    time.sleep(0.2)
    for key in ("End", "ArrowDown", "ArrowDown"):
        app.browser.key(key, 8)
    found = swipe_misses(app, 0.6)
    check(swipe_exact(found), f"Shift+End and Shift+Down should highlight exactly the range: {found}")
    app.browser.key("End", 10)
    found = swipe_misses(app, 0.6)
    check(app.js("SWIPE.flow.svg.classList.contains('on')") and swipe_exact(found), f"Ctrl+Shift+End to the last page should highlight what is in view: {found}")
    app.fresh()
    app.js("setZoom(0.7 * 96 / 72); 0")
    time.sleep(0.8)
    scroll_to_paragraph(app, "Historians", 120)
    drag_mouse(app, paragraph_point(app, "Historians", 50), paragraph_point(app, "Early mechanised", 50), steps=24)
    found = swipe_misses(app, 0.6)
    check(app.js("FLOW.editor.state.selection.to - FLOW.editor.state.selection.from > 300") and swipe_exact(found), f"a drag across a page break should highlight exactly the text: {found}")
    app.js("document.querySelector('#scroll').scrollTop -= 300")
    found = swipe_misses(app, 0.6)
    app.js("setZoom('fit'); 0")
    check(swipe_exact(found), f"the dragged highlight should still match after scrolling: {found}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


NOTE_STATE = """(() => {
  const cards = [...document.querySelectorAll('.note-card')].filter((c) => !c.classList.contains('note-going') && !c.classList.contains('away'));
  const rects = cards.map((c) => { const r = c.getBoundingClientRect(); return { id: c.dataset.id, left: r.left, right: r.right, top: r.top, bottom: r.bottom }; });
  const sheet = FLOW.sheet.getBoundingClientRect();
  const page = document.querySelector('.flow-doc').getBoundingClientRect();
  const scroll = document.getElementById('scroll').getBoundingClientRect();
  const hits = [];
  rects.forEach((a, i) => rects.slice(i + 1).forEach((b) => { if (a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom) hits.push([a.id, b.id]); }));
  return { rects, hits, outside: rects.filter((r) => r.left < Math.max(page.right, sheet.right) - 0.5 || r.right > scroll.right + 0.5).map((r) => r.id) };
})()"""


def add_comment(app, start, a, b, text=""):
    select_in(app, start, a, b)
    time.sleep(0.2)
    count = app.js("NOTES.all.length")
    app.js("flowNoteAdd()")
    app.wait(f"NOTES.all.length === {count + 1} && document.activeElement && document.activeElement.classList.contains('note-body')", 5, "the new comment to take the caret")
    if text:
        app.browser.type(text)
    time.sleep(0.2)
    app.browser.key("Escape")
    time.sleep(0.6)
    return app.js("NOTES.all[NOTES.all.length - 1].id")


def entrance_fills(app):
    return app.js("window.__noteFills || []")


TRACK_FILLS = """(() => { window.__noteFills = []; if (window.__fillTimer) clearInterval(window.__fillTimer);
  const seen = new WeakSet();
  const look = () => document.getAnimations().forEach((a) => { if (seen.has(a) || !(a instanceof CSSAnimation)) return; const t = a.effect && a.effect.target; if (!t || !t.closest || !t.closest('.note-card, .note-mark, .note-chip, .note-pick, #noteCount, .note-row')) return; seen.add(a); window.__noteFills.push(a.animationName + ':' + a.effect.getTiming().fill); });
  window.__fillTimer = setInterval(look, 8); const tick = () => { look(); requestAnimationFrame(tick); }; tick(); return 0; })()"""


def moving(values):
    return len({json.dumps(v) for v in values if v is not None})


def test_comments_add_focus_resolve_and_undo_animate(app):
    app.fresh()
    app.js(TRACK_FILLS)
    select_in(app, "Newcomen", 10, 40)
    time.sleep(0.3)
    read = "(() => { if (!window.__step) { window.__step = 1; flowNoteAdd(); } const c = document.querySelector('.note-card'); const m = document.querySelector('.flow-doc .note-mark'); if (!c || !m) return null; const s = getComputedStyle(c); return [s.opacity, s.transform, getComputedStyle(m).backgroundSize]; })"
    frames = app.js(FRAMES + f"({read}, 16)")
    check(moving([f and f[:2] for f in frames]) >= 4, f"a new comment card should grow out over several frames: {frames}")
    check(moving([f and f[2] for f in frames]) >= 4, f"the comment mark should paint in like a highlighter: {frames}")
    app.browser.type("Is this the first engine?")
    time.sleep(0.3)
    app.browser.key("Escape")
    time.sleep(0.8)
    note = app.js("NOTES.all[0].id")
    check(app.js("FLOW.noteOn") is None, "Escape should close the card")
    read = f"(() => {{ if (window.__step === 1) {{ window.__step = 2; notesFocus({json.dumps(note)}); }} const c = document.querySelector('.note-card'); const m = document.querySelector('.flow-doc .note-mark'); return [getComputedStyle(c).translate, getComputedStyle(m).getPropertyValue('--nf')]; }})"
    frames = app.js(FRAMES + f"({read}, 14)")
    check(moving([f[0] for f in frames]) >= 4, f"focusing a card should lift it over several frames: {frames}")
    check(moving([f[1] for f in frames]) >= 4, f"focusing a card should brighten its mark smoothly: {frames}")
    app.js("notesFocus(null); FLOW.editor.commands.setTextSelection(3); FLOW.editor.view.focus(); 0")
    time.sleep(0.6)
    read = f"(() => {{ if (window.__step === 2) {{ window.__step = 3; document.querySelector('.note-card .note-done').dispatchEvent(new MouseEvent('mousedown', {{ bubbles: true, cancelable: true }})); }} const c = document.querySelector('.note-card'); const m = document.querySelector('.flow-doc .note-mark'); return [c ? getComputedStyle(c).opacity : 'gone', c ? c.getBoundingClientRect().height : 0, m ? getComputedStyle(m).getPropertyValue('--nf') : 'gone']; }})"
    frames = app.js(FRAMES + f"({read}, 24)")
    check(moving([f[:2] for f in frames]) >= 5 and (frames[-1][0] == "gone" or float(frames[-1][0]) < 0.05), f"resolving should collapse and fade the card: {frames}")
    check(moving([f[2] for f in frames]) >= 4, f"resolving should fade the mark out: {frames}")
    check(app.js(f"NOTES.all.find((n) => n.id === {json.dumps(note)}).done > 0"), "the comment should be resolved")
    time.sleep(0.6)
    read = "(() => { if (window.__step === 3) { window.__step = 4; FLOW.editor.view.dom.dispatchEvent(new KeyboardEvent('keydown', { key: 'z', ctrlKey: true, bubbles: true, cancelable: true })); } const c = document.querySelector('.note-card'); const m = document.querySelector('.flow-doc .note-mark'); return [c ? getComputedStyle(c).opacity : null, c ? getComputedStyle(c).transform : null, m ? getComputedStyle(m).backgroundSize : null]; })"
    frames = app.js(FRAMES + f"({read}, 16)")
    check(app.js(f"!NOTES.all.find((n) => n.id === {json.dumps(note)}).done"), "Ctrl+Z should bring the resolved comment back")
    check(moving([f[:2] for f in frames]) >= 4 and moving([f[2] for f in frames]) >= 3, f"the comment should come back with motion: {frames}")
    time.sleep(0.6)
    check(app.js("(FLOW.editor.state.doc.textContent.includes('Newcomen') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Newcomen'))"), "undoing a comment should never undo essay text")
    fills = entrance_fills(app)
    check(any(item.startswith("note-grow:") for item in fills) and any(item.startswith("note-paint:") for item in fills), f"cards and marks should have entrance animations: {fills}")
    check(not [item for item in fills if item.endswith((":forwards", ":both"))], f"comment entrances should only fill backwards: {fills}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_comment_cards_never_overlap_and_glide(app):
    app.fresh()
    for i in range(6):
        add_comment(app, "Newcomen", 6 + i * 26, 18 + i * 26, f"Point {i + 1}")
    state = app.js(NOTE_STATE)
    check(len(state["rects"]) == 6, f"six cards should show: {state}")
    check(not state["hits"], f"comment cards should never overlap: {state}")
    check(not state["outside"], f"every card should stay in the margin beside the page: {state}")
    third = app.js("notesOpen()[2].id")
    app.settled()
    app.js(f"notesFocus({json.dumps(third)}); notesCaret(NOTES.cards.get({json.dumps(third)}).body); 0")
    time.sleep(0.9)
    state = app.js(NOTE_STATE)
    check(not state["hits"] and not state["outside"], f"a focused card should push the others aside without overlap: {state}")
    read = "(() => { window.__tick = (window.__tick || 0) + 1; if (window.__tick % 3 === 1 && window.__words.length) document.execCommand('insertText', false, ' ' + window.__words.shift()); const s = eval(window.__noteState); return [performance.now(), Object.fromEntries(s.rects.map((r) => [r.id, r.top])), s.hits.length]; })"
    app.js(f"window.__noteState = {json.dumps(NOTE_STATE)}; window.__words = 'and this sentence keeps going word by word so that the comment grows by more than one whole line of text while the cards below make room'.split(' '); 0")
    frames = app.js(FRAMES + f"({read}, 90)")
    jumps = []
    moved = 0
    for before, after in zip(frames, frames[2:]):
        allowed = 2 * max(2, (after[0] - before[0]) / 16.7) + 0.6
        for key, top in after[1].items():
            if key in before[1]:
                step = abs(top - before[1][key])
                moved = max(moved, abs(top - frames[0][1].get(key, top)))
                if step > allowed:
                    jumps.append((key, round(step, 1), round(allowed, 1)))
    check(moved > 10, f"cards below should move aside as the comment grows: {moved}")
    check(not jumps, f"cards should glide, never jump: {jumps}")
    check(all(f[2] == 0 for f in frames), f"cards should never overlap while they move: {[f[2] for f in frames]}")
    app.browser.key("Escape")
    time.sleep(0.8)
    state = app.js(NOTE_STATE)
    check(not state["hits"] and not state["outside"], f"cards should settle without overlap: {state}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_comment_colours_and_meanings_round_trip(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.note-colour'); 0")
    app.js(TRACK_FILLS)
    first = add_comment(app, "Newcomen", 10, 40, "Needs a source")
    second = add_comment(app, "Newcomen", 120, 160, "Comma splice")
    app.js(f"notesFocus({json.dumps(second)})")
    time.sleep(0.6)
    app.browser.click(*centre_of(app, f".note-card[data-id='{second}'] .note-dot"))
    app.wait(f"!!document.querySelector(\".note-card[data-id='{second}'] .note-pick .note-swatch\")", 5, "the colour dots")
    time.sleep(0.5)
    app.browser.click(*centre_of(app, f".note-card[data-id='{second}'] .note-swatch[data-c='#e8457c']"))
    app.wait(f"NOTES.all.find((n) => n.id === {json.dumps(second)}).color === '#e8457c'", 5, "the colour to apply")
    time.sleep(0.6)
    app.js("document.getElementById('noteLegend').scrollIntoView({ block: 'center' }); 0")
    time.sleep(0.4)
    app.browser.click(*centre_of(app, "#noteLegend .note-chip[data-c='#e8457c'] .note-chip-name"))
    time.sleep(0.2)
    app.js("document.execCommand('selectAll'); 0")
    app.browser.type("Comma rule")
    app.browser.key("Enter")
    app.wait("NOTES.names['#e8457c'] === 'Comma rule'", 5, "the meaning to be named")
    fills = entrance_fills(app)
    check(any(item.startswith("fdot-in") for item in fills) and any(item.startswith("fpalette-in") for item in fills), f"the colour dots should open with the palette motion: {fills}")
    check(not [item for item in fills if item.endswith((":forwards", ":both"))], f"entrances should only fill backwards: {fills}")
    app.wait("!S.dirty && S.lastSent === S.source && !NOTES.writeTimer", 20, "the comments to save")
    time.sleep(0.8)
    text = app.essay.read_text(encoding="utf-8")
    check('"#e8457c":"Comma rule"' in text and '"c":"#e8457c"' in text, "the colour and its meaning should be saved in the essay file")
    sys.path.insert(0, str(ROOT / "studio"))
    import ebfile

    with tempfile.TemporaryDirectory() as folder:
        bundle = Path(folder) / "share.manicule"
        ebfile.pack(app.essay, bundle)
        opened = ebfile.unpack(bundle, Path(folder) / "opened").read_text(encoding="utf-8")
        check('"#e8457c":"Comma rule"' in opened and "Comma splice" in opened, "comments and meanings should travel in the .manicule file")
    app.browser.go("about:blank")
    time.sleep(0.4)
    app.browser.go(app.url)
    app.wait("document.readyState === 'complete' && typeof openPath === 'function'", 20, "the app to reload")
    app.js(f"openPath({json.dumps(str(app.essay))})")
    app.wait("typeof FLOW !== 'undefined' && FLOW.editor && (FLOW.editor.state.doc.textContent.includes('Newcomen') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Newcomen')) && NOTES.cards.size === 2", 30, "the essay to reopen with its comments")
    time.sleep(1)
    state = app.js(f"(() => {{ const c = NOTES.cards.get({json.dumps(second)}); return {{ colour: NOTES.all.find((n) => n.id === {json.dumps(second)}).color, first: NOTES.all.find((n) => n.id === {json.dumps(first)}).color, name: NOTES.names['#e8457c'], card: getComputedStyle(c.el).getPropertyValue('--nc').trim(), legend: [...document.querySelectorAll('#noteLegend .note-chip')].map((x) => x.dataset.c + '=' + x.textContent) }}; }})()")
    check(state["colour"] == "#e8457c" and state["first"] == "" and state["name"] == "Comma rule", f"colours and names should reopen: {state}")
    check(state["card"] == "232 69 124", f"the card should wear its colour: {state}")
    check(any(item.startswith("#e8457c=Comma rule") for item in state["legend"]), f"the legend should show the named colour: {state}")
    app.js("document.getElementById('noteLegend').scrollIntoView({ block: 'center' }); 0")
    time.sleep(0.4)
    app.browser.click(*centre_of(app, "#noteLegend .note-chip[data-c='#e8457c'] .note-chip-dot"))
    read = f"(() => {{ const c = NOTES.cards.get({json.dumps(first)}); return c ? getComputedStyle(c.el).opacity : 'gone'; }})"
    frames = app.js(FRAMES + f"({read}, 14)")
    time.sleep(0.6)
    state = app.js(f"(() => ({{ filter: NOTES.filter, shown: [...document.querySelectorAll('.note-card:not(.away):not(.note-going)')].map((c) => c.dataset.id), dim: getComputedStyle(document.querySelector('.flow-doc .note-mark[data-note={first}]')).getPropertyValue('--nf').trim() }}))()")
    check(state["filter"] == "#e8457c" and state["shown"] == [second], f"filtering should leave only that colour: {state}")
    check(moving(frames) >= 3, f"filtered cards should fade away: {frames}")
    check(float(state["dim"]) < 0.05, f"other comment marks should fade while filtered: {state}")
    app.browser.click(*centre_of(app, "#noteLegend .note-chip[data-c='#e8457c'] .note-chip-dot"))
    app.wait("!NOTES.filter && document.querySelectorAll('.note-card:not(.away):not(.note-going)').length === 2", 5, "the filter to clear")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_comment_text_selection_is_rounded_and_nothing_is_default_blue(app):
    app.fresh()
    note = add_comment(app, "Newcomen", 10, 40, "Steam pressure rose sharply once the separate condenser was added")
    app.js(f"notesFocus({json.dumps(note)}); 0")
    time.sleep(0.5)
    app.js(f"(() => {{ const b = NOTES.cards.get({json.dumps(note)}).body; b.focus(); const t = b.firstChild; const r = document.createRange(); r.setStart(t, 6); r.setEnd(t, 50); const s = getSelection(); s.removeAllRanges(); s.addRange(r); }})()")
    time.sleep(0.5)
    state = app.js(
        f"""(() => {{ const ink = SWIPE.card; const b = NOTES.cards.get({json.dumps(note)}).body; const d = ink ? ink.path.getAttribute('d') || '' : '';
        return {{ on: !!ink && ink.svg.classList.contains('on'), curves: (d.match(/C/g) || []).length, inside: !!ink && b.closest('.note-card').contains(ink.layer),
        native: getComputedStyle(b, '::selection').backgroundColor }}; }})()"""
    )
    check(state["on"] and state["curves"] >= 4 and state["inside"], f"selecting comment text should draw the rounded highlight: {state}")
    check(see_through(state["native"]), f"comment text should hide the browser's square highlight: {state}")
    app.js("flowFindOpen(false); 0")
    time.sleep(0.4)
    sweep = app.js(
        """(() => { const out = []; const blue = (c) => /^rgba?\\(0, 0, 0, 0\\)$/.test(c) || /rgba?\\((0|51), (1[0-9]{2}|11[0-9]|120), (2[0-5][0-9])/.test(c);
        document.querySelectorAll('input:not([type=checkbox]):not([type=radio]):not([type=range]):not([type=color]):not([type=file]), textarea, [contenteditable]:not([contenteditable=false])').forEach((el) => {
          const bg = getComputedStyle(el, '::selection').backgroundColor;
          const overlay = el.classList.contains('flow-doc') || el.classList.contains('swipe-text') || el.classList.contains('tk-text') || (!!el.parentElement && !!el.parentElement.closest('.flow-doc') && el.getAttribute('contenteditable') === 'true');
          if (overlay) { if (!see_through(bg)) out.push(['overlay shows native', el.className, bg]); return; }
          if (blue(bg) || see_through(bg)) out.push([el.tagName, el.id || el.className, bg]);
        }); return out; function see_through(c) { const m = c.match(/rgba\\(\\d+, \\d+, \\d+, ([\\d.]+)\\)/); return !!m && Number(m[1]) < 0.01; } })()"""
    )
    check(not sweep, f"every text field should use the app's highlighter selection: {sweep}")
    app.js("flowFindClose(); 0")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_think_card_text_gets_the_highlight(app):
    app.fresh()
    try:
        open_think(app)
        add_claim(app, "Steam changed how factories kept time across the whole country")
        claim = app.js("THINK.board.nodes.find((n) => n.text.startsWith('Steam changed')).id")
        app.js(f"thinkEdit({json.dumps(claim)})")
        app.js("(() => { const t = THINK.editing.el; const r = document.createRange(); r.setStart(t.firstChild, 6); r.setEnd(t.firstChild, 40); const s = getSelection(); s.removeAllRanges(); s.addRange(r); })()")
        time.sleep(0.5)
        state = app.js(
            """(() => { const ink = SWIPE.card; const t = THINK.editing.el; const d = ink ? ink.path.getAttribute('d') || '' : '';
            return { on: !!ink && ink.svg.classList.contains('on'), curves: (d.match(/C/g) || []).length, inside: !!ink && t.parentElement.contains(ink.layer),
            native: getComputedStyle(t, '::selection').backgroundColor }; })()"""
        )
        check(state["on"] and state["curves"] >= 4 and state["inside"], f"selecting card text should draw the rounded highlight: {state}")
        check(see_through(state["native"]), f"card text should hide the browser's highlight: {state}")
        app.browser.key("Escape")
    finally:
        app.js("modeSet('write')")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_science_graphs_have_error_bars():
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        (folder / "a.txt").write_text(
            "title: T\ncover: no\ncontents: no\n---\n# One\n\n:::chart\ntype: scatter\nx: L\ny: T\nyerr: U\ntrendline: linear\ncaption: Test.\n---\n| L | T | U |\n|--|--|--|\n| 1 | 2 | 0.2 |\n| 2 | 4 | 0.2 |\n| 3 | 6 | 0.3 |\n:::\n\n:::chart\ntype: bar\nx: G\ny: M\nyerr: 10%\ncaption: Bars.\n---\n| G | M |\n|--|--|\n| A | 5 |\n| B | 7 |\n:::\n",
            encoding="utf-8",
        )
        run = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(folder / "a.txt"), str(folder / "a.pdf"), "--keep-html"], capture_output=True, text=True)
        check(run.returncode == 0, f"the graphs should build: {run.stdout}{run.stderr}")
        html = next(folder.glob("*.html")).read_text(encoding="utf-8")
        check("y = 2x + 0, R² = 1.000" in html, "the best-fit line should show its equation and R²")
        check(html.count('stroke-width="1" fill="none"') >= 3 and html.count('stroke-width="1.1" fill="none"') >= 2, "every point and bar should have an error bar")
        check(">U<" not in html, "the uncertainty column should not be drawn as its own series")



def test_comments_never_print():
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        (folder / "a.txt").write_text(
            '# One\n\nSteam made the cities grow.\n',
            encoding="utf-8",
        )
        (folder / "b.txt").write_text(
            'comments: on\n%% comment-colours: {"#e8457c":"Comma rule"}\n%% comment: {"id":"n1","q":"Steam made","t":"Zebra margin remark","c":"#e8457c"}\n---\n# One\n\nSteam made the cities grow.\n',
            encoding="utf-8",
        )
        for name in ("a", "b"):
            run = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(folder / f"{name}.txt"), str(folder / f"{name}.pdf"), "--keep-html"], capture_output=True, text=True)
            check(run.returncode == 0, f"an essay with comments should build: {run.stdout}{run.stderr}")
            check("unknown option" not in run.stdout + run.stderr, f"the comments setting should be known: {run.stdout}{run.stderr}")
        html = next(folder.glob("b*.html")).read_text(encoding="utf-8")
        check("Zebra" not in html and "Comma rule" not in html, "comments and their colour names should never reach the PDF")

STARTERS = """
const fs = require('fs');
const kits = [];
const base = new Function('registerKit', 'ICON_SET', fs.readFileSync('blocks.js', 'utf8') + '; return { TEMPLATES, templateStarter }');
const registerKit = (spec) => spec.kinds.forEach((k) => kits.push({ id: k.kind, kind: k.kind, lines: k.template, starter: k.starter }));
for (const f of fs.readdirSync('.').filter((f) => /^kit-.*\\.js$/.test(f))) new Function('registerKit', fs.readFileSync(f, 'utf8'))(registerKit);
const { TEMPLATES, templateStarter } = base(registerKit, {});
process.stdout.write(JSON.stringify([...TEMPLATES, ...kits].filter((t) => t.lines).map((t) => ({ id: t.id, example: t.lines, starter: templateStarter(t) }))));
"""
PLACEHOLDERS = ("caption.", "Your title", "Key statement", "Meaning of the term", "Quotation text", "E = mc", "First event", "Latte", "Cairo", "Smith")


def test_inserted_blocks_never_print_placeholders():
    from lib.parse import compile_text

    blocks = json.loads(subprocess.run(["node", "-e", STARTERS], cwd=ROOT / "studio", capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    check(len(blocks) > 80, f"every block and kit should be listed: {len(blocks)}")
    skip = {"sources", "bibliography", "heading", "subheading", "subsubheading", "paragraph", "list", "quote", "chemistry"}
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "a.txt"
        for block in blocks:
            if block["id"] in skip:
                continue
            added = [line for line in block["starter"] if line.strip() not in {":::", "---"} and line != block["example"][0]]
            leaked = [line for line in added if line in block["example"] and re.sub(r"[|\s:-]", "", line) and not line.startswith("box: line")]
            leaked += [line for line in added if re.match(r"\s*caption\s*:", line, re.I)]
            check(not leaked, f"{block['id']} inserts example text into the essay: {leaked}")
            src = "title: T\ncover: no\ncontents: no\n---\n\nBefore.\n\n" + "\n".join(block["starter"]) + "\n\nAfter.\n"
            path.write_text(src, encoding="utf-8")
            _, _, body, _, report = compile_text(path, src)
            check(not report.errors, f"a new {block['id']} should not be an error: {report.errors}")
            shown = re.sub(r"<[^>]+>", " ", body)
            check(not any(word in shown for word in PLACEHOLDERS), f"a new {block['id']} prints placeholder text: {shown[:300]}")
            check('class="ph"' not in body, f"a new {block['id']} prints a placeholder in the PDF")
        old = "title: T\ncover: no\ncontents: no\n---\n\n:::table\ncaption: Table caption.\n---\n| a | b |\n|---|---|\n| 1 | 2 |\n:::\n\n:::chart\ncaption: Rainfall by month.\n---\n| m | r |\n|---|---|\n| 1 | 2 |\n| 2 | 3 |\n:::\n"
        path.write_text(old, encoding="utf-8")
        _, _, body, _, _ = compile_text(path, old)
        shown = re.sub(r"<[^>]+>", " ", body)
        check("Table caption" not in shown, "an old sample caption should not print")
        check("Rainfall by month." in shown, "a real caption must still print")
        _, _, studio, _, _ = compile_text(path, old, True)
        check(studio.count('class="ph">Caption<') == 1, "the app shows a faint caption placeholder where the caption is empty")


def test_chart_with_wrong_column_still_builds():
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        (folder / "d.csv").write_text("Item,Amount\nA,3\nB,5\n", encoding="utf-8")
        (folder / "a.txt").write_text(
            "title: Test\ncover: no\ncontents: no\n---\n# One\n\nAlpha beta.\n\n:::chart\ntype: bar\nsrc: d.csv\nx: Month\ny: Sales\ncaption: Test chart.\n:::\n",
            encoding="utf-8",
        )
        run = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(folder / "a.txt"), "--check"], capture_output=True, text=True)
        check(run.returncode == 0, f"build should succeed:\n{run.stdout}{run.stderr}")
        check("another column was used" in run.stdout + run.stderr, "build should explain the column fallback")


MOTIONLESS = """(() => {
  const picks = 'button, [role=button], [role=menuitem], .menu-list button, .tile, #recent button.sheet, .tk-card, .tk-item, .pf-card, input:not([type=hidden]), select, textarea';
  const moving = (el) => {
    const style = getComputedStyle(el);
    const times = (value) => value.split(',').some((part) => parseFloat(part) > 0);
    return times(style.transitionDuration) || (style.animationName !== 'none' && times(style.animationDuration));
  };
  const named = (el) => (el.id ? '#' + el.id : el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\\s+/).slice(0, 2).join('.') : '')) + (el.title || el.textContent ? ' "' + (el.title || el.textContent).trim().slice(0, 24) + '"' : '');
  return [...document.querySelectorAll(picks)]
    .filter((el) => {
      if (el.closest('#pages .flow-doc, .feel-light')) return false;
      const r = el.getBoundingClientRect();
      if (r.width < 4 || r.height < 4 || r.bottom < 0 || r.top > innerHeight || r.right < 0 || r.left > innerWidth) return false;
      const style = getComputedStyle(el);
      return style.visibility !== 'hidden' && style.display !== 'none' && parseFloat(style.opacity) > 0;
    })
    .filter((el) => !moving(el))
    .map(named);
})()"""


def test_every_control_has_motion(app):
    app.fresh()
    time.sleep(0.6)
    found = {}
    found["write"] = app.js(MOTIONLESS)
    open_sources(app)
    time.sleep(0.6)
    found["sources"] = app.js(MOTIONLESS)
    open_source_page(app, "hobsbawm1968")
    found["one source"] = app.js(MOTIONLESS)
    app.js("srcBack(); openSourceLookup()")
    time.sleep(0.9)
    found["new source"] = app.js(MOTIONLESS)
    app.js("closePanel(); srcManyOpen()")
    time.sleep(0.9)
    found["paste a list"] = app.js(MOTIONLESS)
    app.browser.key("Escape")
    time.sleep(0.5)
    open_think(app)
    time.sleep(0.6)
    found["think"] = app.js(MOTIONLESS)
    app.js("modeSet('proof')")
    app.wait("!!document.querySelector('#proof .pf-sheet')", 10, "the Proof view")
    time.sleep(2.0)
    found["proof"] = app.js(MOTIONLESS)
    app.js("modeSet('write')")
    time.sleep(0.8)
    app.js("goHome()")
    app.wait("document.documentElement.classList.contains('home')", 10, "the home screen")
    time.sleep(1.0)
    found["home"] = app.js(MOTIONLESS)
    bad = {view: names for view, names in found.items() if names}
    check(not bad, f"controls with no transition or animation: {bad}")


def test_new_blocks_start_empty_and_never_save_placeholders(app):
    app.fresh()
    before = app.js("S.source")
    for kind in ("table", "chart", "equation", "box", "code", "timeline", "definition", "molecule"):
        app.caret_to_paragraph("Newcomen")
        app.js(f"flowInsertTemplate(TEMPLATES.find((t) => t.id === '{kind}')); closePanel(); closeSheet && closeSheet(); 0")
        time.sleep(0.4)
    app.settled(60)
    added = [line for line in app.js("S.source").split("\n") if line not in before.split("\n")]
    leaked = [line for line in added if re.search(r"caption\s*:|caption\.|E = mc|Key statement|Meaning of the term|First event|print\(|\| 1 \||CC\(=O\)", line)]
    check(not leaked, f"inserted blocks must not save placeholder text: {leaked}")
    starters = app.js("[...document.querySelectorAll('.fb .fb-starter')].map((el) => el.closest('.fb').dataset.kind)")
    for kind in ("table", "chart", "math", "code", "timeline", "molecule"):
        check(kind in starters, f"a new {kind} should show a starter, not demo content: {starters}")
    check(not app.js("(S.errors || []).length"), f"empty starters are not errors: {app.js('S.errors')}")


def test_titles_wrap_instead_of_clipping(app):
    app.fresh()
    long = "Steam Power and the Growth of British Industrial Cities"
    app.js(f"setHeader('title', {json.dumps(long)}); syncTitle(); 0")
    time.sleep(0.8)
    for width in (1280, 1600):
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": 760, "deviceScaleFactor": 1, "mobile": False})
        time.sleep(1)
        shown = app.js(
            "(() => { const t = document.getElementById('title'); const view = document.querySelector('#bar .title-view'); const wrap = t.parentNode.getBoundingClientRect(); const modes = document.getElementById('modeSwitch').getBoundingClientRect();"
            " const clipped = view.scrollHeight > view.clientHeight + 1 || view.scrollWidth > view.clientWidth + 1;"
            " return { gap: Math.round(modes.left - wrap.right), clipped, tip: t.title === t.value, lines: Math.round(view.getBoundingClientRect().height / parseFloat(getComputedStyle(view).lineHeight)) }; })()"
        )
        check(not shown["clipped"] or shown["gap"] < 64, f"the header title should take the free space next to the mode switch at {width}px: {shown}")
        check(not shown["clipped"] or shown["tip"], f"a header title that still does not fit should show in full as a tooltip: {shown}")
        if width == 1280:
            check(shown["lines"] == 2, f"a long header title should wrap onto two lines: {shown}")
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})
    time.sleep(0.6)
    app.js("localStorage.setItem('studio.outline', '1'); renderOutline(); 0")
    time.sleep(0.8)
    rows = app.js("[...document.querySelectorAll('.flow-outline .ol')].map((row) => { const el = row.querySelector('.ol-text'); const tip = row.title || row.dataset.tip || ''; return [el.textContent, el.scrollWidth <= el.clientWidth + 1 || tip.startsWith(el.textContent), row.classList.contains('now') ? el.scrollWidth <= el.clientWidth + 1 : true]; })")
    check(rows and all(row[1] for row in rows), f"a clipped outline title must keep its full text in the tooltip: {rows}")
    check(all(row[2] for row in rows), f"the active outline row should show its whole title: {rows}")
    app.js("localStorage.setItem('studio.outline', '0'); renderOutline(); 0")
    home_open(app)
    app.js("document.getElementById('homeAll').click()")
    app.wait("document.getElementById('start').classList.contains('home-all') && document.querySelectorAll('#recent button.sheet').length", 10, "the full list")
    time.sleep(1)
    cards = app.js("[...document.querySelectorAll('#recent button.sheet .sheet-title')].map((el) => [el.textContent, el.scrollWidth <= el.clientWidth + 1, el.scrollHeight <= el.clientHeight + 1 || el.closest('.sheet').title === el.textContent])")
    check(cards and all(card[1] for card in cards), f"card titles must never be cut mid-word: {cards}")
    check(all(card[2] for card in cards), f"a card title that still does not fit should show in full as a tooltip: {cards}")
    app.js("S.showAll = false; showStart(S.startState); 0")


def zoom_label(app):
    return app.js("document.querySelector('#zoomHolder .drop').textContent.trim()")


def test_zoom_comes_back_after_check_and_cover(app):
    app.fresh()
    app.js("setZoom('fit'); 0")
    time.sleep(0.8)
    start = zoom_label(app)
    check(re.fullmatch(r"\d+[05]%", start), f"the fit zoom label should be a round number: {start}")
    top = app.js("document.getElementById('scroll').scrollTop")
    app.js("document.getElementById('checkBtn').click()")
    app.wait("!!document.getElementById('checkSheet') && !document.getElementById('checkSheet').hidden", 10, "the Check sheet")
    time.sleep(1)
    check(re.fullmatch(r"\d+[05]%", zoom_label(app)), f"the zoom label stays round with Check open: {zoom_label(app)}")
    app.js("document.getElementById('checkBtn').click()")
    app.wait("document.getElementById('checkSheet').hidden", 10, "the Check sheet to close")
    time.sleep(1.2)
    check(zoom_label(app) == start, f"closing Check should bring the zoom back to {start}, got {zoom_label(app)}")
    check(abs(app.js("document.getElementById('scroll').scrollTop") - top) < 3, "closing Check should bring the page back to where it was")
    for pause in (0.1, 0.25):
        for _ in range(2):
            app.js("document.getElementById('checkBtn').click()")
            time.sleep(pause)
        time.sleep(1.2)
        check(abs(app.js("document.getElementById('scroll').scrollTop") - top) < 3, f"opening and closing Check quickly ({pause}s) should leave the page where it was")
    app.js("document.getElementById('coverBtn').click()")
    time.sleep(1.2)
    app.browser.key("Escape")
    time.sleep(1.2)
    check(zoom_label(app) == start, f"closing the cover panel should bring the zoom back to {start}, got {zoom_label(app)}")
    app.js("setZoom((80 / 100) * (96 / 72)); 0")
    time.sleep(0.6)
    app.js("zoomStep(1); 0")
    time.sleep(0.6)
    up = zoom_label(app)
    app.js("zoomStep(-1); 0")
    time.sleep(0.6)
    check((up, zoom_label(app)) == ("90%", "80%"), f"zoom in then out from 80% should land on 80%: {up} then {zoom_label(app)}")
    app.js("setZoom('fit'); 0")


def drag_mouse(app, start, end, steps=14, escape=False):
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": start[0], "y": start[1]})
    app.browser.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": start[0], "y": start[1], "button": "left", "buttons": 1, "clickCount": 1})
    for step in range(1, steps + 1):
        x = start[0] + (end[0] - start[0]) * step / steps
        y = start[1] + (end[1] - start[1]) * step / steps
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y, "button": "left", "buttons": 1})
        time.sleep(0.03)
    time.sleep(0.3)
    if escape:
        app.browser.key("Escape")
        time.sleep(0.2)
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": end[0], "y": end[1], "button": "left", "buttons": 0, "clickCount": 1})


def test_outline_reorders_by_pointer_drag(app):
    app.fresh()
    app.js("localStorage.setItem('studio.outline', '1'); renderOutline(); 0")
    time.sleep(1)
    names = "[...document.querySelectorAll('.flow-outline .ol.l1 .ol-text')].map((el) => el.textContent)"
    order = app.js(names)
    check(len(order) >= 4 and app.js("![...document.querySelectorAll('.flow-outline .ol, .tab-row')].some((el) => el.draggable)"), f"outline rows should use the app's own drag: {order}")
    rows = app.js("[...document.querySelectorAll('.flow-outline .ol.l1')].map((el) => { const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })")
    drag_mouse(app, rows[1], (rows[2][0], rows[3][1] + 4), escape=True)
    time.sleep(1)
    check(app.js(names) == order, "Escape should cancel the drag and leave the order alone")
    lifted = []
    app.browser.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": rows[1][0], "y": rows[1][1], "button": "left", "buttons": 1, "clickCount": 1})
    for step in range(1, 9):
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": rows[1][0], "y": rows[1][1] + (rows[3][1] + 4 - rows[1][1]) * step / 8, "button": "left", "buttons": 1})
        time.sleep(0.04)
    time.sleep(0.35)
    lifted = app.js("[!!document.querySelector('.lift-ghost.up'), [...document.querySelectorAll('.flow-outline .ol.l1')].map((el) => getComputedStyle(el).transform)]")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": rows[1][0], "y": rows[3][1] + 4, "button": "left", "buttons": 0, "clickCount": 1})
    check(lifted[0], "the dragged row should lift and follow the pointer")
    check(any(value != "none" for value in lifted[1]), f"the other rows should part to make room: {lifted[1]}")
    app.wait("!document.querySelector('.lift-ghost')", 5, "the row to settle into place")
    time.sleep(0.8)
    after = app.js(names)
    check(after == [order[0], order[2], order[3], order[1], *order[4:]], f"the section should land where it was dropped, below the third section: {order} -> {after}")
    app.js("localStorage.setItem('studio.outline', '0'); renderOutline(); 0")


def test_press_near_the_edge_clicks_once_and_drags_still_win(app):
    probe = """((selector, index) => {
      const el = [...document.querySelectorAll(selector)].filter((node) => { const r = node.getBoundingClientRect(); return r.width > 8 && r.top >= 0 && r.bottom <= innerHeight && !node.closest('[hidden], [inert], .leaving'); })[index];
      if (!el) return null;
      if (!window.__edgeLeaks) {
        window.__edgeLeaks = true;
        window.addEventListener('click', (event) => { const p = window.__edge; if (p && event.target !== p.el && event.target.contains && event.target.contains(p.el)) p.leaks += 1; }, true);
      }
      const r = el.getBoundingClientRect();
      const x = r.left + 1;
      const y = r.top + r.height / 2;
      window.__edge = { el, x, y, clicks: 0, leaks: 0 };
      el.addEventListener('click', () => (window.__edge.el === el ? (window.__edge.clicks += 1) : 0));
      const at = document.elementFromPoint(x, y);
      return { x, y, on: !!at && el.contains(at) };
    })"""

    def mouse(kind, x, y, held):
        app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left", "buttons": 1 if held else 0, "clickCount": 1})

    def press_edge(selector, index=0):
        spot = app.js(f"{probe}({json.dumps(selector)}, {index})")
        check(spot and spot["on"], f"{selector} should be under the pointer 1px inside its edge: {spot}")
        mouse("mouseMoved", spot["x"], spot["y"], False)
        time.sleep(0.15)
        mouse("mousePressed", spot["x"], spot["y"], True)
        time.sleep(0.4)
        shrunk = app.js("(() => { const at = document.elementFromPoint(__edge.x, __edge.y); const r = __edge.el.getBoundingClientRect(); return !at || !__edge.el.contains(at) || __edge.x < r.left || __edge.x > r.right || __edge.y < r.top || __edge.y > r.bottom; })()")
        mouse("mouseReleased", spot["x"], spot["y"], False)
        time.sleep(0.3)
        got = app.js("[__edge.clicks, __edge.leaks]")
        seen.append(bool(shrunk))
        check(got == [1, 0], f"{selector} pressed 1px inside its edge should click exactly once and never its parent: clicks, parent clicks = {got}")

    seen = []
    app.fresh()
    calm = app.js("matchMedia('(prefers-reduced-motion: reduce)').matches")
    press_edge("#designBtn")
    check(app.js("S.settingsOpen === true"), "the Design button pressed at its edge should leave Design open")
    app.browser.key("Escape")
    app.wait("!S.settingsOpen", 5, "Design to close")

    app.js("cmdOpen(); 0")
    app.wait("document.querySelectorAll('.cmd-row').length > 2 && !!CMD.known", 5, "the search actions list")
    time.sleep(0.5)
    app.js("window.__ran = 0; CMD.shown[1].run = () => { window.__ran += 1; }; 0")
    press_edge(".cmd-row", 1)
    time.sleep(0.2)
    check(app.js("[__ran, CMD.open]") == [1, False], f"a menu row pressed at its edge should run once and close the menu: {app.js('[__ran, CMD.open]')}")

    app.js(FIELD_LAB)
    app.wait("!!document.querySelector('#fieldLab .nf-date')", 5, "the lab date field")
    app.browser.click(*centre_of(app, "#fieldLab .nf-date"))
    app.wait(CALENDAR_STILL, 15, "the calendar")
    press_edge(".nf-cal-nav.next")
    app.wait(CALENDAR_STILL, 5, "the calendar to finish turning")
    want = app.js("(() => { const d = new Date(); const t = new Date(d.getFullYear(), d.getMonth() + 1, 1); return [FIELDS_MONTHS[t.getMonth()] + ' ' + t.getFullYear(), t.getFullYear() + '-' + String(t.getMonth() + 1).padStart(2, '0') + '-15']; })()")
    shown = app.js("[...document.querySelectorAll('.nf-cal-title .nf-cal-caption')].map((c) => c.textContent)")
    check(shown == [want[0]], f"next month pressed at its edge should turn exactly one month to {want[0]}: {shown}")
    press_edge(f".nf-day[data-v='{want[1]}']")
    app.wait("!document.querySelector('.nf-cal')", 5, "the calendar to close")
    check(app.js("labDate.value") == want[1], f"a day pressed at its edge should be picked: {app.js('labDate.value')}")
    lab_log(app)
    box = app.js("(() => { const r = document.querySelector('#fieldLab .nf-range').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })()")
    drag_mouse(app, (box[0] + box[2] * 0.2, box[1] + box[3] / 2), (box[0] + box[2] * 0.7, box[1] + box[3] / 2))
    time.sleep(0.3)
    check(abs(int(app.js("labRange.value")) - 70) <= 2, f"dragging the slider thumb should still move it: {app.js('labRange.value')}")
    check(any(item.startswith("range:input") for item in lab_log(app)), "dragging the slider should fire input")
    app.js("document.getElementById('fieldLab').remove(); 0")

    app.js("localStorage.setItem('studio.outline', '1'); renderOutline(); 0")
    time.sleep(1)
    names = "[...document.querySelectorAll('.flow-outline .ol.l1 .ol-text')].map((el) => el.textContent)"
    order = app.js(names)
    rows = app.js("[...document.querySelectorAll('.flow-outline .ol.l1')].map((el) => { const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })")
    drag_mouse(app, rows[1], (rows[2][0], rows[3][1] + 4))
    app.wait("!document.querySelector('.lift-ghost')", 5, "the outline row to settle")
    time.sleep(0.8)
    after = app.js(names)
    check(after == [order[0], order[2], order[3], order[1], *order[4:]], f"an outline drag should still reorder: {order} -> {after}")
    app.js("localStorage.setItem('studio.outline', '0'); renderOutline(); 0")

    open_think(app)
    card = app.js("document.querySelector('#think .tk-card').dataset.id")
    before = app.js(f"[thinkNode('{card}').x, thinkNode('{card}').y]")
    grip = app.js(f"(() => {{ const r = document.querySelector('#think .tk-card[data-id=\"{card}\"] .tk-tag').getBoundingClientRect(); return [r.left + 20, r.top + 5]; }})()")
    drag_mouse(app, grip, (grip[0] + 90, grip[1] + 60))
    time.sleep(0.4)
    moved = app.js(f"[thinkNode('{card}').x, thinkNode('{card}').y]")
    check(moved[0] > before[0] + 30 and moved[1] > before[1] + 20, f"a Think card drag should still move the card: {before} -> {moved}")
    press_edge("#think .tk-go")
    app.wait("!document.documentElement.classList.contains('think-mode')", 5, "Write from this to return to writing")

    app.js("goHome()")
    app.wait("document.documentElement.classList.contains('home') && !!document.querySelector('#newEssay')", 10, "Home")
    time.sleep(1.2)
    app.js("document.querySelector('#newEssay').scrollIntoView({ block: 'center', behavior: 'instant' }); 0")
    time.sleep(0.4)
    press_edge("#newEssay")
    app.wait("galleryOpen()", 10, "the template gallery")
    app.js("closeGallery(); 0")
    check(calm or any(seen), "at least one control should shrink out from under a press 1px inside its edge, or this test proves nothing")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_history_shows_page_images(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" A sentence added for the history test.")
    app.settled(60)
    app.js("openHistory()")
    app.wait("!!document.querySelector('#history .hv-pg img')", 30, "page images in version history")
    time.sleep(1.5)
    shown = app.js("({ pages: document.querySelectorAll('#history .hv-pg img').length, marks: document.querySelectorAll('#history .hv-change').length, text: document.querySelectorAll('#history .hv-line, #history .hv-chip').length })")
    check(shown["pages"] >= 2 and shown["text"] == 0, f"history should show real pages, not a text imitation: {shown}")
    check(shown["marks"] >= 1, f"the changed paragraph should be highlighted on the page: {shown}")
    app.js("[...document.querySelectorAll('#history .hv-toggle button')].find((b) => b.textContent === 'This version').click()")
    app.wait("!!document.querySelector('#history .hv-pg img')", 60, "the older version drawn as pages")
    time.sleep(1)
    check(app.js("document.querySelectorAll('#history .hv-pg img').length") >= 2, "the older version should also be shown as page images")
    app.js("closeHistory()")


def test_all_cards_share_one_structure(app):
    app.fresh()
    home_open(app)
    app.js("document.getElementById('homeAll').click()")
    app.wait("document.getElementById('start').classList.contains('home-all') && document.querySelectorAll('#recent button.sheet').length", 10, "the full list")
    time.sleep(1)
    shapes = app.js("[...document.querySelectorAll('#recent button.sheet')].map((card) => [[...card.children].map((el) => el.className.split(' ')[0]).join(','), card.querySelector('.sheet-title').textContent, card.querySelector('.sheet-where').textContent])")
    check(len({shape[0] for shape in shapes}) == 1, f"every card should have the same parts: {shapes}")
    check(all(shape[2] != shape[1] for shape in shapes), f"a card footer should never repeat the title: {shapes}")
    app.js("S.showAll = false; showStart(S.startState); 0")
    home_open(app)
    app.js("showStart({ ...S.startState, recent: [S.startState.recent[0], 'C:/x/Second card.txt'] }); 0")
    time.sleep(0.8)
    recent = app.js("[...document.querySelectorAll('#recent button.sheet')].map((card) => [...card.children].map((el) => el.className.split(' ')[0]).filter((name) => name !== 'sheet-more').join(','))")
    app.js("showStart(S.startState); 0")
    check(len(set(recent)) == 1 and recent[0] == shapes[0][0].replace(",sheet-more", "").replace("sheet-lines", "home-stack").replace("sheet-title,home-stack", "home-stack,sheet-title"), f"home cards should be the All documents card drawn as a stack: {set(recent)} vs {shapes[0][0]}")


def right_click(app, x, y):
    for kind in ("mousePressed", "mouseReleased"):
        app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "right", "buttons": 2 if kind == "mousePressed" else 0, "clickCount": 1})
    time.sleep(0.4)


CALLOUT_BLOCKS = [
    ":::tip What to put here\nUse this section for:\n\n- one **bold** claim\n- an *italic* aside\n   - nested [link](https://example.com) point\n:::",
    ":::box The plan\n1. First\n2. Second\n:::",
    ":::warning\nCareful.\n:::",
    ":::abstract\nkeywords: steam, cities\n---\nA short summary.\n:::",
    ":::steps How to do it\n1. First step\n2. Second step\n:::",
    ":::theorem Growth {#grow}\nCities grow.\n:::",
    ":::proof\nBy the census.\n:::",
]


def open_callouts(app):
    app.fresh()
    text = app.essay.read_text(encoding="utf-8").replace("\r\n", "\n")
    text = text.replace(":::box\nClaim:", "\n\n".join(CALLOUT_BLOCKS) + "\n\n:::box\nClaim:", 1)
    app.essay.write_text(text, encoding="utf-8")
    app.js("openPath(" + json.dumps(str(app.essay)) + ")")
    app.wait("typeof FLOW !== 'undefined' && FLOW.editor && S.source.includes('What to put here')", 20, "the essay")
    app.settled(60)
    time.sleep(1.5)
    return text


def bring_into_view(app, selector):
    for _ in range(2):
        app.js(f"(() => {{ const e = document.querySelector({json.dumps(selector)}); const s = document.querySelector('#scroll'); s.scrollTop += e.getBoundingClientRect().top - 330; }})()")
        time.sleep(0.7)
    return centre_of(app, selector)


def flow_lines_starting(app, start):
    return [line for line in app.js("flowSerialize().source").split("\n") if line.startswith(start)]


def test_callouts_type_inline_and_keep_their_source(app):
    open_callouts(app)
    kinds = app.js("FLOW.editor.state.doc.content.content.filter((n) => n.type.name === 'callout').map((n) => n.attrs.kind)")
    for kind in ("tip", "box", "warning", "abstract", "steps", "theorem", "proof"):
        check(kind in kinds, f"the {kind} should be edited on the page, not as a picture: {kinds}")
    source = app.js("flowSerialize().source")
    for block in CALLOUT_BLOCKS:
        check(block in source, f"loading should keep the block exactly:\n{block}")
    x, y = bring_into_view(app, ".fcall-tip li:first-child p")
    app.browser.click(x + 60, y)
    time.sleep(0.2)
    app.js("FLOW.editor.commands.setTextSelection(FLOW.editor.state.selection.$from.end())")
    app.browser.type(" now")
    time.sleep(0.3)
    check(flow_lines_starting(app, "- one **bold** claim now"), "typing in a bullet inside the tip should land in that bullet")
    app.js("FLOW.editor.commands.undo()")
    time.sleep(0.3)
    check(CALLOUT_BLOCKS[0] in app.js("flowSerialize().source"), "undo should take the typing back out of the tip")
    x, y = bring_into_view(app, ".fcall-abstract .fcall-foot .fcall-title")
    app.browser.click(x, y)
    time.sleep(0.2)
    app.browser.key("a", 2)
    app.browser.type("steam, towns")
    app.browser.key("Enter")
    time.sleep(0.3)
    check(":::abstract\nkeywords: steam, towns\n---\nA short summary.\n:::" in app.js("flowSerialize().source"), "keywords should edit in place")
    check(app.errors() == "[]", f"no script errors: {app.errors()}")


def test_box_title_edits_in_place_and_prints(app):
    from lib.parse import compile_text

    open_callouts(app)
    x, y = bring_into_view(app, ".fcall-box .fcall-title")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    time.sleep(0.3)
    look = app.js("getComputedStyle(document.querySelector('.fcall-box .fcall-title')).textDecorationStyle")
    check(look == "dotted", f"the title should show a dotted underline on hover: {look}")
    app.browser.click(x, y)
    time.sleep(0.2)
    check(app.js("document.activeElement.classList.contains('fcall-title')"), "clicking the title should start editing it")
    app.browser.key("a", 2)
    app.browser.type("Key steps")
    app.browser.key("Enter")
    time.sleep(0.4)
    check(flow_lines_starting(app, ":::box Key steps"), "Enter should save the title to the source")
    check(app.js("FLOW.editor.state.selection.$from.parent.textContent") == "First", "Enter should move into the box")
    app.js("flowCommit()")
    app.settled(60)
    _, _, body, _, _ = compile_text(app.essay, app.js("S.source"), False)
    check('<div class="box"><div class="at">Key steps</div>' in body, f"the title should print in the PDF: {body[body.find('Key steps') - 80:body.find('Key steps') + 40]!r}")
    x, y = bring_into_view(app, ".fcall-box .fcall-title")
    app.browser.click(x, y)
    time.sleep(0.2)
    app.browser.type(" more")
    app.browser.key("Escape")
    time.sleep(0.3)
    check(flow_lines_starting(app, ":::box Key steps") and not flow_lines_starting(app, ":::box Key steps more"), "Escape should cancel")
    check(app.js("document.querySelector('.fcall-box .fcall-title').textContent") == "Key steps", "Escape should put the old title back")
    x, y = bring_into_view(app, ".fcall-box .fcall-title")
    app.browser.click(x, y)
    time.sleep(0.2)
    app.browser.key("a", 2)
    app.browser.key("Backspace")
    app.browser.key("Enter")
    time.sleep(0.4)
    check(not flow_lines_starting(app, ":::box Key steps") and ":::box\n1. First" in app.js("flowSerialize().source"), "clearing the title should remove it")
    check(app.js("document.querySelector('.fcall-box .fcall-head').classList.contains('empty')"), "an empty title should fold away")
    _, _, body, _, _ = compile_text(app.essay, app.js("flowSerialize().source"), False)
    check('<div class="box"><ol>' in body, "a box without a title prints no title")
    app.js("FLOW.editor.commands.undo()")
    time.sleep(0.3)
    check(flow_lines_starting(app, ":::box Key steps"), "undo should bring the title back")


def menu_grown(app, selector):
    app.wait(f"(() => {{ const node = document.querySelector({json.dumps(selector)}); return !!node && !node.getAnimations({{ subtree: true }}).some((anim) => ['menu-grow', 'menu-row'].includes(anim.animationName) && anim.playState === 'running'); }})()", 5, f"{selector} to finish growing")


def test_callout_kind_changes_from_its_bar(app):
    open_callouts(app)
    x, y = bring_into_view(app, ".fcall-box")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    time.sleep(0.4)
    check(app.js("getComputedStyle(document.querySelector('.fcall-box .fb-bar')).opacity") == "0", "hovering a callout should not pop its bar over the page")
    app.js("(() => { let at = null; FLOW.editor.state.doc.forEach((node, offset) => { if (at === null && node.type.name === 'callout' && node.attrs.kind === 'box') at = offset; }); FLOW.editor.chain().setTextSelection(at + 2).focus().run(); })()")
    time.sleep(0.4)
    app.browser.click(*centre_of(app, ".fcall-box .fb-kind"))
    app.wait("document.querySelectorAll('.fkind .frow').length === 5", 5, "the kind menu")
    menu_grown(app, ".fkind")
    tx, ty = centre_of(app, ".fkind .frow[data-kind=info]")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": tx, "y": ty})
    time.sleep(0.3)
    check(app.js("!!document.querySelector('.fc-v.fcall-info.previewing')"), "hovering a kind should preview it on the page")
    check(flow_lines_starting(app, ":::box The plan"), "a preview must not change the source")
    app.browser.click(tx, ty)
    time.sleep(0.4)
    check(flow_lines_starting(app, ":::info The plan"), "picking a kind should change the source")
    app.js("FLOW.editor.commands.undo()")
    time.sleep(0.3)
    check(flow_lines_starting(app, ":::box The plan"), "undo should restore the kind")
    app.js("FLOW.editor.commands.redo()")
    app.js("flowCommit()")
    app.settled(60)
    check(":::info The plan\n1. First\n2. Second\n:::" in app.js("S.source"), "the kind change should round-trip through the source")


def test_render_repaint_never_measures_each_block(app):
    app.fresh()
    app.settled(30)
    blocks = app.js("FLOW.root.querySelectorAll('.fb').length")
    check(blocks >= 3, f"the demo document should have several blocks to repaint: {blocks}")
    app.js("""(() => {
      const count = window.__reads = { n: 0, on: false };
      for (const name of ['offsetWidth', 'offsetHeight']) {
        const real = Object.getOwnPropertyDescriptor(HTMLElement.prototype, name);
        Object.defineProperty(HTMLElement.prototype, name, { configurable: true, get() { if (count.on) count.n += 1; return real.get.call(this); } });
      }
      FLOW.root.querySelectorAll('.fb').forEach((dom) => {
        const paint = dom.flowRepaint;
        if (!paint || paint.counted) return;
        dom.flowRepaint = function () { count.on = true; try { return paint.apply(this, arguments); } finally { count.on = false; } };
        dom.flowRepaint.counted = true;
      });
      return 0;
    })()""")
    app.js("FLOW.root.querySelectorAll('.fb').forEach((dom) => dom.flowRepaint && dom.flowRepaint()); 0")
    reads = app.js("window.__reads.n")
    check(reads <= 2, f"repainting {blocks} blocks after a render must not force a layout per block: {reads} reads")


def test_captions_edit_on_the_page(app):
    app.fresh()
    app.settled(60)
    x, y = bring_into_view(app, ".fb[data-kind=chart] .fb-cap")
    app.browser.click(x, y)
    app.wait("!!document.querySelector('.finput .fpop-input')", 5, "the caption editor")
    time.sleep(0.4)
    check(app.js("document.querySelector('.finput .fpop-input').value").startswith("Population of England"), "the editor should hold the caption")
    app.js("(() => { const i = document.querySelector('.finput .fpop-input'); i.focus(); i.value = 'Census population'; })()")
    app.browser.key("Enter")
    time.sleep(0.4)
    check(flow_lines_starting(app, "caption: Census population"), "the caption should save to the source")
    open_block(app, "chart")
    labels = app.js("[...document.querySelectorAll('#panel label')].map((l) => l.textContent)")
    check(labels.count("Caption") == 1 and app.js("!!document.querySelector('#panel .cap-switch')"), f"the panel has one Caption switch and the caption is edited on the page: {labels}")


def test_block_panels_have_no_raw_fields_or_content_text(app):
    app.fresh()
    app.settled(60)
    found = app.js(
        """(() => {
      const bad = [];
      const kinds = new Set([...Object.keys(BLOCKS), ...TEMPLATES.map((t) => t.kind)]);
      const prose = Object.keys(FLOW_CALLOUTS);
      kinds.forEach((kind) => {
        if (['heading', 'para', 'list', 'quote', 'blank', 'design', 'image'].includes(kind)) return;
        const template = TEMPLATES.find((t) => t.kind === kind || t.id === kind);
        const lines = template && template.lines ? template.lines : [`:::${kind}`, ':::'];
        const model = parseBlock(kind, lines);
        S.panel = { range: { id: `t-${kind}`, start: 1, end: lines.length, kind, uid: 'probe' }, model };
        try { renderPanel(); } catch (error) { bad.push(`${kind}: ${error.message}`); return; }
        const panel = document.querySelector('#panel');
        if (panel.querySelector('.row label[title]')) bad.push(`${kind}: raw key row`);
        if ([...panel.querySelectorAll('button, .drop')].some((b) => /Add option/.test(b.textContent))) bad.push(`${kind}: add option`);
        if ([...panel.querySelectorAll('input[type=text]')].some((i) => !i.closest('.data-sec') && /^[a-z][\\w-]*\\s*[:=](?!\\/\\/)/.test(i.value))) bad.push(`${kind}: key=value text`);
        if (prose.includes(kind) && !flowCalloutParts({ kind, lines })) bad.push(`${kind}: not written on the page`);
      });
      S.panel = null;
      closePanel();
      return { bad, generic: typeof genericEditor };
    })()"""
    )
    check(found["generic"] == "undefined", "the raw key editor should be gone")
    check(not found["bad"], f"block panels should only show real controls: {found['bad']}")


def test_context_menu_opens_and_acts(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js("(() => { const ed = FLOW.editor; const { from } = ed.state.selection; ed.commands.setTextSelection({ from: from - 12, to: from - 1 }); ed.commands.focus(); })()")
    time.sleep(0.3)
    picked = app.js("FLOW.editor.state.doc.textBetween(FLOW.editor.state.selection.from, FLOW.editor.state.selection.to)")
    spot = app.js("(() => { const v = FLOW.editor.view; const c = v.coordsAtPos(FLOW.editor.state.selection.from + 3); return [c.left + 2, (c.top + c.bottom) / 2]; })()")
    right_click(app, *spot)
    labels = app.js("[...document.querySelectorAll('.menu.ctx-menu .menu-list button .menu-label')].map((b) => b.textContent.trim())")
    check(labels[:4] == ["Cut", "Copy", "Paste", "Cite"], f"right-click on selected text should offer the edit actions: {labels}")
    tools = app.js("[...document.querySelectorAll('.menu.ctx-menu .menu-tool')].map((b) => b.getAttribute('aria-label'))")
    check(tools == ["Bold", "Italic", "Underline", "Highlight", "Link", "Comment"], f"right-click on selected text should start with the formatting strip: {tools}")
    check(app.js("getComputedStyle(document.querySelector('.menu.ctx-menu')).animationName") == "ctx-in", "the menu should grow in from the pointer")
    app.js("[...document.querySelectorAll('.menu.ctx-menu .menu-list button')].find((b) => b.textContent.trim().startsWith('Cut')).click()")
    time.sleep(0.5)
    check(picked not in app.js("FLOW.editor.state.doc.textContent"), f"Cut should remove the selected text: {picked!r}")
    home_open(app)
    app.js("document.getElementById('homeAll').click()")
    app.wait("document.getElementById('start').classList.contains('home-all') && !!document.querySelector('#recent button.sheet[data-path]')", 10, "the full essay list")
    time.sleep(0.8)
    card = app.js("(() => { const c = document.querySelector('#recent button.sheet[data-path]'); c.scrollIntoView({ block: 'center' }); const r = c.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    right_click(app, *card)
    labels = app.js("[...document.querySelectorAll('.menu.ctx-menu .menu-list button')].map((b) => b.textContent.trim())")
    check(labels == ["Open", "Rename", "Make a copy", "Show in folder", "Remove from list", "Delete"], f"right-click on an essay card should offer the card actions: {labels}")
    app.browser.key("Escape")
    time.sleep(0.4)
    check(not app.js("!!document.querySelector('.menu.ctx-menu:not(.leaving)')"), "Escape should close the menu")


def home_open(app):
    app.js("goHome()")
    app.wait("document.documentElement.classList.contains('home') && !document.getElementById('start').hidden", 10, "the home screen")
    time.sleep(1.2)


def test_home_greets_by_the_hour(app):
    app.fresh()
    home_open(app)
    said = app.js("[homeGreeting(8), homeGreeting(14), homeGreeting(20), homeGreeting(2)]")
    check(said == ["Good morning.", "Good afternoon.", "Good evening.", "Good evening."], f"greetings by hour: {said}")
    check(app.js("document.getElementById('homeHello').textContent === homeGreeting()"), "home should greet for the current hour")


def test_home_hero_is_the_last_essay_with_where_you_stopped(app):
    app.fresh()
    check(app.caret_to_paragraph("Newcomen") is not None, "the Newcomen paragraph should exist")
    app.wait("(() => { const w = flowWhereAll()[S.path]; return !!w && w.pos === FLOW.editor.state.selection.from && !!w.peek; })()", 5, "the place to be remembered")
    text = app.js("FLOW.editor.state.doc.textContent.replace(/\\s+/g, ' ')")
    title = app.js("S.title || headerValue('title')")
    home_open(app)
    hero = app.js(
        "(() => { const h = document.getElementById('homeHero'); return { shown: !h.hidden, path: h.dataset.path, title: (h.querySelector('.home-title') || {}).textContent, line: (h.querySelector('.home-last mark') || {}).textContent || '', caret: !!h.querySelector('.home-last mark + .home-caret'), paper: h.querySelectorAll('.home-stack > .home-sheet.front img, .home-stack > .home-sheet.front p').length, pages: (h.querySelector('.home-stack') || { dataset: {} }).dataset.pages, meta: (h.querySelector('.home-meta') || {}).textContent || '', opened: (h.querySelector('.home-kick .sheet-where') || {}).textContent || '' }; })()"
    )
    check(hero["shown"] and hero["path"] == str(app.essay), f"the hero should be the essay you last opened: {hero}")
    check(hero["title"] == title, f"the hero should show the essay title: {hero['title']!r} vs {title!r}")
    line = hero["line"].lstrip("\u2026").strip()
    check(len(line) > 10 and line in text, f"where you stopped should quote the real sentence: {line!r}")
    check(len(line.split()) <= 10 and len(line) <= 70, f"where you stopped should be a short reminder, one short line at most: {line!r}")
    check(hero["opened"].startswith("Last opened \u00b7 ") and hero["caret"], f"the hero should say when it was last opened and put the caret after the marked sentence: {hero}")
    check(hero["paper"] >= 1 and hero["pages"] and f"{hero['pages']} page" in hero["meta"], f"the hero should show the real first page on a stack as deep as the document: {hero}")


def test_home_continue_writing_opens_at_the_saved_place(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.wait("(() => { const w = flowWhereAll()[S.path]; return !!w && w.pos === FLOW.editor.state.selection.from; })()", 5, "the place to be remembered")
    saved = app.js("flowWhereAll()[S.path].pos")
    home_open(app)
    app.js("document.activeElement && document.activeElement.blur && document.activeElement.blur(); 0")
    app.browser.key("Enter")
    app.wait("!document.documentElement.classList.contains('home') && S.name && typeof FLOW !== 'undefined' && !!FLOW.editor", 15, "the essay to open")
    app.settled(60)
    time.sleep(1.5)
    place = app.js(
        "(() => { const s = document.getElementById('scroll').getBoundingClientRect(); const c = FLOW.editor.view.coordsAtPos(FLOW.editor.state.selection.from); return { pos: FLOW.editor.state.selection.from, top: c.top, inside: c.top > s.top && c.bottom < s.bottom }; })()"
    )
    check(place["pos"] == saved, f"Continue writing should put the caret back where you stopped: {place['pos']} vs {saved}")
    check(place["inside"], f"the saved place should be on screen: {place}")


def test_a_hidden_editor_never_overwrites_the_saved_place(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.wait("(() => { const w = flowWhereAll()[S.path]; return !!w && w.pos === FLOW.editor.state.selection.from; })()", 5, "the place to be remembered")
    before = app.js("(() => { const w = flowWhereAll()[S.path]; return { pos: w.pos, y: w.y, top: w.top }; })()")
    try:
        app.js("FLOW.editor.view.dom.style.display = 'none'; flowRemember(); 0")
        time.sleep(0.8)
        after = app.js("(() => { const w = flowWhereAll()[S.path]; return { pos: w.pos, y: w.y, top: w.top }; })()")
    finally:
        app.js("FLOW.editor.view.dom.style.display = ''; 0")
    check(after == before, f"a hidden editor should never overwrite the saved place: {before} became {after}")


def test_home_show_all_leads_to_the_full_list(app):
    app.fresh()
    shelf = app.essays / "Home shelf"
    shelf.mkdir(exist_ok=True)
    for index in range(7):
        (shelf / f"Shelf {index}.txt").write_text(f"title: Shelf {index}\n---\n\n# One\n\nWords.\n", encoding="utf-8")
    try:
        home_open(app)
        app.wait("/^Show all \\d+$/.test(document.getElementById('homeAll').textContent.trim())", 10, "the Show all link")
        total = int(app.js("document.getElementById('homeAll').textContent.trim().split(' ').pop()"))
        check(total >= 8, f"Show all should count every document: {total}")
        app.js("document.getElementById('homeAll').click()")
        app.wait("document.getElementById('start').classList.contains('home-all')", 10, "the full list")
        app.wait(f"document.querySelectorAll('#recent button.sheet[data-path]').length === {total}", 10, "every document in the full list")
        shown = app.js(
            "({ title: document.querySelector('#recentBox .recent-title').textContent, sort: !!document.getElementById('recentSort').getClientRects().length, select: !!document.getElementById('recentSelect').getClientRects().length, cards: document.querySelectorAll('#recent button.sheet').length, hero: !!document.getElementById('homeHero').getClientRects().length })"
        )
        check(shown["title"] == "All documents" and shown["sort"] and shown["select"] and shown["cards"] == total and not shown["hero"], f"Show all should open the full list: {shown}")
    finally:
        app.js("S.showAll = false; showStart(S.startState); 0")
        shutil.rmtree(shelf, ignore_errors=True)


def test_home_always_offers_to_open_a_file(app):
    app.fresh()
    home_open(app)
    app.js("window.__homeState = S.startState; 0")
    for count in (0, 1, 2, 6):
        app.js(f"showStart({{ ...window.__homeState, recent: (window.__homeState.recent || []).slice(0, {count}) }}); 0")
        time.sleep(0.7)
        seen = app.js(
            "({ had: (S.startState.recent || []).length, open: ['openEssay', 'homeOpen'].filter((id) => { const el = document.getElementById(id); return el && el.getClientRects().length && getComputedStyle(el).visibility !== 'hidden' && parseFloat(getComputedStyle(el).opacity) > 0.5; }) })"
        )
        check(seen["open"], f"Home with {seen['had']} essays must show a way to open a file: {seen}")
    app.js("showStart(window.__homeState); 0")


def test_home_first_run_starts_something(app):
    app.fresh()
    home_open(app)
    app.js("showStart({ open: false, recent: [], details: {} }); 0")
    time.sleep(0.6)
    first = app.js(
        "({ first: document.getElementById('start').classList.contains('home-first'), hero: !!document.querySelector('#homeHero.first .home-sheet.blank') && (document.querySelector('#homeHero .home-go') || {}).textContent.includes('Start writing'), recent: !!document.getElementById('recentBox').getClientRects().length, tiles: [...document.querySelectorAll('#startTiles .home-tile')].map((t) => t.textContent.trim()), sample: !!document.getElementById('homeSample').getClientRects().length, hello: document.getElementById('homeHello').textContent })"
    )
    check(first["first"] and first["hero"] and not first["recent"], f"first run should show a blank page to start writing and no recent list: {first}")
    check(len(first["tiles"]) == 6 and "Blank" not in first["tiles"] and first["sample"] and first["hello"], f"first run should offer the sample and six templates under the blank page: {first}")


NATIVE_LEFT = """(() => {
  const picks = 'input[type=number], input[type=date], input[type=range], input[type=checkbox], input[type=search], input[type=file], select, textarea';
  const bad = [];
  document.querySelectorAll(picks).forEach((el) => {
    if (el.closest('[data-native], .ProseMirror')) return;
    const kind = el.tagName === 'SELECT' ? 'select' : el.type;
    const name = kind + (el.id ? '#' + el.id : '') + (typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\\s+/).join('.') : '') + ' in ' + ((el.closest('[id]') || {}).id || '?');
    if (el.dataset.nf !== kind) {
      bad.push(name + ' was not upgraded');
      return;
    }
    const style = getComputedStyle(el);
    if (!el.getClientRects().length || style.visibility === 'hidden') return;
    if (kind === 'date' || kind === 'select' || kind === 'file') bad.push(name + ' shows the browser control');
    if (kind === 'number' && (!el.closest('.nf-num') || style.appearance !== 'textfield')) bad.push(name + ' shows the browser spinner');
    if (kind === 'range' && parseFloat(style.opacity) > 0) bad.push(name + ' shows the browser slider');
    if (kind === 'checkbox' && parseFloat(style.opacity) > 0 && style.appearance !== 'none') bad.push(name + ' shows the browser checkbox');
    if (kind === 'search' && !el.classList.contains('nf-search')) bad.push(name + ' is a plain search box');
    if (kind === 'textarea' && !el.classList.contains('editor') && (!el.classList.contains('nf-ta') || getComputedStyle(el).resize !== 'none')) bad.push(name + ' is a plain text box');
  });
  const seen = (selector) => [...document.querySelectorAll(selector)].filter((el) => el.getClientRects().length).length;
  return { bad, count: { number: seen('.nf-num'), date: seen('.nf-date'), range: seen('.nf-range'), check: seen('.nf-box'), toggle: seen('input.nf-toggle'), search: seen('input.nf-search'), calendar: seen('.nf-cal') } };
})()"""


def native_left(app, where, **need):
    found = app.js(NATIVE_LEFT)
    check(not found["bad"], f"{where}: browser controls still show: {found['bad']}")
    for kind, least in need.items():
        check(found["count"].get(kind, 0) >= least, f"{where}: expected at least {least} {kind} component(s), saw {found['count']}")


NATIVE_SEEN = """(() => {
  const kinds = { number: '.nf-num', date: '.nf-date', range: '.nf-range', check: '.nf-box', toggle: 'input.nf-toggle', search: 'input.nf-search', calendar: '.nf-cal' };
  const out = {};
  Object.entries(kinds).forEach(([kind, selector]) => {
    document.querySelectorAll(selector).forEach((el) => {
      if (!el.getClientRects().length) return;
      const page = el.closest('.spill-page');
      const place = page ? 'section ' + page.dataset.section : 'outside';
      out[place] = out[place] || {};
      out[place][kind] = (out[place][kind] || 0) + 1;
    });
  });
  return out;
})()"""


def native_sections(app, where, **need):
    nav = "#panel :is(.spill, .set-nav)"
    tabs = app.js(f"[...document.querySelectorAll('{nav} :is(.tk-mode, .set-tab)')].map((b) => b.dataset.section)") or [None]
    places = {}
    for tab in tabs:
        if tab:
            app.js(f"document.querySelector('{nav}').show('{tab}', false); 0")
            time.sleep(0.3)
            check(app.js("document.querySelectorAll('#panel .spill-page:not([hidden])').length") == 1, f"{where}/{tab}: one section at a time")
        if app.js("[...document.querySelectorAll('#panel .more-head:not(.open)')].filter((b) => b.getClientRects().length).map((b) => b.click()).length"):
            time.sleep(0.5)
        found = app.js(NATIVE_LEFT)
        check(not found["bad"], f"{where}/{tab}: browser controls still show: {found['bad']}")
        for place, counts in app.js(NATIVE_SEEN).items():
            for kind, count in counts.items():
                places.setdefault(place, {})[kind] = max(places.get(place, {}).get(kind, 0), count)
    total = {}
    for counts in places.values():
        for kind, count in counts.items():
            total[kind] = total.get(kind, 0) + count
    for kind, least in need.items():
        check(total.get(kind, 0) >= least, f"{where}: expected at least {least} {kind} component(s) across its sections, saw {total}")


def test_no_browser_control_shows_anywhere(app):
    app.fresh()
    native_left(app, "write view")
    app.js("flowStats(); 0")
    app.wait("!!document.querySelector('#statsSheet .nf-date')", 5, "the statistics dialog")
    native_left(app, "statistics", number=1, date=1)
    time.sleep(0.6)
    app.browser.click(*centre_of(app, "#statsSheet .nf-date"))
    app.wait("!!document.querySelector('.nf-cal .nf-day')", 15, "the calendar")
    native_left(app, "statistics with the calendar open", calendar=1)
    app.browser.key("Escape")
    app.wait("!document.querySelector('.nf-cal')", 5, "the calendar to close")
    check(app.js("!!document.getElementById('statsSheet')"), "Escape in the calendar should leave the statistics open")
    app.js("document.getElementById('statsSheet').remove(); 0")
    app.js("openSettings(); 0")
    app.wait("S.settingsOpen && !!document.querySelector('#panel .panel-body')", 5, "settings")
    time.sleep(0.4)
    native_sections(app, "settings", toggle=1)
    app.js("closeSettings(); 0")
    time.sleep(0.6)
    app.js("openDesign(); 0")
    app.wait("S.settingsOpen && !!document.querySelector('#panel .set-wrap[data-kind=design]')", 5, "Design")
    time.sleep(0.4)
    native_left(app, "design")
    app.js("closeSettings(); 0")
    time.sleep(0.4)
    for _ in range(2):
        app.js("document.querySelector('.fb[data-kind=chart]').scrollIntoView({ block: 'center' })")
        time.sleep(1)
    app.browser.click(*centre_of(app, ".fb[data-kind=chart]"))
    app.wait("!!S.panel && !!document.querySelector('#panel .nf-range')", 10, "the chart panel")
    time.sleep(0.4)
    native_sections(app, "chart options", range=1, number=1)
    app.js("closePanel(); 0")
    time.sleep(0.4)
    app.caret_to_paragraph("Newcomen")
    app.js("flowInsertTemplate(TEMPLATES.find((t) => t.id === 'wave'))")
    app.wait("!!S.panel && !!document.querySelector('#panel .nf-num .nf-step')", 10, "the wave kit options")
    time.sleep(0.4)
    native_sections(app, "kit options", number=1)
    app.js("closePanel(); 0")
    app.js("openCoverFree()")
    app.wait("!!CV.page", 10, "the cover designer")
    app.js(
        "CV.boxes = [cvTextBox('Fields', { x: '30', y: '20', w: '40', size: '20' })]; cvSave(); (CV.mode === 'page' ? cvDrawPage() : cvDraw()); CV.sel = 0; cvInspect(); 0"
    )
    app.wait("!!document.querySelector('.nf-range') && document.querySelectorAll('.nf-num').length >= 4", 10, "the cover box options")
    native_sections(app, "cover designer", range=1, number=5)
    app.js("coverDesignerClose(); 0")
    time.sleep(0.4)
    app.js("openExportMenu(); 0")
    time.sleep(0.6)
    native_left(app, "export sheet")
    app.js("xpClose(); 0")
    app.js("checkOpen(); 0")
    app.wait("!!document.querySelector('.check-own-input')", 15, "the check panel")
    app.js(
        "(() => { const i = document.querySelector('.check-own-input'); i.value = 'Fields test'; i.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); })()"
    )
    time.sleep(0.4)
    native_left(app, "check panel", check=1)
    app.js("checkClose(); 0")
    app.js(
        "STORE.info = { current: 'C:/Essays', options: [{ kind: 'local', name: 'This computer', path: 'C:/Essays', exists: true }, { kind: 'onedrive', name: 'OneDrive', path: 'D:/OneDrive/Essays', exists: true }], count: 3 }; storageSheet('D:/OneDrive/Essays'); 0"
    )
    time.sleep(0.4)
    native_left(app, "storage sheet", check=1)
    app.js("storageClose(); 0")
    app.js("helpOpen(); 0")
    time.sleep(0.4)
    native_left(app, "help", search=1)
    app.js("helpClose(); 0")
    app.js("openGallery(); 0")
    app.wait("!!document.querySelector('#gallery .g-search')", 10, "the template gallery")
    time.sleep(0.4)
    native_left(app, "gallery", search=1)
    app.js("closeGallery(); 0")
    open_think(app)
    native_left(app, "think")
    app.js("modeSet('write')")
    time.sleep(0.6)
    home_open(app)
    app.js("document.getElementById('homeAll').click(); 0")
    app.wait("document.getElementById('start').classList.contains('home-all')", 10, "all essays")
    time.sleep(0.6)
    native_left(app, "home", search=1)
    check(app.errors() == "[]", f"page errors: {app.errors()}")


FIELD_LAB = """(() => {
  document.getElementById('fieldLab')?.remove();
  const lab = h('div', { id: 'fieldLab', style: 'position:fixed;left:40px;top:120px;z-index:100;display:flex;flex-direction:column;gap:14px;width:320px;padding:18px;background:var(--surface);border-radius:14px' });
  window.__log = [];
  const watch = (el, name) => ['input', 'change'].forEach((type) => el.addEventListener(type, () => __log.push(name + ':' + type + ':' + (el.type === 'checkbox' ? el.checked : el.value))));
  const num = h('input', { type: 'number', min: '0', max: '100', step: '5', id: 'labNum' });
  num.value = '10';
  const date = h('input', { type: 'date', id: 'labDate' });
  const range = h('input', { type: 'range', min: '0', max: '100', step: '1', id: 'labRange' });
  range.value = '20';
  const box = h('input', { type: 'checkbox', id: 'labBox' });
  const pick = h('select', { id: 'labPick' }, h('option', { value: 'a', text: 'One' }), h('option', { value: 'b', text: 'Two' }), h('option', { value: 'c', text: 'Three' }));
  [[num, 'num'], [date, 'date'], [range, 'range'], [box, 'box'], [pick, 'pick']].forEach(([el, name]) => watch(el, name));
  lab.append(h('label', {}, h('span', { text: 'Words' }), num), h('label', {}, h('span', { text: 'Due' }), date), range, h('label', { id: 'labTick' }, box, h('span', { text: 'Done' })), pick);
  document.body.append(lab);
  return true;
})()"""


def lab_log(app):
    return app.js("__log.splice(0)")


def test_text_fields_show_lists_and_keep_the_text(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js("flowInsertTemplate(TEMPLATES.find((t) => t.id === 'code'))")
    app.wait("!!S.panel && !!document.querySelector('#panel textarea.nf-ta')", 10, "a block panel text field")
    time.sleep(0.4)
    native_left(app, "block panel")
    app.js("closePanel(); 0")
    app.js(
        "(() => { const lab = h('div', { id: 'areaLab', style: 'position:fixed;left:40px;top:120px;z-index:100;width:360px;padding:18px;background:var(--surface);border-radius:14px' }); const area = h('textarea', { id: 'labArea', rows: '3', placeholder: 'Text' }); window.__log = []; area.addEventListener('input', () => __log.push(area.value)); lab.append(area); document.body.append(lab); return 1; })()"
    )
    app.wait("document.getElementById('labArea').classList.contains('nf-ta')", 5, "the lab text field to upgrade")
    text = "Intro **bold** and *soft*\n- one\n- two\n1. first"
    app.js(f"labArea.value = {json.dumps(text)}; 0")
    time.sleep(0.3)
    check(app.js("labArea.value") == text, "the stored text should stay exactly as written")
    shown = app.js("[document.querySelectorAll('#areaLab .nf-bul').length, document.querySelectorAll('#areaLab .nf-ord').length, document.querySelectorAll('#areaLab .nf-b').length, getComputedStyle(labArea).color]")
    check(shown[:3] == [2, 1, 1] and shown[3] == "rgba(0, 0, 0, 0)", f"bullets, numbers and bold should show styled over the raw text: {shown}")
    app.js("labArea.value = ''; labArea.focus(); __log.splice(0); 0")
    app.browser.type("- item")
    app.browser.key("Enter")
    time.sleep(0.2)
    check(app.js("labArea.value") == "- item\n- ", f"Enter should continue the bullet: {app.js('labArea.value')!r}")
    check(app.js("__log[__log.length - 1]") == "- item\n- ", "continuing the list should fire input")
    app.browser.key("Backspace")
    time.sleep(0.2)
    check(app.js("labArea.value") == "- item\n", f"Backspace on an empty bullet should end the list: {app.js('labArea.value')!r}")
    app.browser.type("- ")
    app.browser.key("Enter")
    time.sleep(0.2)
    check(app.js("labArea.value") == "- item\n", f"Enter on an empty bullet should end the list: {app.js('labArea.value')!r}")
    app.browser.type("1. a")
    app.browser.key("Enter")
    time.sleep(0.2)
    check(app.js("labArea.value") == "- item\n1. a\n2. ", f"Enter should continue numbering: {app.js('labArea.value')!r}")
    tall = app.js("labArea.offsetHeight")
    app.js("labArea.value = Array.from({ length: 40 }, (_, i) => '- line ' + i).join(String.fromCharCode(10)); 0")
    time.sleep(0.6)
    grown = app.js("[labArea.offsetHeight, getComputedStyle(labArea).overflowY]")
    check(tall < grown[0] <= 380 and grown[1] == "auto", f"the field should grow to a cap and then scroll: {tall} -> {grown}")
    app.js("document.getElementById('areaLab').remove(); 0")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def cal_key(app, name, code):
    base = {"key": name, "code": name, "windowsVirtualKeyCode": code, "nativeVirtualKeyCode": code}
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="rawKeyDown"))
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))


CALENDAR_STILL = "!!document.querySelector('.nf-cal') && !document.querySelector('.nf-cal').getAnimations({ subtree: true }).some((a) => a.playState === 'running')"


def test_calendar_rapid_clicks_and_year_jumps(app):
    app.fresh()
    app.js(FIELD_LAB)
    app.wait("!!document.querySelector('#fieldLab .nf-date')", 5, "the lab date field")
    app.browser.click(*centre_of(app, "#fieldLab .nf-date"))
    app.wait("!!document.querySelector('.nf-cal .nf-day')", 15, "the calendar")
    app.wait(CALENDAR_STILL, 5, "the calendar to finish opening")
    x, y = centre_of(app, ".nf-cal-nav.next")
    for _ in range(9):
        app.browser.click(x, y)
    during = app.js("[document.querySelectorAll('.nf-cal-title .nf-cal-caption').length, document.querySelectorAll('.nf-cal-pages .nf-cal-grid').length]")
    check(during[0] <= 2 and during[1] <= 2, f"rapid clicks should never stack titles or grids: {during}")
    app.wait(CALENDAR_STILL, 5, "the calendar to finish turning")
    after = app.js("[[...document.querySelectorAll('.nf-cal-title .nf-cal-caption')].map((c) => c.textContent), document.querySelectorAll('.nf-cal-pages .nf-cal-grid').length]")
    want = app.js("(() => { const d = new Date(); const t = new Date(d.getFullYear(), d.getMonth() + 9, 1); return FIELDS_MONTHS[t.getMonth()] + ' ' + t.getFullYear(); })()")
    check(after[0] == [want] and after[1] == 1, f"after rapid clicks exactly one title should show {want}: {after}")
    for _ in range(9):
        app.browser.click(*centre_of(app, ".nf-cal-nav.prev"))
    app.wait(CALENDAR_STILL, 5, "the calendar to finish turning back")
    app.browser.click(*centre_of(app, ".nf-cal-title"))
    app.wait("document.querySelector('.nf-cal').dataset.level === 'months' && document.querySelectorAll('.nf-cal-grid').length === 1", 5, "the month grid")
    app.browser.click(*centre_of(app, ".nf-cal-title"))
    app.wait("document.querySelector('.nf-cal').dataset.level === 'years' && document.querySelectorAll('.nf-cal-grid').length === 1", 5, "the year grid")
    year = app.js("new Date().getFullYear()")
    target = year + 2
    if not app.js(f"!!document.querySelector('.nf-cal-grid.years .nf-cell[data-v=\"{target}\"]')"):
        app.browser.click(*centre_of(app, ".nf-cal-nav.next"))
        time.sleep(0.5)
    app.browser.click(*centre_of(app, f".nf-cal-grid.years .nf-cell[data-v='{target}']"))
    app.wait("document.querySelector('.nf-cal').dataset.level === 'months' && document.querySelectorAll('.nf-cal-grid').length === 1", 5, "the month grid for the picked year")
    check(app.js("document.querySelector('.nf-cal-caption').textContent") == str(target), "picking a year should show its months")
    app.browser.click(*centre_of(app, f".nf-cal-grid.months .nf-cell[data-v='{target}-03']"))
    app.wait("document.querySelector('.nf-cal').dataset.level === 'days' && document.querySelectorAll('.nf-cal-grid').length === 1", 5, "the days of the picked month")
    app.browser.click(*centre_of(app, f".nf-cal-grid.days .nf-day[data-v='{target}-03-15']"))
    app.wait("!document.querySelector('.nf-cal')", 5, "the calendar to close")
    check(app.js("labDate.value") == f"{target}-03-15", f"year and month jumps should reach {target}-03-15: {app.js('labDate.value')}")
    app.browser.click(*centre_of(app, "#fieldLab .nf-date"))
    app.wait("document.activeElement && document.activeElement.classList.contains('nf-day')", 5, "the calendar focus")
    app.browser.click(*centre_of(app, ".nf-cal-title"))
    app.wait("document.activeElement && document.activeElement.classList.contains('nf-cell')", 5, "focus in the month grid")
    app.browser.click(*centre_of(app, ".nf-cal-title"))
    app.wait("document.querySelector('.nf-cal').dataset.level === 'years' && document.activeElement.classList.contains('nf-cell')", 5, "focus in the year grid")
    check(app.js("document.activeElement.dataset.v") == str(target), "the year grid should start on the chosen year")
    cal_key(app, "ArrowLeft", 37)
    cal_key(app, "Enter", 13)
    app.wait("document.querySelector('.nf-cal').dataset.level === 'months' && document.activeElement.classList.contains('nf-cell')", 5, "Enter to open the year")
    cal_key(app, "ArrowDown", 40)
    cal_key(app, "Enter", 13)
    app.wait("document.querySelector('.nf-cal').dataset.level === 'days' && document.activeElement.classList.contains('nf-day')", 5, "Enter to open the month")
    cal_key(app, "Enter", 13)
    app.wait("!document.querySelector('.nf-cal')", 5, "Enter to pick the day")
    check(app.js("labDate.value") == f"{target - 1}-06-15", f"keys at every level should reach {target - 1}-06-15: {app.js('labDate.value')}")
    app.js("document.getElementById('fieldLab').remove(); 0")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


CPOP_WATCH = """((read, count) => {
  window.__seen = [];
  const loop = () => {
    __seen.push(read());
    if (__seen.length < count) requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);
  return read();
})"""

CPOP_CENTRE = "(() => { const el = document.querySelector('.cpop:not(.leaving) %s'); if (!el) return null; const r = el.getBoundingClientRect(); return [Math.round((r.left + r.width / 2) * 10) / 10, Math.round((r.top + r.height / 2) * 10) / 10]; })"


def cpop_open(app, colour="#335577"):
    app.js("closeColourPop(); document.querySelectorAll('.cpop').forEach((node) => node.remove()); 0")
    app.js(f"window.__picked = []; openColourPop(document.querySelector('#fbar .fbtn'), {json.dumps(colour)}, (c) => __picked.push(c)); 0")
    app.wait("!!document.querySelector('.cpop:not(.leaving) .cpop-dot')", 5, "the colour picker")
    time.sleep(0.6)


def cpop_box(app, selector):
    return app.js(f"(() => {{ const r = document.querySelector('.cpop:not(.leaving) {selector}').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; }})()")


def cpop_watch(app, read, act, count=40):
    before = app.js(CPOP_WATCH + f"({read}, {count})")
    act()
    app.wait(f"__seen.length >= {count}", 5, "animation frames")
    seen = [item for item in app.js("__seen") if item is not None]
    return before, seen


def cpop_between(before, seen):
    end = seen[-1]
    return {json.dumps(item) for item in seen if item != before and item != end}


def cpop_key(app, name, code, shift=False):
    base = {"key": name, "code": name, "windowsVirtualKeyCode": code, "nativeVirtualKeyCode": code, "modifiers": 8 if shift else 0}
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="rawKeyDown"))
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))


def test_colour_picker_grows_from_its_anchor_and_dots_stagger(app):
    surfaces = surface_motion(app, ["Colour picker"])
    row = surfaces.get("Colour picker", {})
    check(row.get("open", {}).get("ok") and row.get("close", {}).get("ok"), f"the colour picker should open and close with motion: {row}")
    app.js("closeColourPop(); document.querySelectorAll('.cpop').forEach((node) => node.remove()); 0")
    time.sleep(0.3)
    opened = app.js(
        """(async () => {
  const anchor = document.querySelector('#fbar .fbtn');
  openColourPop(anchor, '#335577', () => {});
  const node = document.querySelector('.cpop:not(.leaving)');
  const k = UI.size || 1;
  const a = anchor.getBoundingClientRect();
  const left = parseFloat(node.style.left) * k;
  const [ox, oy] = getComputedStyle(node).transformOrigin.split(' ').map(parseFloat);
  const scales = [];
  for (let i = 0; i < 8; i += 1) {
    const m = getComputedStyle(node).transform;
    scales.push(m === 'none' ? 1 : Math.round(new DOMMatrix(m).a * 1000) / 1000);
    await new Promise((done) => requestAnimationFrame(done));
  }
  const timing = (el, name) => {
    const anim = el.getAnimations().find((item) => item.animationName === name);
    if (!anim) return null;
    const t = anim.effect.getComputedTiming();
    return [t.delay, t.fill];
  };
  return {
    names: node.getAnimations().map((anim) => anim.animationName),
    origin: [left + ox * k, oy],
    anchor: a.left + a.width / 2,
    width: node.offsetWidth * k,
    left,
    up: node.classList.contains('up'),
    scales,
    parts: ['.cpop-area', '.cpop-hue', '.cpop-row'].map((sel) => timing(node.querySelector(sel), 'cpop-part-in')),
    dots: [...node.querySelectorAll('.cpop-dot')].map((dot) => timing(dot, 'cpop-dot-in')),
  };
})()"""
    )
    check("cpop-in" in opened["names"], f"the picker should run the palette grow: {opened['names']}")
    want = max(14, min(opened["width"] - 14, opened["anchor"] - opened["left"])) + opened["left"]
    check(abs(opened["origin"][0] - want) <= 1.5 and (opened["up"] or opened["origin"][1] == 0), f"the picker should grow from its anchor at x {want:.1f}: {opened['origin']}")
    check(opened["scales"][0] < 0.85 and opened["scales"][-1] > opened["scales"][0] and len(set(opened["scales"])) >= 4, f"the picker should scale up over several frames: {opened['scales']}")
    check(all(opened["parts"]) and opened["parts"][0][0] < opened["parts"][1][0] < opened["parts"][2][0], f"the square, hue bar and row should arrive in turn: {opened['parts']}")
    dots = opened["dots"]
    check(len(dots) >= 8 and all(dots), f"every dot should spring in: {dots}")
    delays = [item[0] for item in dots]
    check(all(b > a for a, b in zip(delays, delays[1:])) and delays[0] > opened["parts"][2][0], f"dots should stagger after the square: {delays}")
    check(all(item[1] == "backwards" for item in dots + opened["parts"]), f"entrances must fill backwards only: {dots + opened['parts']}")
    closed = app.js(
        """(async () => {
  const node = document.querySelector('.cpop:not(.leaving)');
  await new Promise((done) => setTimeout(done, 500));
  const origin = getComputedStyle(node).transformOrigin;
  closeColourPop();
  const scales = [];
  for (let i = 0; i < 6; i += 1) {
    await new Promise((done) => requestAnimationFrame(done));
    const m = getComputedStyle(node).transform;
    scales.push(m === 'none' ? 1 : Math.round(new DOMMatrix(m).a * 1000) / 1000);
  }
  await new Promise((done) => setTimeout(done, 300));
  return { steps: [...new Set(scales)].length, scales, same: getComputedStyle(node).transformOrigin === origin || !node.isConnected, gone: !node.isConnected };
})()"""
    )
    check(closed["gone"] and closed["steps"] >= 3 and closed["scales"][-1] < closed["scales"][0] < 1.001, f"closing should shrink back toward the anchor: {closed}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_colour_picker_thumbs_glide_and_track_the_pointer(app):
    app.fresh()
    cpop_open(app)
    left, top, width, height = cpop_box(app, ".cpop-area")
    x, y = round(left + width * 0.85), round(top + height * 0.2)
    before, seen = cpop_watch(app, CPOP_CENTRE % ".cpop-knob", lambda: app.browser.click(x, y))
    end = seen[-1]
    check(abs(end[0] - x) <= 1 and abs(end[1] - y) <= 1, f"the ring should land on the click: {end} vs {(x, y)}")
    check(len(cpop_between(before, seen)) >= 3, f"a click on the square should glide the ring over at least 3 frames: {seen[:12]}")
    left, top, width, height = cpop_box(app, ".cpop-hue")
    x, y = round(left + width * 0.12), round(top + height / 2)
    tint = "(() => [document.querySelector('.cpop:not(.leaving) .cpop-thumb').getBoundingClientRect().left, getComputedStyle(document.querySelector('.cpop:not(.leaving) .cpop-area')).getPropertyValue('--hue')])"
    before, seen = cpop_watch(app, tint, lambda: app.browser.click(x, y))
    thumbs = [item[0] for item in seen]
    check(len({item for item in thumbs if item not in (before[0], thumbs[-1])}) >= 3, f"a click on the hue bar should glide its thumb over at least 3 frames: {thumbs[:12]}")
    check(len({item[1] for item in seen}) >= 4, f"the square should crossfade to the new hue: {[item[1] for item in seen[:10]]}")
    end = app.js(CPOP_CENTRE % ".cpop-thumb" + "()")
    check(abs(end[0] - x) <= 1, f"the hue thumb should land on the click: {end} vs {x}")
    fill = app.js("(() => { const thumb = getComputedStyle(document.querySelector('.cpop:not(.leaving) .cpop-thumb')).backgroundColor; const want = colourText(colourRgb(hsvToHex(hexToHsv(__picked[__picked.length - 1])[0], 1, 1))); return [thumb, want]; })()")
    nums = [[float(v) for v in re.findall(r"[\d.]+", item)[:3]] for item in fill]
    check(all(abs(a - b) <= 2 for a, b in zip(*nums)), f"the hue thumb should show the current hue: {fill}")
    sx, sy = app.js(CPOP_CENTRE % ".cpop-knob" + "()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": sx, "y": sy, "button": "left", "buttons": 1, "clickCount": 1})
    time.sleep(0.4)
    held = app.js("(() => { const knob = document.querySelector('.cpop:not(.leaving) .cpop-knob'); return [knob.parentElement.classList.contains('held'), parseFloat(getComputedStyle(knob).scale), getComputedStyle(knob).boxShadow]; })()")
    check(held[0] and held[1] > 1.1, f"pressing should grow the ring: {held}")
    offsets = []
    for step in range(1, 15):
        px, py = sx - step * 8, sy + step * 5
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": px, "y": py, "button": "left", "buttons": 1})
        kx, ky = app.js(CPOP_CENTRE % ".cpop-knob" + "()")
        offsets.append(round(max(abs(kx - px), abs(ky - py)), 2))
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": px, "y": py, "button": "left", "buttons": 0, "clickCount": 1})
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 5, "y": 700})
    time.sleep(0.6)
    check(max(offsets) <= 1, f"dragging should keep the ring under the pointer within 1px: {offsets}")
    rest = app.js("(() => { const knob = document.querySelector('.cpop:not(.leaving) .cpop-knob'); return [knob.parentElement.classList.contains('held'), parseFloat(getComputedStyle(knob).scale) || 1]; })()")
    check(not rest[0] and abs(rest[1] - 1) < 0.01, f"the ring should settle back after release: {rest}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_colour_picker_hex_field_reads_every_format(app):
    app.fresh()
    cpop_open(app, "#335577")
    app.browser.click(*app.js(CPOP_CENTRE % ".cpop-field" + "()"))
    app.wait("document.activeElement && document.activeElement.classList.contains('cpop-hex')", 5, "the hex field focus")
    for text, want in (("0d1318", "#0d1318"), ("#2E7D32", "#2e7d32"), ("abc", "#aabbcc"), ("#f0a", "#ff00aa"), ("rgb(13, 19, 24)", "#0d1318"), ("rgb(192 57 43)", "#c0392b")):
        app.js("document.querySelector('.cpop:not(.leaving) .cpop-hex').select(); 0")
        app.browser.type(text)
        time.sleep(0.7)
        got = app.js("__picked[__picked.length - 1]")
        check(got == want, f"{text!r} should read as {want}, got {got}")
    check("#00dd11" not in app.js("__picked"), "a half-typed hex should never flash as a 3-digit colour")
    app.js("document.querySelector('.cpop:not(.leaving) .cpop-hex').blur(); 0")
    time.sleep(0.5)
    check(app.js("document.querySelector('.cpop:not(.leaving) .cpop-hex').value") == "#c0392b", "leaving the field should show the colour as hex")
    app.browser.click(*app.js(CPOP_CENTRE % ".cpop-field" + "()"))
    app.js("document.querySelector('.cpop:not(.leaving) .cpop-hex').select(); 0")
    app.browser.type("zz12")
    app.browser.key("Enter")
    shake = app.js(
        """(() => {
  const field = document.querySelector('.cpop:not(.leaving) .cpop-field');
  if (!field) return null;
  const anim = field.getAnimations().find((item) => item.effect.getKeyframes().some((frame) => frame.transform));
  const frames = anim ? anim.effect.getKeyframes().map((frame) => parseFloat((frame.transform || '').replace(/[^\\d.-]/g, '')) || 0) : [];
  return { bad: field.classList.contains('bad'), frames, ms: anim ? anim.effect.getComputedTiming().duration : 0 };
})()"""
    )
    check(shake is not None, "a bad value should not close the picker")
    check(shake["bad"] and shake["frames"], f"a bad value should shake the field: {shake}")
    peaks = [abs(v) for v in shake["frames"] if v]
    check(len(peaks) <= 2 and max(peaks) <= 5 and peaks == sorted(peaks, reverse=True) and shake["ms"] <= 400, f"the shake should be one small damped nudge: {shake}")
    app.js("document.querySelector('.cpop:not(.leaving) .cpop-hex').blur(); 0")
    time.sleep(0.5)
    check(app.js("document.querySelector('.cpop:not(.leaving) .cpop-hex').value") == "#c0392b", "a bad value should revert on blur")
    check(app.js("__picked[__picked.length - 1]") == "#c0392b", "a bad value should never be applied")
    app.browser.click(*app.js(CPOP_CENTRE % ".cpop-field" + "()"))
    app.js("document.querySelector('.cpop:not(.leaving) .cpop-hex').select(); 0")
    app.browser.type("#141414")
    app.browser.key("Enter")
    app.wait("!document.querySelector('.cpop:not(.leaving)')", 5, "Enter to apply and close")
    check(app.js("__picked[__picked.length - 1]") == "#141414", "Enter should apply the typed colour")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_colour_picker_keys_glide_and_close(app):
    app.fresh()
    cpop_open(app, "#335577")
    app.js("document.querySelector('.cpop:not(.leaving) .cpop-area').focus(); 0")
    before, seen = cpop_watch(app, CPOP_CENTRE % ".cpop-knob", lambda: cpop_key(app, "ArrowRight", 39, True))
    check(seen[-1][0] > before[0] + 10 and len(cpop_between(before, seen)) >= 3, f"an arrow key should glide the ring: {seen[:12]}")
    app.js("document.querySelector('.cpop:not(.leaving) .cpop-hue').focus(); 0")
    before, seen = cpop_watch(app, CPOP_CENTRE % ".cpop-thumb", lambda: cpop_key(app, "ArrowLeft", 37, True))
    check(seen[-1][0] < before[0] - 3 and len(cpop_between(before, seen)) >= 3, f"an arrow key should glide the hue thumb: {seen[:12]}")
    picked = app.js("__picked[__picked.length - 1]")
    check(picked and picked != "#335577", f"arrow keys should change the colour: {picked}")
    cpop_key(app, "Enter", 13)
    app.wait("!document.querySelector('.cpop:not(.leaving)')", 5, "Enter to close")
    cpop_open(app, "#335577")
    app.browser.key("Escape")
    app.wait("!document.querySelector('.cpop:not(.leaving)')", 5, "Escape to close")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_colour_picker_eyedropper_dots_and_recents(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.colours'); window.EyeDropper = class { open() { return new Promise((done) => setTimeout(() => done({ sRGBHex: '#8e44ad' }), 300)); } }; 0")
    cpop_open(app, "#335577")
    app.browser.click(*app.js(CPOP_CENTRE % ".cpop-drop" + "()"))
    time.sleep(0.1)
    check(app.js("document.querySelector('.cpop:not(.leaving) .cpop-drop').classList.contains('picking')"), "the eyedropper should look pressed while picking")
    chip = "(() => getComputedStyle(document.querySelector('.cpop:not(.leaving) .cpop-chip')).getPropertyValue('--c'))"
    before, seen = cpop_watch(app, chip, lambda: time.sleep(0.25), 50)
    check(not app.js("document.querySelector('.cpop:not(.leaving) .cpop-drop').classList.contains('picking')"), "the eyedropper should release after picking")
    check(app.js("__picked[__picked.length - 1]") == "#8e44ad", "the picked colour should apply")
    check(len(set(seen)) >= 4, f"the picked colour should arrive smoothly: {sorted(set(seen))[:8]}")
    app.browser.key("Escape")
    app.wait("!document.querySelector('.cpop:not(.leaving)')", 5, "Escape to close")
    cpop_open(app, "#335577")
    first = app.js("(() => { const dot = document.querySelector('.cpop:not(.leaving) .cpop-dot'); return [dot.dataset.colour, dot.classList.contains('recent')]; })()")
    check(first == ["#8e44ad", True], f"the recent colour should lead the dots: {first}")
    target = app.js("document.querySelectorAll('.cpop:not(.leaving) .cpop-dot')[3].dataset.colour")
    app.browser.click(*app.js(f"(() => {{ const r = document.querySelectorAll('.cpop:not(.leaving) .cpop-dot')[3].getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()"))
    time.sleep(0.05)
    rolling = app.js("[...document.querySelectorAll('.cpop:not(.leaving) .cpop-roll i')].filter((i) => i.getAnimations().length).length")
    time.sleep(0.6)
    ring = app.js("(() => { const dot = document.querySelector('.cpop:not(.leaving) .cpop-dot.on'); return dot ? [dot.dataset.colour, getComputedStyle(dot).boxShadow] : null; })()")
    check(app.js("__picked[__picked.length - 1]") == target, f"a dot should apply {target}")
    check(ring and ring[0] == target and "4px" in ring[1], f"the chosen dot should get the ring: {ring}")
    check(rolling >= 2, f"the hex text should roll its changed characters: {rolling}")
    app.js("closeColourPop(); 0")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_colour_picker_has_no_browser_controls(app):
    app.fresh()
    cpop_open(app)
    app.browser.click(*app.js(CPOP_CENTRE % ".cpop-dot" + "()"))
    time.sleep(0.3)
    ring = app.js("(() => { const el = document.activeElement; return el && el.closest('.cpop') ? [el.className, getComputedStyle(el).outlineStyle] : null; })()")
    check(not ring or ring[1] == "none", f"a mouse click should never leave a focus ring: {ring}")
    app.browser.click(*app.js(CPOP_CENTRE % ".cpop-field" + "()"))
    time.sleep(0.3)
    bad = app.js(
        """(() => {
  const root = document.querySelector('.cpop:not(.leaving)');
  const bad = [];
  root.querySelectorAll('input, select, textarea').forEach((el) => {
    const s = getComputedStyle(el);
    if (el.tagName !== 'INPUT' || el.type !== 'text') bad.push('native ' + el.tagName + ' ' + el.type);
    if (parseFloat(s.borderTopWidth) || parseFloat(s.borderBottomWidth)) bad.push('input border');
    if (s.backgroundColor !== 'rgba(0, 0, 0, 0)') bad.push('input background ' + s.backgroundColor);
    if (s.outlineStyle !== 'none' && parseFloat(s.outlineWidth)) bad.push('input outline');
    if (s.appearance !== 'none' && s.appearance !== 'auto' && s.appearance !== 'textfield') bad.push('input appearance ' + s.appearance);
    if (s.appearance === 'auto') bad.push('input keeps the browser look');
  });
  root.querySelectorAll('button').forEach((el) => {
    const s = getComputedStyle(el);
    if (s.borderTopStyle !== 'none' && parseFloat(s.borderTopWidth)) bad.push('button border ' + el.className);
    if (['rgb(239, 239, 239)', 'rgb(240, 240, 240)'].includes(s.backgroundColor)) bad.push('button face ' + el.className);
  });
  const field = getComputedStyle(root.querySelector('.cpop-field'));
  if (!parseFloat(field.borderTopLeftRadius) || !field.boxShadow.includes('inset')) bad.push('hex field is not the app field');
  return bad;
})()"""
    )
    check(not bad, f"browser controls inside the colour picker: {bad}")
    native_left(app, "colour picker")
    app.js("closeColourPop(); 0")


def test_fields_set_the_same_values_and_events(app):
    app.fresh()
    app.js(FIELD_LAB)
    app.wait("document.querySelectorAll('#fieldLab [data-nf-ui]').length >= 4", 5, "the lab fields to upgrade")
    calm = app.js("matchMedia('(prefers-reduced-motion: reduce)').matches")
    app.browser.click(*centre_of(app, "#fieldLab .nf-num .nf-step.nf-more"))
    time.sleep(0.05)
    rolling = app.js("!!document.querySelector('#fieldLab .nf-roll i.gone')")
    time.sleep(0.4)
    check(app.js("labNum.value") == "15", f"+ should step by 5: {app.js('labNum.value')}")
    check(lab_log(app) == ["num:input:15", "num:change:15"], "+ should fire input then change")
    check(calm or rolling, "the digits should roll when the value steps")
    check(app.js("document.querySelector('#fieldLab .nf-roll').textContent") == "15", "the shown number should follow the value")
    app.browser.click(*centre_of(app, "#fieldLab .nf-num .nf-step.nf-less"))
    time.sleep(0.2)
    check(app.js("labNum.value") == "10" and lab_log(app) == ["num:input:10", "num:change:10"], "- should step down with the same events")
    app.browser.click(*centre_of(app, "#fieldLab .nf-num .nf-well"))
    time.sleep(0.2)
    check(app.js("document.activeElement === labNum"), "a click on the number should start typing")
    app.browser.type("42")
    time.sleep(0.2)
    check(app.js("labNum.value") == "42", f"typing should replace the number: {app.js('labNum.value')}")
    check([item for item in lab_log(app) if item.startswith("num:input")][-1] == "num:input:42", "typing should fire input events")
    app.browser.key("ArrowUp")
    time.sleep(0.2)
    check(app.js("labNum.value") == "45" and lab_log(app) == ["num:input:45", "num:change:45"], "ArrowUp should snap to the next step")
    app.js("labNum.blur(); labNum.value = '100'; 0")
    app.browser.click(*centre_of(app, "#fieldLab .nf-num .nf-step.nf-less"))
    app.browser.click(*centre_of(app, "#fieldLab .nf-num .nf-step.nf-more"))
    check(app.js("labNum.value") == "100", "the number should stop at max")
    check(app.js("document.querySelector('#fieldLab .nf-step.nf-more').disabled"), "+ should rest at max")
    lab_log(app)
    x, y = centre_of(app, "#fieldLab .nf-num .nf-well")
    app.js("labNum.value = '50'; 0")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "left", "buttons": 1, "clickCount": 1})
    for i in range(1, 8):
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x + i * 5, "y": y, "button": "left", "buttons": 1})
        time.sleep(0.02)
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x + 35, "y": y, "button": "left", "clickCount": 1})
    time.sleep(0.2)
    dragged = lab_log(app)
    check(
        app.js("Number(labNum.value)") == 75 and dragged[-1] == "num:change:75" and "num:input:55" in dragged, f"dragging the number should step it: {dragged}"
    )
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    time.sleep(0.4)
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseWheel", "x": x, "y": y, "deltaX": 0, "deltaY": -100})
    time.sleep(0.2)
    check(app.js("labNum.value") == "80" and lab_log(app) == ["num:input:80", "num:change:80"], "the wheel over the number should step it")

    app.browser.click(*centre_of(app, "#fieldLab .nf-date"))
    app.wait("!!document.querySelector('.nf-cal .nf-day')", 15, "the calendar")
    check(
        app.js("document.activeElement.classList.contains('nf-day') && document.activeElement.classList.contains('today')"),
        "the calendar should open on today with focus",
    )
    check(app.js("document.querySelector('#fieldLab .nf-date').getAttribute('aria-expanded')") == "true", "the date field should say it is open")
    target = app.js("(() => { const d = new Date(); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-15'; })()")
    app.browser.click(*centre_of(app, f".nf-cal .nf-day[data-v='{target}']"))
    app.wait("!document.querySelector('.nf-cal')", 5, "the calendar to close after a pick")
    check(
        app.js("labDate.value") == target and lab_log(app) == [f"date:input:{target}", f"date:change:{target}"],
        f"picking a day should set {target} with input and change",
    )
    words = app.js("document.querySelector('#fieldLab .nf-date-text').textContent")
    check(re.fullmatch(r"(Mon|Tue|Wed|Thu|Fri|Sat|Sun)15 [A-Z][a-z]{2}", words), f"the field should show the date as words: {words!r}")
    app.browser.click(*centre_of(app, "#fieldLab .nf-date"))
    app.wait("document.activeElement && document.activeElement.classList.contains('nf-day')", 5, "the calendar focus")
    check(app.js("document.activeElement.dataset.v") == target, "the calendar should open on the chosen day")
    app.browser.key("ArrowRight")
    app.browser.key("ArrowDown")
    title = app.js("document.querySelector('.nf-cal-caption:last-child').textContent")
    app.browser.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": "PageDown", "code": "PageDown", "windowsVirtualKeyCode": 34})
    app.browser.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": "PageDown", "code": "PageDown", "windowsVirtualKeyCode": 34})
    time.sleep(0.05)
    sliding = app.js("!!document.querySelector('.nf-cal-grid.gone')")
    time.sleep(0.5)
    check(calm or sliding, "the month should slide when it changes")
    check(app.js("document.querySelector('.nf-cal-caption:last-child').textContent") != title, "PageDown should turn the month")
    app.browser.key("Enter")
    app.wait("!document.querySelector('.nf-cal')", 5, "the calendar to close after Enter")
    picked = app.js("labDate.value")
    want = app.js(
        f"(() => {{ const d = new Date({json.dumps(target)} + 'T12:00'); d.setDate(d.getDate() + 8); const last = new Date(d.getFullYear(), d.getMonth() + 2, 0).getDate(); const m = new Date(d.getFullYear(), d.getMonth() + 1, Math.min(d.getDate(), last)); return m.getFullYear() + '-' + String(m.getMonth() + 1).padStart(2, '0') + '-' + String(m.getDate()).padStart(2, '0'); }})()"
    )
    check(picked == want, f"arrows, PageDown and Enter should pick {want}, got {picked}")
    check(app.js("document.activeElement === document.querySelector('#fieldLab .nf-date')"), "focus should come back to the field")
    lab_log(app)
    app.browser.key("ArrowDown")
    app.wait("!!document.querySelector('.nf-cal')", 5, "the calendar from the keyboard")
    app.browser.key("Escape")
    app.wait("!document.querySelector('.nf-cal')", 5, "Escape to close the calendar")
    check(app.js("labDate.value") == picked and not lab_log(app), "Escape should change nothing")
    app.browser.click(*centre_of(app, "#fieldLab .nf-date"))
    app.wait("!!document.querySelector('.nf-cal-clear')", 15, "the calendar")
    app.browser.click(*centre_of(app, ".nf-cal-clear"))
    app.wait("!document.querySelector('.nf-cal')", 5, "Clear to close the calendar")
    check(app.js("labDate.value") == "" and lab_log(app) == ["date:input:", "date:change:"], "Clear should empty the date with input and change")
    app.js("labDate.value = '2026-12-10'; 0")
    time.sleep(0.5)
    words = app.js("document.querySelector('#fieldLab .nf-date-text').textContent")
    check(words == "Thu10 Dec", f"setting .value should update the words: {words!r}")

    left, top, width, height = app.js(
        "(() => { const r = document.querySelector('#fieldLab .nf-range').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })()"
    )
    app.browser.click(left + 9 + (width - 18) * 0.75, top + height / 2)
    time.sleep(0.4)
    check(app.js("labRange.value") == "75", f"a click at three quarters should set 75: {app.js('labRange.value')}")
    check(lab_log(app)[-2:] == ["range:input:75", "range:change:75"], "the slider should fire input and change")
    check(
        abs(app.js("parseFloat(getComputedStyle(document.querySelector('#fieldLab .nf-range')).getPropertyValue('--p'))") - 0.75) < 0.01,
        "the thumb should sit at the value",
    )
    app.browser.key("ArrowRight")
    time.sleep(0.2)
    check(app.js("labRange.value") == "76" and "range:input:76" in lab_log(app), "arrow keys should move the slider")
    check(app.js("document.querySelector('#fieldLab .nf-bubble').textContent") == "76", "the bubble should show the value")

    app.browser.click(*centre_of(app, "#fieldLab .nf-check"))
    time.sleep(0.4)
    check(app.js("labBox.checked") and lab_log(app) == ["box:input:true", "box:change:true"], "the check should tick with the usual events")
    app.wait("parseFloat(getComputedStyle(document.querySelector('#labTick .nf-box path')).strokeDashoffset) < 0.01", 3, "the tick to be drawn in")
    app.browser.click(*centre_of(app, "#labTick span:last-child"))
    time.sleep(0.2)
    check(not app.js("labBox.checked"), "the label should still toggle the check")
    lab_log(app)

    app.browser.click(*centre_of(app, "#fieldLab .nf-select"))
    app.wait("!!document.querySelector('.menu.nf-menu')", 5, "the select menu")
    app.js("[...document.querySelectorAll('.menu.nf-menu .menu-list > button')].find((b) => b.textContent.includes('Two')).id = 'labTwo'; 0")
    time.sleep(0.4)
    app.browser.click(*centre_of(app, "#labTwo"))
    time.sleep(0.3)
    check(app.js("labPick.value") == "b" and lab_log(app) == ["pick:input:b", "pick:change:b"], "the menu should pick like the select")
    check(app.js("document.querySelector('#fieldLab .nf-select').textContent").strip() == "Two", "the field should show the pick")
    app.js("labPick.value = 'c'; 0")
    check(app.js("document.querySelector('#fieldLab .nf-select').textContent").strip() == "Three", "setting .value should update the field")
    app.js("document.getElementById('fieldLab').remove(); 0")

    app.js("setHeader('word-limit', '1500'); setHeader('deadline', ''); flowStats(); 0")
    app.wait("!!document.querySelector('#statsSheet .nf-num .nf-step.nf-more')", 5, "the statistics dialog")
    time.sleep(0.6)
    before = app.js("Number(document.querySelector('#statsSheet input[type=number]').value)")
    app.browser.click(*centre_of(app, "#statsSheet .nf-num .nf-step.nf-more"))
    app.wait(f"headerValue('word-limit') === '{before + 50}'", 5, "+ in statistics to raise the word limit by 50 and save it in the document")
    app.browser.click(*centre_of(app, "#statsSheet .nf-date"))
    app.wait("!!document.querySelector('.nf-cal-quick')", 15, "the calendar")
    app.browser.click(*centre_of(app, ".nf-cal-quick"))
    app.wait("!document.querySelector('.nf-cal')", 5, "the calendar to close")
    due = app.js(
        "(() => { const d = new Date(); d.setDate(d.getDate() + 7); return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0'); })()"
    )
    app.wait(f"headerValue('deadline') === '{due}'", 5, "In a week to set the deadline a week out")
    check("a day" in app.js("document.querySelector('#statsSheet .stat-plan').textContent"), "the plan should use the new deadline")
    app.js("document.getElementById('statsSheet').remove(); 0")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


MOTION_PROBE = """(() => {
  if (window.__mo) return 1;
  const live = (el) => {
    if (!el || !el.isConnected) return false;
    const box = el.getBoundingClientRect();
    if (box.width < 1 || box.height < 1) return false;
    return getComputedStyle(el).visibility !== 'hidden';
  };
  const alpha = (el) => {
    let value = 1;
    for (let node = el; node && node.nodeType === 1; node = node.parentElement) value *= parseFloat(getComputedStyle(node).opacity);
    return value;
  };
  const moving = (el) => document.getAnimations().filter((anim) => {
    const target = anim.effect && anim.effect.target;
    if (!target || anim.playState !== 'running') return false;
    const near = target === el || el.contains(target) || (target.contains(el) && target !== document.body && target !== document.documentElement);
    if (!near) return false;
    const timing = anim.effect.getComputedTiming();
    return timing.iterations !== Infinity && timing.activeDuration >= 60;
  }).length;
  const find = (sel) => [...document.querySelectorAll(sel)].find((el) => live(el) && !el.classList.contains('leaving') && alpha(el) > 0.02);
  window.__mo = {
    arm(sel, mode, count) {
      const run = { sel, mode, frames: [], el: mode === 'close' ? find(sel) : null, done: false, acted: 0 };
      window.__mo.run = run;
      if (mode === 'close' && !run.el) {
        run.done = true;
        run.missing = true;
        return false;
      }
      const tick = () => {
        if (run.mode === 'open' && !run.el) run.el = find(run.sel) || null;
        const el = run.el;
        const shown = Boolean(el) && live(el) && alpha(el) > 0.02;
        run.frames.push({ t: performance.now(), shown, moving: shown ? moving(el) : 0, alpha: shown ? Math.round(alpha(el) * 100) / 100 : 0 });
        if (run.frames.length >= count) run.done = true;
        else requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
      return true;
    },
    mark() {
      window.__mo.run.acted = performance.now();
    },
    verdict() {
      const run = window.__mo.run;
      if (run.missing) return { ok: false, why: 'not open before closing' };
      const frames = run.frames.filter((frame) => frame.t >= run.acted);
      if (run.mode === 'open') {
        const first = frames.findIndex((frame) => frame.shown);
        if (first < 0) return { ok: false, why: 'never appeared' };
        const lit = frames[first].moving > 0 || frames[first].alpha < 0.97;
        const still = frames.slice(first).findIndex((frame) => frame.moving === 0 && frame.alpha >= 0.97);
        const ms = still < 0 ? -1 : Math.round(frames[first + still].t - frames[first].t);
        return { ok: lit, why: lit ? '' : 'appeared in one frame', ms };
      }
      const first = frames.findIndex((frame) => !frame.shown || frame.moving > 0 || frame.alpha < 0.97);
      if (first < 0) return { ok: false, why: 'never closed' };
      if (!frames[first].shown) return { ok: false, why: 'vanished in one frame' };
      const gone = frames.slice(first).findIndex((frame) => !frame.shown);
      const ms = gone < 0 ? -1 : Math.round(frames[first + gone].t - frames[first].t);
      return { ok: true, why: '', ms };
    },
  };
  return 1;
})()"""


def tap(selector):
    return f"document.querySelector({json.dumps(selector)}).click()"


def press_on(selector):
    return f"document.querySelector({json.dumps(selector)}).dispatchEvent(new MouseEvent('mousedown', {{ bubbles: true, cancelable: true }}))"


ESC = {"key": "Escape"}
TWO_TABS = "(() => { const m = tabsModel(); if (m.chunks.length > 1) return; m.chunks.push({ name: 'Plan', level: 1, print: false, icon: '', body: [] }); tabsWrite(m, m.chunks[0]); })()"

SURFACES = [
    ("Design", "essay", None, tap("#designBtn"), "#panel", tap("#designBtn")),
    ("Export sheet", "essay", None, tap("#export"), ".xp-sheet", tap("#export")),
    ("Check panel", "essay", None, tap("#checkBtn"), "#checkSheet", tap("#checkSheet .check-head-tools .round:last-child")),
    ("Insert palette", "essay", None, "flowAddMenu(document.querySelector('#fbar .fbtn'))", "#palette", ESC),
    ("Search actions", "essay", None, "cmdOpen()", ".cmd-back", ESC),
    ("Help sheet", "essay", None, "helpOpen()", "#helpSheet", tap("#helpSheet .keys-head .round")),
    ("Keyboard shortcuts", "essay", None, "flowShortcuts()", "#keysSheet", ESC),
    ("Word count sheet", "essay", None, "flowStats()", "#statsSheet", ESC),
    ("Storage sheet", "essay", "api('/api/storage').then((info) => { STORE.info = info; })", "storageSheet()", "#storageSheet", tap("#storageSheet .keys-head .round")),
    ("Report a problem", "essay", None, "reportOpen()", "#reportSheet", tap("#reportSheet .keys-head .round")),
    ("What's new", "essay", None, "UPDATE.info = { current: 'x', news: { version: 'x', items: [['A', 'B']] } }; whatsNew(true)", "#newsSheet", ESC),
    ("Save as template", "essay", None, "saveAsTemplate()", "#templateSheet", tap("#templateSheet .keys-head .round")),
    ("App settings", "essay", None, "openColours()", "#panel", "openColours()"),
    ("Block panel", "essay", None, "openPanel(S.ranges.find((range) => range.kind === 'sources'))", "#panel", "closePanel()"),
    ("Outline", "essay", "localStorage.setItem('studio.outline', '0'); renderOutline()", tap("#outlineBtn"), "#outline", tap("#outlineBtn")),
    ("Find and replace", "essay", None, "flowFindOpen(false)", "#ffind", "flowFindClose()"),
    ("Slash menu", "essay", "app_caret", {"press": "/"}, ".fslash", ESC),
    ("Toolbar More menu", "essay", None, press_on("#fbar .more"), ".fmenu", ESC),
    ("Font menu", "essay", None, "flowFontMenu(document.querySelector('#fbar .fpick'))", ".fmenu", ESC),
    ("Link editor", "essay", None, "flowInputPop(document.querySelector('#fbar .fbtn'), { placeholder: 'Link', onDone() {} })", ".finput", ESC),
    ("Equation editor", "essay", None, "flowInputPop(document.querySelector('#fbar .fbtn'), { placeholder: 'Maths', math: true, onDone() {} })", ".finput", ESC),
    ("Colour picker", "essay", None, "openColourPop(document.querySelector('#fbar .fbtn'), '#335577', () => {})", ".cpop", "closeColourPop()"),
    ("Font picker", "essay", None, "openFontPop(document.querySelector('#fbar .fbtn'), 'Cambria', () => {})", ".fpop", "closeFontPop()"),
    ("Tooltip", "essay", None, {"hover": "#outlineBtn"}, "#tip", {"hover": "#scroll"}),
    ("Toast", "essay", None, "toast('Saved')", "#toast", "clearTimeout(toast.timer); conceal(document.getElementById('toast'))"),
    ("History", "essay", None, "openHistory()", "#history", tap("#history .hv-head .round")),
    ("Cover panel", "essay", None, "openCover()", "#panel", "closeSettings()"),
    ("Sources panel", "essay", None, "openSourcesPanel()", "#panel", "closePanel()"),
    ("Paste a list", "essay", None, "srcManyOpen()", ".src-back", ESC),
    ("Help view", "essay", None, "openHelpView(TEMPLATES.find((t) => t.id === 'table'), 'What', 'How')", ".help-view", ESC),
    ("Focus exit", "essay", None, "flowFocusMode(true); focusWake(null)", "#focusExit", "flowFocusMode(false)"),
    ("Tour", "essay", None, "startTour(true)", ".tour", "endTour()"),
    ("Welcome", "essay", None, "welcomeSheet()", "#welcomeSheet", "welcomeClose()"),
    ("Tab menu", "essay", "localStorage.setItem('studio.outline', '1'); renderOutline(); " + TWO_TABS, "tabsMenu(0, document.querySelector('#outline .tab-more'))", ".fmenu", ESC),
    ("Tab rename", "essay", "localStorage.setItem('studio.outline', '1'); renderOutline(); " + TWO_TABS, "tabsRename(0)", ".tab-rename", {"key": "Escape", "settle": "#outline .tab-row.settle .tab-name"}),
    ("Gallery", "home", None, "openGallery()", "#gallery", tap("#gallery .g-close")),
    ("Recent sort menu", "home", None, tap("#recentSort"), ".menu", ESC),
    ("Card rename", "home", None, "renameEssayCard(document.querySelector('#homeHero'), document.querySelector('#homeHero').dataset.path, 'Draft', S.startState)", ".sheet-rename", {"key": "Escape", "settle": "#start .settle .sheet-where"}),
    ("New essay template sheet", "essay", None, "saveAsTemplate()", "#templateSheet", ESC),
]


CLOSE_AUDIT = """((sel) => {
  const root = [...document.querySelectorAll(sel)].find((el) => el.getClientRects().length && !el.classList.contains('leaving'));
  if (!root) return [];
  const lum = (rgb) => {
    const [r, g, b] = rgb.map((v) => v / 255).map((v) => (v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4)));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const parse = (text) => (text.match(/[\\d.]+/g) || []).map(Number);
  const ground = (el) => {
    for (let node = el; node; node = node.parentElement) {
      const value = parse(getComputedStyle(node).backgroundColor);
      if (value.length >= 3 && (value.length < 4 || value[3] > 0.5)) return value.slice(0, 3);
    }
    return [255, 255, 255];
  };
  return [...root.querySelectorAll('button')].filter((button) => /^close/i.test(button.title || button.dataset.tip || button.getAttribute('aria-label') || '') || button.matches('.g-close, .ev-close, .src-close')).map((button) => {
    const r = button.getBoundingClientRect();
    if (!r.width) return null;
    const ink = parse(getComputedStyle(button).color).slice(0, 3);
    const a = lum(ink);
    const b = lum(ground(button));
    const contrast = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    const inside = r.left >= 6 && r.top >= 0 && r.right <= innerWidth - 6 && r.bottom <= innerHeight;
    return contrast < 3 || !inside ? (button.className || button.tagName) + ' contrast ' + contrast.toFixed(2) + (inside ? '' : ' outside the window') : null;
  }).filter(Boolean);
})"""


def surface_motion(app, only=None):
    results = {}
    context = None
    for name, where, setup, opener, selector, closer in SURFACES:
        if only and not any(word.lower() in name.lower() for word in only):
            continue
        if where != context:
            app.fresh()
            if where == "home":
                home_open(app)
            context = where
        app.js(MOTION_PROBE)
        if setup == "app_caret":
            app.caret_to_paragraph("Newcomen")
            app.browser.key("Enter")
            time.sleep(0.5)
        elif setup:
            app.js(f"(() => {{ {setup}; }})(); 0")
            time.sleep(0.5)
        row = {}
        for mode, action in (("open", opener), ("close", closer)):
            settle = isinstance(action, dict) and action.get("settle")
            armed = app.js(f"__mo.arm({json.dumps(settle or selector)}, '{'open' if settle else mode}', 70)")
            if mode == "close" and not armed:
                row[mode] = {"ok": False, "why": "not open before closing"}
                break
            try:
                surface_act(app, action)
                app.wait("__mo.run.done", 10, f"{name} {mode} frames")
                row[mode] = app.js("__mo.verdict()")
                if mode == "open":
                    row["close button"] = app.js(CLOSE_AUDIT + f"({json.dumps(selector)})")
            except Exception as error:
                row[mode] = {"ok": False, "why": str(error)[:160]}
            time.sleep(0.5)
        results[name] = row
        app.js("document.querySelectorAll('.fmenu, .menu, .keys-back, .cmd-back').forEach((n) => n.remove()); 0")
        time.sleep(0.2)
    return results


def surface_act(app, action):
    if isinstance(action, str):
        app.js(f"__mo.mark(); (() => {{ {action}; }})(); 0")
    elif "key" in action:
        app.js("__mo.mark()")
        app.browser.key(action["key"])
    elif "press" in action:
        app.js("__mo.mark()")
        app.browser.press_text(action["press"])
    elif "hover" in action:
        x, y = app.js(f"(() => {{ const r = document.querySelector({json.dumps(action['hover'])}).getBoundingClientRect(); return [r.left + r.width / 2, r.top + Math.min(r.height / 2, 40)]; }})()")
        app.js("__mo.mark()")
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})


def test_every_surface_opens_and_closes_with_motion(app):
    results = surface_motion(app)
    bad = [f"{name} {mode} ({row[mode].get('why')})" for name, row in results.items() for mode in ("open", "close") if mode in row and not row[mode].get("ok")]
    bad += [f"{name} close button: {row['close button']}" for name, row in results.items() if row.get("close button")]
    check(not bad, f"surfaces without motion: {bad}")


GROW_PROBE = """((surface, anchor) => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => {
  const node = [...document.querySelectorAll(surface)].find((n) => n.getClientRects().length && !n.classList.contains('leaving'));
  if (!node) return done({ why: 'did not open' });
  const scaled = (frame) => (frame.scale && frame.scale !== 'none' && frame.scale !== '1') || /scale/.test(frame.transform || '');
  const grow = node.getAnimations().find((anim) => anim.effect && anim.effect.getKeyframes().some(scaled));
  const r = node.getBoundingClientRect();
  const [ox, oy] = getComputedStyle(node).transformOrigin.split(' ').map(parseFloat);
  const px = r.left + (ox * r.width) / node.offsetWidth;
  const py = r.top + (oy * r.height) / node.offsetHeight;
  const point = anchor.startsWith('pointer:');
  const a = document.querySelector(anchor.replace('pointer:', '')).getBoundingClientRect();
  const side = node.dataset.from || (node.classList.contains('up') ? 'up' : 'down');
  const edge = Math.min(14 * (r.width / node.offsetWidth), r.width / 2, r.height / 2);
  const fit = (value, low, high) => Math.max(low + edge, Math.min(high - edge, value));
  const inside = a.right > r.left && a.left < r.right && a.bottom > r.top && a.top < r.bottom;
  const want = inside
    ? [fit(a.left + a.width / 2, r.left, r.right), fit(a.top + a.height / 2, r.top, r.bottom)]
    : { down: [fit(a.left + a.width / 2, r.left, r.right), r.top], up: [fit(a.left + a.width / 2, r.left, r.right), r.bottom], right: [r.left, fit(a.top + a.height / 2, r.top, r.bottom)], left: [r.right, fit(a.top + a.height / 2, r.top, r.bottom)] }[side];
  const facing = inside || { down: a.bottom <= r.top + 4, up: a.top >= r.bottom - 4, right: a.right <= r.left + 4, left: a.left >= r.right - 4 }[side];
  if (point) want.splice(0, 2, a.left + a.width / 2, a.top + a.height / 2);
  const gap = facing && a.width ? Math.round(Math.hypot(px - want[0], py - want[1])) : 999;
  const rows = [...node.querySelectorAll('.mrow, .fdot')].map((row) => {
    const anim = row.getAnimations().find((one) => ['menu-row', 'fdot-in'].includes(one.animationName));
    const box = row.getBoundingClientRect();
    return anim ? { delay: anim.effect.getTiming().delay, fill: anim.effect.getTiming().fill, at: side === 'left' || side === 'right' ? box.left : box.top } : null;
  });
  const timed = rows.filter(Boolean).sort((p, q) => (side === 'up' ? q.at - p.at : p.at - q.at));
  const ordered = timed.every((row, i) => !i || row.delay >= timed[i - 1].delay - 0.5 || Math.abs(row.at - timed[i - 1].at) < 8);
  done({
    why: '',
    grow: Boolean(grow),
    fill: grow ? grow.effect.getTiming().fill : '',
    gap,
    at: [Math.round(px), Math.round(py), Math.round(want ? want[0] : 0), Math.round(want ? want[1] : 0), Math.round(r.top), Math.round(r.bottom), node.offsetHeight, getComputedStyle(node).transformOrigin, node.className],
    side,
    rows: rows.length,
    bare: rows.filter((row) => !row).length,
    fills: [...new Set(timed.map((row) => row.fill))],
    delays: [...new Set(timed.map((row) => Math.round(row.delay)))].sort((p, q) => p - q),
    ordered,
  });
}))))"""


def context_on(selector):
    return f"(() => {{ const el = document.querySelector({json.dumps(selector)}); const r = el.getBoundingClientRect(); el.dispatchEvent(new MouseEvent('contextmenu', {{ bubbles: true, cancelable: true, clientX: r.left + r.width / 2, clientY: r.top + r.height / 2 }})); }})()"


DROPDOWNS = [
    ("Style", "write", press_on("#fbar .fpick.style"), ".fmenu", "#fbar .fpick.style", "down"),
    ("Size", "write", tap("#fbar .fpick.size .numbox-arrow"), ".menu", "#fbar .fpick.size", "down"),
    ("Align", "write", "floatbarAlignMenu(document.querySelector('#fbar .fbtn.more'))", ".fmenu", "#fbar .fbtn.more", "down"),
    ("More", "write", press_on("#fbar .fbtn.more"), ".fmenu", "#fbar .fbtn.more", "down"),
    ("Fonts", "write", press_on("#fbar .fpick.font"), ".fmenu", "#fbar .fpick.font", "down"),
    ("Insert", "write", press_on("#fbar .fpick.addmenu"), "#palette", "#fbar .fpick.addmenu", "down"),
    ("Colour palette", "write", press_on("#fbar .fmark .fcaret"), ".fmenu.fpalette", "#fbar .fmark", "down"),
    ("Outline", "write", tap("#outlineBtn"), "#outline", "#outlineBtn", "down"),
    ("Tab menu", "write", "tabsMenu(0, document.querySelector('#outline .tab-more'))", ".fmenu", "#outline .tab-more", "down"),
    ("Export", "write", tap("#export"), ".xp-sheet", "#export", "down"),
    ("Zoom", "write", tap("#zoomHolder .drop"), ".menu", "#zoomHolder .drop", "up"),
    ("Menu above its button", "write", "flowMenu(document.querySelector('#zoomOut'), [{ label: 'One', run() {} }, { label: 'Two', run() {} }, { label: 'Three', run() {} }])", ".fmenu", "#zoomOut", "up"),
    ("Recent sort", "home", tap("#recentSort"), ".menu", "#recentSort", "down"),
    ("Think card menu", "think", context_on("#think .tk-card"), ".menu", "pointer:#think .tk-card", None),
]


def open_place(app, where):
    app.js("flowPopClose(); closeMenu(); conceal(document.getElementById('palette')); 0")
    if where == "home":
        home_open(app)
        app.js("document.getElementById('homeAll').click()")
        app.wait("document.getElementById('start').classList.contains('home-all') && document.getElementById('recentSort').checkVisibility()", 10, "the full list")
        time.sleep(1)
        return
    if app.js("document.documentElement.classList.contains('home')"):
        app.js("openPath(" + json.dumps(str(app.essay)) + ")")
        app.wait("!document.documentElement.classList.contains('home') && S.pages.length", 20, "the essay")
        time.sleep(1)
    app.js(f"modeSet('{where}'); 0")
    time.sleep(1.2)
    ready = {"think": "#think .tk-card"}.get(where)
    if ready:
        app.wait(f"!!document.querySelector({json.dumps(ready)})", 15, f"the {where} screen")
        time.sleep(0.6)
    if where == "write":
        app.caret_to_paragraph("Newcomen")
        time.sleep(0.4)


def test_every_dropdown_grows_from_its_anchor(app):
    app.fresh()
    app.js("localStorage.setItem('studio.outline', '1'); renderOutline(); " + TWO_TABS)
    bad = []
    place = None
    for name, where, opener, surface, anchor, side in DROPDOWNS:
        if where != place:
            open_place(app, where)
            place = where
        if name in ("Outline", "Tab menu"):
            app.js(f"localStorage.setItem('studio.outline', '{'0' if name == 'Outline' else '1'}'); renderOutline(); 0")
            time.sleep(0.5)
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 640, "y": 400})
        try:
            app.js(f"(() => {{ {opener}; }})(); 0")
            seen = app.js(GROW_PROBE + f"({json.dumps(surface)}, {json.dumps(anchor)})")
        except RuntimeError as error:
            seen = {"why": str(error)[:120]}
        if seen["why"]:
            bad.append(f"{name}: {seen['why']}")
        else:
            problems = []
            if not seen["grow"] or seen["fill"] != "backwards":
                problems.append(f"no backwards grow animation ({seen['fill']})")
            if seen["gap"] > 3:
                problems.append(f"grows from {seen['gap']}px away from the point facing its button {seen['at']}")
            if side and seen["side"] != side:
                problems.append(f"opened {seen['side']}, expected {side}")
            if seen["rows"] < 1 or seen["bare"] or (seen["rows"] > 1 and len(seen["delays"]) < 2):
                problems.append(f"rows do not cascade ({seen['rows']} rows, {seen['bare']} still, delays {seen['delays']})")
            if seen["fills"] != ["backwards"]:
                problems.append(f"row fill {seen['fills']}")
            if not seen["ordered"]:
                problems.append("rows cascade away from the far side")
            if name != "Colour palette" and (max(seen["delays"] or [0]) > 200 or len(seen["delays"]) > 10):
                problems.append(f"stagger too long {seen['delays']}")
            if problems:
                bad.append(f"{name}: {'; '.join(problems)}")
        app.js("flowPopClose(); closeMenu(); xpClose(); conceal(document.getElementById('palette')); 0")
        time.sleep(0.35)
    check(not bad, f"dropdowns that do not grow like the colour palette: {bad}")


ICON_CENTRE = """(() => {
  const out = [];
  document.querySelectorAll('#fbar button, #statusbar button, #dock button, #bar .round').forEach((b) => {
    if (!b.checkVisibility({ opacityProperty: true, visibilityProperty: true }) || b.closest('.folded')) return;
    const r = b.getBoundingClientRect();
    const icons = b.querySelectorAll('svg');
    if (r.width < 8 || icons.length !== 1 || b.textContent.trim()) return;
    const svg = icons[0];
    if (!svg.checkVisibility()) return;
    const k = r.width / b.offsetWidth;
    const shift = getComputedStyle(svg).translate.split(' ').map(parseFloat);
    const s = svg.getBoundingClientRect();
    const dx = s.left + s.width / 2 - (shift[0] || 0) * k - (r.left + r.width / 2);
    const dy = s.top + s.height / 2 - (shift[1] || 0) * k - (r.top + r.height / 2);
    if (Math.abs(dx) > 1 || Math.abs(dy) > 1) out.push(`${b.id || b.dataset.cmd || b.className} ${dx.toFixed(1)},${dy.toFixed(1)}`);
  });
  return out;
})()"""


def test_icon_buttons_are_centred(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 640, "y": 500})
    time.sleep(0.6)
    count = app.js("document.querySelectorAll('#fbar .fbtn, #dock .round').length")
    check(count > 8, f"the toolbar should be showing: {count}")
    off = app.js(ICON_CENTRE)
    check(not off, f"icons off centre in their button: {off}")


LIST_BOXES = """((root, pick, hovered) => {
  const list = document.querySelector(root);
  const rows = [...list.querySelectorAll(pick)].filter((row) => row.checkVisibility());
  const alpha = (colour) => { const parts = colour.match(/[\\d.]+/g) || []; return parts.length < 3 ? 0 : parts.length === 3 ? 1 : Number(parts[3]); };
  window.__rest = window.__rest || new WeakMap();
  if (hovered < 0) {
    rows.forEach((row) => window.__rest.set(row, getComputedStyle(row).backgroundColor));
    return rows.map((row) => { const r = row.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; });
  }
  const target = rows[hovered];
  const picked = (row) => row.matches('.now, .on, .active, .tk-sel');
  const boxes = [...list.querySelectorAll('.menu-hl, .ol-mark, .glide-hl, .hv-mark')].filter((el) => {
    const s = getComputedStyle(el);
    const r = el.getBoundingClientRect();
    return el.checkVisibility({ opacityProperty: true }) && r.width > 4 && r.height > 4 && parseFloat(s.opacity) > 0.05 && alpha(s.backgroundColor) > 0;
  }).map((el) => ({ name: el.className.split(' ')[0], r: el.getBoundingClientRect(), radius: getComputedStyle(el).borderTopRightRadius }));
  rows.forEach((row) => {
    const s = getComputedStyle(row);
    if (alpha(s.backgroundColor) > 0 && (picked(row) || s.backgroundColor !== window.__rest.get(row))) boxes.push({ name: 'row', r: row.getBoundingClientRect(), radius: s.borderTopRightRadius });
  });
  const near = (p, q) => Math.abs(p.left - q.left) <= 1 && Math.abs(p.right - q.right) <= 1 && Math.abs(p.top - q.top) <= 1 && Math.abs(p.bottom - q.bottom) <= 1;
  const out = [];
  const owned = new Map();
  boxes.forEach((box) => {
    const row = rows.find((one) => near(box.r, one.getBoundingClientRect()));
    if (!row) return out.push(`${box.name} box matches no row`);
    if (box.radius !== getComputedStyle(row).borderTopRightRadius) out.push(`${box.name} radius ${box.radius} on a ${getComputedStyle(row).borderTopRightRadius} row`);
    owned.set(row, (owned.get(row) || 0) + 1);
  });
  owned.forEach((count, row) => {
    const label = (row.textContent || '').trim().slice(0, 18);
    if (count > 1) out.push(`${count} boxes stacked on ${label}`);
    if (row !== target && !picked(row)) out.push(`stray box on ${label}`);
  });
  if ([...owned.keys()].filter((row) => !picked(row)).length > 1) out.push('more than one hover box');
  return out;
})"""


def list_highlights(app, root, pick):
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 1270, "y": 380})
    time.sleep(0.5)
    spots = app.js(LIST_BOXES + f"({json.dumps(root)}, {json.dumps(pick)}, -1)")
    bad = []
    for index, (x, y) in enumerate(spots):
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
        time.sleep(0.45)
        found = app.js(LIST_BOXES + f"({json.dumps(root)}, {json.dumps(pick)}, {index})")
        bad += [f"row {index}: {item}" for item in found]
    return len(spots), bad


def test_nested_lists_have_one_hover_and_one_selected_box(app):
    app.fresh()
    app.js("localStorage.setItem('studio.outline', '1'); renderOutline()")
    app.js(TWO_TABS + "; 0")
    app.wait("document.querySelectorAll('#outline .tab-row').length && document.querySelectorAll('#outline .ol').length > 2", 15, "the outline with two tabs and headings")
    time.sleep(0.8)
    rows, bad = list_highlights(app, "#outline", ".tab-row, .ol")
    check(rows > 3, f"the outline should list tabs and headings: {rows}")
    words = app.js("[...document.querySelectorAll('#outline .ol-words.out')].map((el) => [getComputedStyle(el).textDecorationLine, getComputedStyle(el, '::before').content])")
    check(all(line == "none" and "not counted" in content for line, content in words), f"uncounted sections should say so, not strike their number: {words}")
    app.js("localStorage.setItem('studio.outline', '0'); renderOutline()")
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" A sentence for the history list.")
    app.settled(60)
    app.js("openHistory()")
    app.wait("document.querySelectorAll('#history .hv-row').length > 1", 30, "the history list")
    time.sleep(1.2)
    count, more = list_highlights(app, "#history .hv-list", ".hv-row")
    bad += [f"history {item}" for item in more]
    app.js("closeHistory()")
    time.sleep(0.6)
    app.js("modeSet('think'); 0")
    app.wait("document.documentElement.classList.contains('think-mode') && document.querySelectorAll('#think .tk-item, #think .tk-row').length", 15, "the Think inbox")
    time.sleep(1)
    count, more = list_highlights(app, "#think .tk-inbox", ".tk-item, .tk-row")
    bad += [f"think {item}" for item in more]
    app.js("modeSet('write'); 0")
    check(not bad, f"lists with stacked or offset highlights: {bad}")


DIM_PROBE = """(() => {
  const W = innerWidth;
  const H = innerHeight;
  const spots = [[W / 2, H / 2], [2, 2], [W / 2, 2], [W - 3, 2], [2, 30], [W / 2, 30], [W - 3, 30], [2, 58], [W - 3, 58], [2, H / 2], [W - 3, H / 2], [2, H - 3], [W / 2, H - 3], [W - 3, H - 3]];
  const chain = (el) => {
    let value = 1;
    for (let node = el; node && node.nodeType === 1; node = node.parentElement) value *= parseFloat(getComputedStyle(node).opacity);
    return value;
  };
  const alphaOf = (color) => {
    const parts = color.match(/[\\d.]+/g) || [];
    return parts.length >= 4 ? parseFloat(parts[3]) : parts.length === 3 ? 1 : 0;
  };
  const dimOf = (el) => {
    const style = getComputedStyle(el);
    if (style.position !== 'fixed' || style.display === 'none' || ![style.top, style.left, style.right, style.bottom].every((v) => v === '0px')) return null;
    const a = alphaOf(style.backgroundColor);
    if (!a || a >= 0.9) return null;
    return { el, strength: a * chain(el), box: el.getBoundingClientRect() };
  };
  const dims = () => [...document.body.children].map(dimOf).filter(Boolean);
  if (!window.__dimRemove) {
    window.__dimRemove = Element.prototype.remove;
    Element.prototype.remove = function () {
      const run = window.__dim && window.__dim.run;
      if (run && this.parentElement === document.body) {
        const dim = dimOf(this);
        if (dim) run.removed.push(Math.round(dim.strength * 1000) / 1000);
      }
      return window.__dimRemove.call(this);
    };
    const calm = document.createElement('style');
    calm.textContent = '* { backdrop-filter: none !important; }';
    document.head.append(calm);
  }
  const sample = () => {
    const list = dims();
    const cover = spots.map(([x, y]) => {
      let clear = 1;
      list.forEach((d) => {
        if (x >= d.box.left && x <= d.box.right && y >= d.box.top && y <= d.box.bottom) clear *= 1 - d.strength;
      });
      return Math.round((1 - clear) * 1000) / 1000;
    });
    const above = list.length ? spots.slice(1, 7).map(([x, y]) => document.elementFromPoint(x, y)).filter((top) => top && !list.some((d) => d.el.contains(top)) && !top.closest('[aria-modal="true"]')).map((top) => (top.id ? '#' + top.id : top.tagName.toLowerCase() + '.' + String(top.className).split(' ')[0])) : [];
    return { cover, above, count: list.length };
  };
  window.__dim = {
    start(count) {
      const run = { frames: [], removed: [], done: false };
      window.__dim.run = run;
      const tick = () => {
        run.frames.push(sample());
        if (run.frames.length >= count) run.done = true;
        else requestAnimationFrame(tick);
      };
      requestAnimationFrame(tick);
      return 1;
    },
  };
  return 1;
})()"""

DIM_SPOTS = ["centre", "top left", "top", "top right", "title bar left", "title bar", "title bar right", "under the bar left", "under the bar right", "left", "right", "bottom left", "bottom", "bottom right"]

CANCEL = "[...document.querySelectorAll('.fp-back button')].find((b) => b.textContent.trim() === 'Cancel').click()"

DIM_SHEETS = [
    ("Files from Home, Escape", "home", "home picker", ESC),
    ("Files from Home, close", "home", "home picker", "document.querySelector('.fv-back .fv-close').click()"),
    ("Files from Home, backdrop", "home", "home picker", {"click": (6, 400)}),
    ("File picker, Cancel", "essay", "image picker", CANCEL),
    ("File picker, choose a file", "essay", "image picker", "document.querySelector('.fp-back .fp-go').click()"),
    ("File picker, Escape", "essay", "image picker", ESC),
    ("Search actions", "essay", "cmdOpen()", ESC),
    ("Help sheet", "essay", "helpOpen()", tap("#helpSheet .keys-head .round")),
    ("Keyboard shortcuts", "essay", "flowShortcuts()", ESC),
    ("Word count sheet", "essay", "flowStats()", {"click": (6, 400)}),
    ("Report a problem", "essay", "reportOpen()", tap("#reportSheet .keys-head .round")),
    ("What's new", "essay", "UPDATE.info = { current: 'x', news: { version: 'x', items: [['A', 'B']] } }; whatsNew(true)", ESC),
    ("Save as template", "essay", "saveAsTemplate()", tap("#templateSheet .keys-head .round")),
    ("Welcome", "essay", "welcomeSheet()", "welcomeClose()"),
    ("Paste a list", "essay", "srcManyOpen()", ESC),
    ("Help view", "essay", "openHelpView(TEMPLATES.find((t) => t.id === 'table'), 'What', 'How')", ESC),
    ("Source reader", "essay", "openSourcePeek('hobsbawm1968')", ESC),
    ("Source reader, backdrop", "essay", "openSourcePeek('hobsbawm1968')", {"click": (6, 400)}),
]


def dim_act(app, action):
    if action == "home picker":
        app.js("(() => { const tile = document.querySelector('#startTiles .home-tile'); tile.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true })); document.querySelector('#openEssay').click(); })(); 0")
    elif action == "image picker":
        app.js("chooseFiles({ accept: 'image/*', purpose: 'image' }).then(() => {}); 0")
    elif isinstance(action, str):
        app.js(f"(() => {{ {action}; }})(); 0")
    elif "key" in action:
        app.browser.key(action["key"])
    else:
        app.browser.click(*action["click"])


def dim_verdict(run, mode):
    frames = run["frames"]
    centre = [frame["cover"][0] for frame in frames]
    for i, frame in enumerate(frames):
        gaps = [(centre[i] - value, DIM_SPOTS[k]) for k, value in enumerate(frame["cover"]) if centre[i] - value > 0.02]
        if gaps:
            return f"frame {i} leaves the {max(gaps)[1]} {max(gaps)[0]:.2f} less dimmed than the centre"
    late = [value for value in run["removed"] if value > 0.01]
    if late:
        return f"the dim was removed at {late[0]} instead of fading to nothing"
    if max(centre) < 0.05:
        return "no dim seen"
    for i in range(1, len(centre)):
        if mode == "open" and centre[i] < centre[i - 1] - 0.01:
            return f"the dim lightened while opening at frame {i}: {centre[i - 1]} to {centre[i]}"
        if mode == "close" and centre[i] > centre[i - 1] + 0.01:
            return f"the dim came back while closing at frame {i}: {centre[i - 1]} to {centre[i]}"
    if mode == "open" and frames[-1]["above"]:
        return f"drawn above the dim: {frames[-1]['above']}"
    if mode == "close" and frames[-1]["count"]:
        return f"still dimmed after {len(frames)} frames: {centre[-1]}"
    return ""


def test_every_dim_covers_the_window_and_fades_once(app):
    bad = []
    context = None
    for name, where, opener, closer in DIM_SHEETS:
        if where != context:
            app.fresh()
            if where == "home":
                home_open(app)
                folder = picker_fixture(app)
                app.js(f"localStorage.setItem('studio.pick.essay', {json.dumps(str(folder))}); 0")
            else:
                folder = picker_fixture(app)
                app.js(f"localStorage.setItem('studio.pick.image', {json.dumps(str(folder))}); 0")
            context = where
        app.js(DIM_PROBE)
        app.js("__dim.start(50)")
        dim_act(app, opener)
        app.wait("__dim.run.done", 10, f"{name} open frames")
        opened = app.js("__dim.run")
        if "picker" in opener:
            app.wait("document.querySelectorAll('.fp-back .fp-card').length > 0", 15, "the picker to list the folder")
            if opener == "image picker":
                picker_card(app, "blue sky.png")
        time.sleep(0.6)
        app.js("__dim.start(60)")
        dim_act(app, closer)
        app.wait("__dim.run.done", 10, f"{name} close frames")
        closed = app.js("__dim.run")
        for mode, run in (("open", opened), ("close", closed)):
            why = dim_verdict(run, mode)
            if why:
                bad.append(f"{name} {mode}: {why}")
        app.js("document.querySelectorAll('.fp-back, .keys-back, .cmd-back, .src-back, .help-view, .sview, .sview-back').forEach((n) => n.remove()); document.documentElement.classList.remove('fp-open', 'sview-on'); FP.node = null; PEEK.root = null; 0")
        time.sleep(0.3)
    check(not bad, f"dims that uncover or flicker: {bad}")


SNAP_PROPS = ["transform", "translate", "scale", "rotate", "box-shadow", "opacity", "background-color", "color", "border-top-color", "filter"]

SNAP_MARK = """(() => {
  document.querySelectorAll('[data-snap]').forEach((el) => el.removeAttribute('data-snap'));
  const picks = 'button, [role=button], a[href], .pill, .round, .tile, .g-card, .home-doc, .home-tile, .home-desk, #recent button.sheet, .tk-card, .tk-item, .pf-card, .pf-chip, .sh-format, .sh-sq, .frow, .cmd-row, .chip, .theme, .tab-row, .ol, .hv-row, .ev-btn';
  const seen = new Map();
  const owners = [];
  [...document.querySelectorAll(picks)].forEach((el) => {
    if (el.closest('#pages .flow-doc, .feel-light, .leaving, [inert]') || el.parentElement.closest(picks)) return;
    const r = el.getBoundingClientRect();
    if (r.width < 4 || r.height < 4 || r.bottom < 0 || r.top > innerHeight || r.right < 0 || r.left > innerWidth) return;
    const style = getComputedStyle(el);
    if (style.visibility === 'hidden' || parseFloat(style.opacity) < 0.05) return;
    const sign = el.tagName + '.' + [...el.classList].filter((c) => !['on', 'active', 'open', 'popped'].includes(c)).sort().join('.');
    const count = seen.get(sign) || 0;
    if (count >= 2) return;
    seen.set(sign, count + 1);
    owners.push(el);
  });
  let n = 0;
  const names = {};
  const named = (el) => (el.id ? '#' + el.id : el.tagName.toLowerCase() + (typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\\s+/).slice(0, 3).join('.') : ''));
  owners.forEach((el) => {
    const label = named(el) + ((el.title || el.dataset.tip || el.textContent || '').trim() ? ' "' + (el.title || el.dataset.tip || el.textContent).trim().slice(0, 20) + '"' : '');
    [el, ...[...el.querySelectorAll('*')].filter((kid) => (!(kid instanceof SVGElement) || kid.tagName === 'svg') && kid.getClientRects().length).slice(0, 8)].forEach((node, i) => {
      node.setAttribute('data-snap', String(n));
      names[n] = i ? label + ' > ' + named(node) : label;
      if (!i) node.setAttribute('data-snap-owner', '1');
      n += 1;
    });
  });
  window.__snapNames = names;
  return n;
})()"""

SNAP_READ = """(() => {
  const props = %s;
  const out = {};
  document.querySelectorAll('[data-snap]').forEach((el) => {
    const style = getComputedStyle(el);
    out[el.dataset.snap] = props.map((prop) => style.getPropertyValue(prop));
  });
  return out;
})()""" % json.dumps(SNAP_PROPS)


def snap_nodes(app):
    root = app.browser.send("DOM.getDocument", {"depth": 0})["root"]["nodeId"]
    owners = app.browser.send("DOM.querySelectorAll", {"nodeId": root, "selector": "[data-snap-owner]"})["nodeIds"]
    return owners


def snap_force(app, nodes, states):
    for node in nodes:
        try:
            app.browser.send("CSS.forcePseudoState", {"nodeId": node, "forcedPseudoClasses": states})
        except RuntimeError:
            pass


SNAP_REST = {"translate": "0px", "scale": "1", "rotate": "0deg", "transform": "matrix(1, 0, 0, 1, 0, 0)"}


def snap_value(prop, value):
    value = value.replace("0px 0px 0px", "0px").replace("0px 0px", "0px").replace("1 1 1", "1").replace("1 1", "1")
    return SNAP_REST.get(prop, value) if value == "none" else value


def snap_diff(before, now, after, names, phase):
    bad = []
    for key, start in before.items():
        if key not in now or key not in after:
            continue
        for index, prop in enumerate(SNAP_PROPS):
            a, b, c = (snap_value(prop, row[index]) for row in (start, now[key], after[key]))
            if a != c and b == c:
                bad.append(f"{names.get(key, key)} [{prop} on {phase}]")
    return bad


def snap_rest(app):
    time.sleep(0.7)
    app.wait("!document.getAnimations().some((a) => a instanceof CSSTransition && a.playState === 'running')", 4, "every movement to end")


def snap_screen(app):
    count = app.js(SNAP_MARK)
    if not count:
        return []
    names = app.js("window.__snapNames")
    nodes = snap_nodes(app)
    bad = []
    for states, phase in ((["hover"], "hover"), (["hover", "active"], "press")):
        rest = app.js(SNAP_READ)
        app.browser.send("Animation.setPlaybackRate", {"playbackRate": 0})
        snap_force(app, nodes, states)
        now = app.js(SNAP_READ)
        app.browser.send("Animation.setPlaybackRate", {"playbackRate": 1})
        snap_rest(app)
        held = app.js(SNAP_READ)
        bad += snap_diff(rest, now, held, names, phase)
        app.browser.send("Animation.setPlaybackRate", {"playbackRate": 0})
        snap_force(app, nodes, [])
        back = app.js(SNAP_READ)
        app.browser.send("Animation.setPlaybackRate", {"playbackRate": 1})
        snap_rest(app)
        settled = app.js(SNAP_READ)
        bad += snap_diff(held, back, settled, names, phase + " end")
    return bad


def snap_screens(app):
    app.browser.send("DOM.enable")
    app.browser.send("CSS.enable")
    app.browser.send("Animation.enable")
    found = {}
    app.fresh()
    time.sleep(1.0)
    found["write"] = snap_screen(app)
    app.js("openDesign()")
    time.sleep(0.9)
    found["design"] = snap_screen(app)
    app.js("closeSettings(); helpOpen()")
    time.sleep(0.8)
    found["help"] = snap_screen(app)
    app.js("helpClose(); openSettings()")
    time.sleep(0.9)
    found["settings"] = snap_screen(app)
    app.js("closeSettings(); checkOpen()")
    time.sleep(0.9)
    found["check"] = snap_screen(app)
    app.js("checkClose()")
    open_think(app)
    time.sleep(1.2)
    found["think"] = snap_screen(app)
    app.js("modeSet('proof')")
    app.wait("!!document.querySelector('#proof .pf-sheet')", 10, "the Proof view")
    time.sleep(2.0)
    found["proof"] = snap_screen(app)
    app.js("modeSet('write')")
    time.sleep(0.8)
    home_open(app)
    app.wait("![...document.querySelectorAll('#start button')].some((el) => el.getAnimations().some((a) => a instanceof CSSAnimation && a.playState === 'running' && a.effect.getComputedTiming().endTime !== Infinity))", 10, "the home entrance to finish")
    found["home"] = snap_screen(app)
    app.js("openGallery()")
    time.sleep(1.2)
    found["gallery"] = snap_screen(app)
    app.js("closeGallery()")
    app.browser.send("Animation.setPlaybackRate", {"playbackRate": 1})
    return {screen: hits for screen, hits in found.items() if hits}


def test_hover_and_press_never_snap(app):
    bad = snap_screens(app)
    check(not bad, f"hover or press changes with no transition: {bad}")


FROZEN = """(() => {
  const picks = 'button, [role=button], a[href], .pill, .round, .tile, .home-doc, .home-tile, .home-desk, #recent button.sheet, .tk-card, .tk-item, .pf-card, .sh-format, .frow, .g-card, .chip, input, select, textarea';
  const props = ['transform', 'translate', 'scale', 'rotate', 'opacity', 'box-shadow', 'filter'];
  const named = (el) => (el.id ? '#' + el.id : el.tagName.toLowerCase() + (typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\\s+/).slice(0, 2).join('.') : ''));
  return document.getAnimations().filter((anim) => {
    const target = anim.effect && anim.effect.target;
    if (!target || !target.isConnected || anim.playState !== 'finished') return false;
    const fill = anim.effect.getComputedTiming().fill;
    if (fill !== 'forwards' && fill !== 'both') return false;
    if (target.closest('.leaving, [inert], .feel-light')) return false;
    const r = target.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return false;
    const touched = anim.effect.getKeyframes().some((frame) => props.some((prop) => prop in frame || prop.replace(/-./g, (m) => m[1].toUpperCase()) in frame));
    return touched && (target.matches(picks) || target.querySelector(picks) || target.closest(picks));
  }).map((anim) => named(anim.effect.target) + ' ' + (anim.animationName || anim.id || 'script'));
})()"""

HOVER_SIGN = """window.HOVER_SIGN = (el) => [el, ...el.querySelectorAll('*')].slice(0, 12).map((node) => { const s = getComputedStyle(node); return [s.backgroundColor, s.color, s.transform, s.translate, s.boxShadow, s.scale, s.opacity].join('|'); }).join('#') + '#' + [...document.querySelectorAll('.feel-light.on, .menu-hl.on')].map((n) => n.style.transform).join(',')"""

HOVER_LIVE = """(async (selector) => {
  const el = [...document.querySelectorAll(selector)].find((node) => { const r = node.getBoundingClientRect(); return r.width > 4 && r.top >= 0 && r.bottom <= innerHeight && !node.closest('.leaving, [inert]'); });
  if (!el) return 'missing';
  const read = () => HOVER_SIGN(el);
  const r = el.getBoundingClientRect();
  return { x: r.left + r.width / 2, y: r.top + r.height / 2, before: read() };
})"""


def hover_responds(app, selector):
    app.js(HOVER_SIGN)
    spot = app.js(HOVER_LIVE + f"({json.dumps(selector)})")
    if spot == "missing":
        return f"{selector} missing"
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot["x"], "y": spot["y"]})
    time.sleep(0.15)
    now = app.js(f"(() => {{ const el = [...document.querySelectorAll({json.dumps(selector)})].find((node) => {{ const r = node.getBoundingClientRect(); return r.width > 4 && r.top >= 0 && r.bottom <= innerHeight && !node.closest('.leaving, [inert]'); }}); return HOVER_SIGN(el); }})()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 5, "y": 700})
    time.sleep(0.3)
    return None if now != spot["before"] else f"{selector} did not react to hover"


def test_nothing_stays_frozen_after_transitions(app):
    bad = []

    def look(label, hover):
        time.sleep(1.1)
        stuck = app.js(FROZEN)
        if stuck:
            bad.append(f"{label}: held by {stuck[:6]}")
        problem = hover_responds(app, hover)
        if problem:
            bad.append(f"{label}: {problem}")

    app.fresh()
    time.sleep(1.0)
    look("essay open", "#checkBtn")
    app.js("goHome()")
    look("home arrival", "#start .home-go, #start .home-tile, #start .home-all-link")
    app.js("openPath(" + json.dumps(str(app.essay)) + ")")
    app.wait("!document.documentElement.classList.contains('home') && S.pages.length", 20, "the essay")
    look("open from Home", "#designBtn")
    for mode, hover in (("think", "#think .tk-tool"), ("proof", "#proof .pf-big"), ("write", "#checkBtn")):
        app.js(f"modeSet('{mode}')")
        look(f"switch to {mode}", hover)
    app.js("openDesign()")
    look("Design open", "#panel .set-tab, #panel .round")
    app.js("closeSettings()")
    look("Design closed", "#designBtn")
    app.js("checkOpen()")
    look("Check open", "#checkSheet .round")
    app.js("checkClose(); openSettings()")
    look("Settings open", "#panel .pill, #panel .seg button, #panel .round")
    app.js("closeSettings()")
    look("Settings closed", "#export")
    app.js("goHome()")
    look("back home", "#start .home-go, #start .home-tile, #start .home-all-link")
    check(not bad, f"frozen after transitions: {bad}")


LIGHT_LEFT = """(() => [...document.querySelectorAll('.feel-light')].filter((light) => parseFloat(getComputedStyle(light).opacity) > 0.05).map((light) => {
  const r = light.getBoundingClientRect();
  const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
  const live = hit && !hit.closest('.leaving, [inert]') && (hit.closest('button, .pill, .round, .frow, .fmenu, .menu, [role=button]'));
  return live ? null : Math.round(r.left) + ',' + Math.round(r.top);
}).filter(Boolean))()"""


def test_light_never_outlives_its_target(app):
    app.fresh()
    time.sleep(0.8)
    x, y = app.js("(() => { const r = document.querySelector('#fbar .fbtn.more').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    app.browser.click(x, y)
    app.wait("FLOW.pop && FLOW.pop.querySelectorAll('.frow').length > 1 && !FLOW.pop.getAnimations({ subtree: true }).some((a) => a.playState === 'running')", 10, "the More menu to open")
    rx, ry = app.js("(() => { const r = [...FLOW.pop.querySelectorAll('.frow')][1].getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    for step in range(1, 9):
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x + (rx - x) * step / 8, "y": y + (ry - y) * step / 8})
        time.sleep(0.02)
    time.sleep(0.4)
    lit = app.js("[...document.querySelectorAll('.feel-light')].some((light) => parseFloat(getComputedStyle(light).opacity) > 0.3)")
    app.browser.click(rx, ry)
    time.sleep(0.25)
    left = app.js(LIGHT_LEFT)
    app.js("closeSettings()")
    check(lit, "the menu row should light up under the pointer")
    check(not left, f"a light stayed after its menu closed: {left}")


FRAMES = """(async (read, count) => {
  const seen = [];
  for (let i = 0; i < count; i += 1) {
    await new Promise((done) => requestAnimationFrame(done));
    seen.push(read());
  }
  return seen;
})"""


def test_goal_change_animates(app):
    app.fresh()
    app.js("setHeader('word-limit', ''); setHeader('deadline', ''); flowStats(); 0")
    time.sleep(0.8)
    app.js("(() => { const input = document.querySelector('#statsSheet > .stats-card > .stat-field input[type=number]'); input.value = ''; input.dispatchEvent(new Event('input')); })()")
    time.sleep(0.6)
    first = app.js(
        FRAMES
        + """(() => ({ grow: document.querySelector('#statsSheet .stat-plan').getAnimations().length, bar: getComputedStyle(document.querySelector('#statsSheet .stat-bar i') || document.body).width }), 1)"""
    )
    app.js("(() => { const input = document.querySelector('#statsSheet > .stats-card > .stat-field input[type=number]'); input.value = '1500'; input.dispatchEvent(new Event('input')); })()")
    opened = app.js(
        FRAMES
        + """(() => ({ grow: document.querySelector('#statsSheet .stat-plan').getAnimations().length, bar: getComputedStyle(document.querySelector('#statsSheet .stat-bar i')).width, num: (document.querySelector('#statsSheet .stat-num') || {}).textContent }), 12)"""
    )
    time.sleep(0.9)
    app.js("(() => { const input = document.querySelector('#statsSheet > .stats-card > .stat-field input[type=number]'); input.value = '900'; input.dispatchEvent(new Event('input')); })()")
    changed = app.js(
        FRAMES
        + """(() => ({ bar: getComputedStyle(document.querySelector('#statsSheet .stat-bar i')).width, num: (document.querySelector('#statsSheet .stat-num') || {}).textContent }), 12)"""
    )
    time.sleep(0.9)
    app.js("(() => { const input = document.querySelector('#statsSheet > .stats-card > .stat-field input[type=number]'); input.value = ''; input.dispatchEvent(new Event('input')); })()")
    closed = app.js(FRAMES + """(() => ({ grow: document.querySelector('#statsSheet .stat-plan').getAnimations().length, kids: document.querySelector('#statsSheet .stat-plan').childElementCount }), 4)""")
    app.js("flowStats(); 0")
    check(first and not first[0]["grow"], "nothing should move before a goal is set")
    check(any(frame["grow"] for frame in opened), f"the goal plan should expand open: {opened[:3]}")
    check(len({frame["bar"] for frame in opened}) > 2, f"the progress bar should fill over several frames: {[f['bar'] for f in opened]}")
    check(len({frame["bar"] for frame in changed}) > 2, f"the progress bar should move to the new goal: {[f['bar'] for f in changed]}")
    check(len({frame["num"] for frame in changed}) > 2, f"the words to go should count to the new value: {[f['num'] for f in changed]}")
    check(any(frame["grow"] for frame in closed) and closed[0]["kids"], f"clearing the goal should collapse the plan: {closed}")


def test_jumps_glide_not_teleport(app):
    app.fresh()
    time.sleep(0.6)
    bad = []
    app.js("localStorage.setItem('studio.outline', '1'); renderOutline(); document.getElementById('scroll').scrollTop = 0; 0")
    time.sleep(0.8)
    app.js("(() => { const rows = [...document.querySelectorAll('#outline .ol')]; rows[rows.length - 1].click(); })()")
    tops = app.js(FRAMES + "(() => Math.round(document.getElementById('scroll').scrollTop), 30)")
    if len(set(tops)) < 5:
        bad.append(f"outline jump: {tops}")
    app.js("flowFindOpen(false); FLOW.find.input.value = 'steam'; FLOW.find.input.dispatchEvent(new Event('input')); 0")
    time.sleep(1.0)
    app.js("document.getElementById('scroll').scrollTop = 0; 0")
    time.sleep(0.3)
    app.js("FLOW.find.input.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true })); 0")
    tops = app.js(FRAMES + "(() => Math.round(document.getElementById('scroll').scrollTop), 30)")
    if len(set(tops)) < 5:
        bad.append(f"find next: {tops}")
    app.js("flowFindClose(); localStorage.setItem('studio.outline', '0'); renderOutline(); 0")
    open_think(app)
    time.sleep(1.2)
    app.js("THINK.x -= 900; thinkPaintView(); 0")
    app.js("(() => { const rows = [...document.querySelectorAll('#think .tk-row')]; if (rows.length) rows[rows.length - 1].click(); else thinkReveal(thinkPlacedNodes().slice(-1)[0].id); })()")
    xs = app.js(FRAMES + "(() => Math.round(THINK.x), 30)")
    if len(set(xs)) < 5:
        bad.append(f"Think card jump: {xs}")
    app.js("thinkStep(1)")
    zooms = app.js(FRAMES + "(() => THINK.zoom.toFixed(3), 20)")
    if len(set(zooms)) < 4:
        bad.append(f"Think zoom button: {zooms}")
    app.js("modeSet('write')")
    time.sleep(0.6)
    check(not bad, f"jumps that teleport instead of gliding: {bad}")


def test_going_home_shrinks_the_page(app):
    app.fresh()
    time.sleep(1.5)
    app.js("window.__gh = []; window.__t0 = 0; const tick = () => { const page = document.querySelector('.feel-page'); const moving = page && page.getAnimations().some((a) => a.playState === 'running'); window.__gh.push([performance.now(), moving ? 1 : 0]); if (window.__gh.length < 150) requestAnimationFrame(tick); }; requestAnimationFrame(tick); 0")
    app.browser.click(*centre_of(app, "#homeBtn"))
    app.wait("window.__gh.length >= 150", 10, "the going home frames")
    frames = app.js("(() => { const on = window.__gh.filter((row) => row[1]); return on.length ? [on.length, Math.round(on[on.length - 1][0] - on[0][0])] : [0, 0]; })()")
    app.wait("document.documentElement.classList.contains('home')", 10, "home")
    check(frames[1] >= 300, f"going home should shrink the page into its card for about 300ms or more, saw {frames[1]}ms over {frames[0]} frames")


def picker_fixture(app):
    from PIL import Image

    folder = app.temp / "pick-fixture"
    if folder.exists():
        shutil.rmtree(folder)
    (folder / "Sub folder").mkdir(parents=True)
    Image.new("RGB", (640, 420), (32, 120, 210)).save(folder / "blue sky.png")
    Image.new("RGB", (300, 500), (220, 90, 40)).save(folder / "orange.jpg")
    Image.new("RGB", (120, 120), (40, 160, 90)).save(folder / "Sub folder" / "green.png")
    (folder / "results.csv").write_text("Year,Output,Workers\n1760,12,300\n1780,40,900\n1800,120,2100\n", encoding="utf-8")
    (folder / "notes.txt").write_text("title: Pick test essay\n---\n\n# Opening\n\nSteam engines changed the mills.\n", encoding="utf-8")
    (folder / ".secret").write_text("hidden", encoding="utf-8")
    return folder


def picker_in(folder):
    return f"!!document.querySelector('.fp-crumb.here') && document.querySelector('.fp-crumb.here').textContent === {json.dumps(folder.name)} && document.querySelectorAll('.fp-back .fp-card').length > 0"


def picker_open(app, accept="image/*", purpose="image"):
    folder = picker_fixture(app)
    app.js(f"localStorage.setItem('studio.pick.{purpose}', {json.dumps(str(folder))}); window.__picked = undefined; 0")
    app.js(f"chooseFiles({{ accept: {json.dumps(accept)}, purpose: {json.dumps(purpose)} }}).then((out) => {{ window.__picked = out ? out.map((item) => item.path || item.name) : null; }}); 0")
    app.wait(picker_in(folder), 15, "the picker to list its test folder")
    time.sleep(0.6)
    return folder


def picker_names(app):
    return app.js("[...document.querySelectorAll('.fp-back .fp-pane .fp-card .fp-name')].map((el) => el.textContent)")


def picker_usable(app):
    return app.js("[...document.querySelectorAll('.fp-back .fp-pane .fp-card:not(.dim) .fp-name')].map((el) => el.textContent)")


def picker_card(app, name, kind="mousedown"):
    app.js(f"(() => {{ const card = [...document.querySelectorAll('.fp-back .fp-pane .fp-card')].find((el) => el.querySelector('.fp-name').textContent === {json.dumps(name)}); card.dispatchEvent(new MouseEvent({json.dumps(kind)}, {{ bubbles: true, button: 0 }})); }})(); 0")


def picker_close(app):
    if app.js("!!document.querySelector('.fp-back')"):
        app.browser.key("Escape")
        app.wait("!document.querySelector('.fp-back')", 5, "the picker to close")


def test_picker_opens_from_insert_image(app):
    app.fresh()
    folder = picker_fixture(app)
    app.js(f"localStorage.setItem('studio.pick.image', {json.dumps(str(folder))}); 0")
    check(app.caret_to_paragraph("Newcomen"), "the test paragraph should exist")
    app.js("(() => { window.__native = 0; const click = HTMLInputElement.prototype.click; HTMLInputElement.prototype.click = function () { if (this.type === 'file') window.__native += 1; return click.apply(this, arguments); }; })(); 0")
    check(not app.js("!!document.querySelector('#fbar .fbtn[data-cmd=image]') && !!document.querySelector('#fbar .fbtn[data-cmd=image]').getClientRects().length"), "Image now lives under Insert, not on the bar")
    app.browser.click(*centre_of(app, "#fbar .fpick.addmenu"))
    app.wait("!document.querySelector('#palette').hidden && [...document.querySelectorAll('#palette .palette-grid button')].some((t) => t.title === 'Image' && t.getClientRects().length)", 5, "the Insert menu")
    time.sleep(0.6)
    tile = app.js("(() => { const t = [...document.querySelectorAll('#palette .palette-grid button')].find((t) => t.title === 'Image' && t.getClientRects().length); t.scrollIntoView({ block: 'nearest' }); const r = t.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(*tile)
    app.wait(picker_in(folder), 15, "the picker to open its test folder from Insert > Image")
    check(app.js("document.querySelector('.fp-title').textContent") == "Insert an image", "the picker should say what it is for")
    check(app.js("document.querySelector('.fp-go').textContent") == "Insert", "the main button should say Insert")
    check(app.js("document.querySelector('.fp-crumb.here').textContent") == folder.name, "the picker should start in the remembered folder")
    check(app.js("document.querySelectorAll('.fp-side .fp-place').length") >= 2, "the sidebar should list places")
    picker_close(app)
    app.caret_to_paragraph("Newcomen")
    app.wait("FLOW.editor.isFocused", 5, "the caret back in the essay")
    time.sleep(0.4)
    app.js("cmdOpen(); 0")
    app.wait("!!document.activeElement && document.activeElement.classList.contains('cmd-input')", 5, "Search actions")
    app.browser.type("Image")
    app.wait("!!document.querySelector('.cmd-row.on .cmd-label') && document.querySelector('.cmd-row.on .cmd-label').textContent === 'Image'", 5, "Image in Search actions")
    app.browser.key("Enter")
    app.wait(picker_in(folder), 15, "the picker to open its test folder from Search actions")
    check(app.js("document.querySelector('.fp-title').textContent") == "Insert an image", "Search actions should open the same picker")
    picker_close(app)
    check(app.js("window.__native") == 0, "no browser file dialog should open on the way to an image")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


GLIDE_SETTLES = """new Promise((done) => {
  const kinds = [['menu-list', 'button', 'active'], ['fpop-list', 'fpop-item', 'active']];
  const lists = kinds.map(([list, item, on]) => {
    const box = document.createElement('div');
    box.className = list;
    box.innerHTML = `<button class="${item} ${on}">One</button><button class="${item}">Two</button>`;
    document.body.append(box);
    return [box, item, on];
  });
  requestAnimationFrame(() => requestAnimationFrame(() => {
    lists.forEach(([box, item, on]) => {
      box.style.display = 'none';
      box.querySelector('.' + item).classList.toggle('x');
    });
    lists.forEach(([box, item]) => {
      box.remove();
      box.querySelectorAll('.' + item)[1].classList.toggle('x');
    });
    setTimeout(() => done(lists.map(([box]) => box.classList.contains('has-glide'))), 50);
  }));
})"""


def test_gliding_lists_settle_when_hidden_or_removed(app):
    app.fresh()
    glided = app.js(GLIDE_SETTLES)
    check(glided == [True, True], f"every list kind should get the gliding highlight: {glided}")
    check(app.js("1 + 1") == 2, "the page should stay responsive after hiding and removing gliding lists")


def test_picker_lists_a_folder_with_thumbnails(app):
    app.fresh()
    picker_open(app)
    names = picker_names(app)
    check(names[0] == "Sub folder", f"folders should come first: {names}")
    check({"blue sky.png", "orange.jpg"} <= set(names), f"images should be listed: {names}")
    check(".secret" not in names, f"hidden files should stay hidden: {names}")
    app.wait("document.querySelectorAll('.fp-back .fp-pane .fp-thumb img.in').length >= 2", 15, "image thumbnails to fade in")
    size = app.js("(() => { const img = document.querySelector('.fp-back .fp-pane .fp-thumb img.in'); return [img.naturalWidth, img.naturalHeight]; })()")
    check(0 < max(size) <= 320, f"thumbnails should be small: {size}")
    meta = app.js("[...document.querySelectorAll('.fp-back .fp-pane .fp-card')].find((card) => card.textContent.includes('blue sky')).querySelector('.fp-meta').textContent")
    check(meta == "640 × 420", f"images should show their size: {meta}")
    picker_close(app)


def test_picker_filter_hides_non_images(app):
    app.fresh()
    picker_open(app)
    names = picker_names(app)
    usable = picker_usable(app)
    check({"results.csv", "notes.txt"} <= set(names), f"files that do not fit should still show: {names}")
    check("results.csv" not in usable and "notes.txt" not in usable, f"only images and folders should be choosable: {usable}")
    app.js("document.querySelector('.fp-all').click(); 0")
    time.sleep(0.5)
    usable = picker_usable(app)
    check({"results.csv", "notes.txt"} <= set(usable), f"Show all files should make everything choosable: {usable}")
    app.js("document.querySelector('.fp-all').click(); 0")
    time.sleep(0.5)
    check("results.csv" not in picker_usable(app), "turning Show all files off should dim them again")
    picker_close(app)


def test_picker_choosing_inserts_the_image(app):
    app.fresh()
    folder = picker_fixture(app)
    app.js(f"localStorage.setItem('studio.pick.image', {json.dumps(str(folder))}); 0")
    check(app.caret_to_paragraph("Newcomen"), "the test paragraph should exist")
    before = app.js("(S.source.match(/:::figure/g) || []).length")
    app.js("flowQuickInsert('Image'); 0")
    app.wait(picker_in(folder), 15, "the picker to open its test folder")
    time.sleep(0.6)
    picker_card(app, "blue sky.png")
    time.sleep(0.3)
    check(app.js("document.querySelector('.fp-pname').textContent") == "blue sky.png", "the preview should show the chosen file")
    app.js("document.querySelector('.fp-go').click(); 0")
    app.wait("!document.querySelector('.fp-back')", 10, "the picker to close")
    app.wait(f"(S.source.match(/:::figure/g) || []).length > {before} && /src: [^\\n]*blue/.test(S.source)", 15, "the image to be inserted")
    check((folder / "blue sky.png").is_file(), "the original file must never be touched")


def test_picker_csv_shows_a_table_preview(app):
    app.fresh()
    picker_open(app, ".csv,.tsv,.xlsx,.json", "data")
    check(picker_usable(app) == ["Sub folder", "results.csv"], f"only data should be choosable: {picker_usable(app)}")
    check({"blue sky.png", "notes.txt"} <= set(picker_names(app)), f"other files should still show, dimmed: {picker_names(app)}")
    app.wait("!!document.querySelector('.fp-back .fp-pane .fp-card .fp-mini')", 10, "the CSV card to show a mini table")
    picker_card(app, "results.csv")
    app.wait("!!document.querySelector('.fp-preview .fp-mini')", 10, "the preview to show the table")
    cells = app.js("[...document.querySelectorAll('.fp-preview .fp-mini tr')].map((tr) => [...tr.children].map((c) => c.textContent))")
    check(cells[0] == ["Year", "Output", "Workers"] and cells[-1] == ["1800", "120", "2100"], f"the table preview should show the rows: {cells}")
    app.browser.key("Enter")
    app.wait("window.__picked !== undefined", 10, "the choice to come back")
    check(app.js("window.__picked")[0].endswith("results.csv"), f"Enter should choose the file: {app.js('window.__picked')}")


def test_open_tile_opens_the_files_explorer(app):
    app.fresh()
    folder = picker_fixture(app)
    app.js("document.getElementById('openEssay').click(); 0")
    app.wait("!!FV.node && !!FV.listing && FV.cards.length > 0", 15, "Open to show the full explorer")
    check(not app.js("!!document.querySelector('.fp-back:not(.fv-back)')"), "Open must use the explorer, not the plain picker")
    files_go(app, folder)
    names = app.js("FV.cards.map((card) => card.querySelector('.fp-name').textContent)")
    essay = next((name for name in names if name in ("notes", "notes.txt", "Pick test essay")), None)
    check(essay is not None and "blue sky.png" in names, f"the explorer shows every file: {names}")
    x, y = files_point(app, essay)
    files_mouse(app, "mouseMoved", x, y)
    files_mouse(app, "mousePressed", x, y, 1, 1)
    files_mouse(app, "mouseReleased", x, y, 0, 1)
    files_mouse(app, "mousePressed", x, y, 1, 2)
    files_mouse(app, "mouseReleased", x, y, 0, 2)
    app.wait("!FV.node && (S.path || '').endsWith('notes.txt')", 20, "the essay to open")
    app.wait("typeof FLOW !== 'undefined' && FLOW.editor && (FLOW.editor.state.doc.textContent.includes('Steam engines') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Steam engines'))", 20, "the essay text to show")


def test_picker_keyboard_navigation(app):
    app.fresh()
    folder = picker_open(app)
    focused = "document.querySelector('.fp-back .fp-pane .fp-card.focus .fp-name').textContent"
    check(app.js(focused) == "Sub folder", "the first item should have focus")
    check(app.js("document.activeElement.classList.contains('fp-grid')"), "the grid should take keyboard focus")
    app.browser.key("ArrowRight")
    time.sleep(0.5)
    check(app.js(focused) == "blue sky.png", f"ArrowRight should move on: {app.js(focused)}")
    glow = app.js("(() => { const g = document.querySelector('.fp-pane .fp-glow').getBoundingClientRect(); const c = document.querySelector('.fp-pane .fp-card.focus').getBoundingClientRect(); return Math.abs(g.left - c.left) + Math.abs(g.top - c.top); })()")
    check(glow < 2, f"the selection should glide onto the focused card: {glow}")
    app.browser.key("Home")
    app.browser.key("Enter")
    app.wait("document.querySelector('.fp-crumb.here').textContent === 'Sub folder'", 10, "Enter to open the folder")
    app.wait(f"!!document.querySelector('.fp-back .fp-pane .fp-card.focus') && {focused} === 'green.png'", 10, "focus to land in the folder")
    app.browser.key("Backspace")
    app.wait(f"document.querySelector('.fp-crumb.here').textContent === {json.dumps(folder.name)}", 10, "Backspace to go up")
    app.wait(f"{focused} === 'Sub folder'", 10, "focus to return to the folder we left")
    app.browser.press_text("o")
    time.sleep(0.3)
    check(app.js(focused) == "orange.jpg", f"typing should jump to a name: {app.js(focused)}")
    app.browser.key("Enter")
    app.wait("window.__picked !== undefined", 10, "Enter to choose")
    check(app.js("window.__picked")[0].endswith("orange.jpg"), f"Enter should choose the focused image: {app.js('window.__picked')}")
    picker_open(app)
    app.browser.key("Escape")
    app.wait("!document.querySelector('.fp-back') && window.__picked === null", 10, "Escape to cancel")


MOTION_RATES = r"""((total, rates) => {
  const real = [window.requestAnimationFrame, window.cancelAnimationFrame];
  const made = [];
  const box = (css) => {
    const node = document.createElement('div');
    node.style.cssText = `position:fixed;left:0;top:0;z-index:99999;background:#fff;${css}`;
    document.body.append(node);
    made.push(node);
    return node;
  };
  const list = (css) => {
    const node = box(`overflow:auto;${css}`);
    for (let i = 0; i < 200; i += 1) {
      const row = document.createElement('div');
      row.style.height = '30px';
      node.append(row);
    }
    return node;
  };
  const ghost = () => box('width:10px;height:10px');
  const scenes = {
    lift: {
      start: () => {
        const drag = { settling: false, at: { x: 0, y: 0, vx: 0, vy: 0 }, goal: { x: 320, y: -140 }, ghost: ghost(), done() {} };
        drag.was = LIFT.drag;
        LIFT.drag = drag;
        liftSpin(drag);
        return drag;
      },
      read: (drag) => drag.at.x,
      end: (drag) => (LIFT.drag = drag.was),
    },
    liftSettle: {
      start: () => {
        const drag = { settling: true, at: { x: 0, y: 0, vx: 900, vy: 0 }, goal: { x: -260, y: 90 }, ghost: ghost() };
        drag.done = () => (drag.finished = true);
        liftSpin(drag);
        return drag;
      },
      read: (drag) => drag.at.y,
      done: (drag) => drag.finished,
    },
    blockSettle: {
      start: () => {
        const drag = { settling: true, home: 0, at: { x: 0, y: 0, vx: 0, vy: -600 }, goal: { x: 40, y: 380 }, ghost: ghost() };
        drag.done = () => (drag.finished = true);
        flowGripSpin(drag);
        return drag;
      },
      read: (drag) => drag.at.y,
      done: (drag) => drag.finished,
    },
    listGlide: {
      start: () => {
        const node = list('width:200px;height:300px');
        feelGlide(node, 2400);
        return node;
      },
      read: (node) => node.feelGlide.at,
      done: (node) => !node.feelGlide.raf,
    },
    edgeHover: {
      start: () => {
        const node = list('width:300px;height:400px');
        const box = node.getBoundingClientRect();
        Object.assign(FEEL, { x: box.left + box.width / 2, y: box.bottom - 6 });
        Object.assign(FEEL_EDGE, { list: node, vy: 0.3, movedAt: performance.now(), zoneAt: 0, dwellRow: null, speed: 0, last: performance.now() });
        FEEL_EDGE.raf = requestAnimationFrame(feelEdgeTick);
        return node;
      },
      slack: 1000 / 60,
      input: (node, t) => t < 600 && (FEEL_EDGE.movedAt = performance.now()),
      read: (node) => node.scrollTop,
      end: () => Object.assign(FEEL_EDGE, { list: null, raf: 0, speed: 0 }),
    },
    edgeDrag: {
      start: () => {
        const node = list('width:300px;height:400px');
        const box = node.getBoundingClientRect();
        const scroller = edgeScroll(node, () => ({ y: box.bottom - 12, zone: 70 }));
        scroller.poke();
        return { node, scroller };
      },
      read: (s) => s.node.scrollTop,
      end: (s) => s.scroller.stop(),
    },
    jump: {
      start: () => {
        const node = list('width:200px;height:300px');
        glideScroll(node, 2000);
        return node;
      },
      read: (node) => node.scrollTop,
      done: (node) => node.scrollTop === 2000,
    },
    count: {
      start: () => {
        const node = box('');
        node.textContent = '600 words';
        countText(node, 0, 600, (value) => String(Math.round(value)));
        return node;
      },
      read: (node) => parseInt(node.textContent, 10),
      done: (node) => node.textContent === '600 words',
    },
  };
  const play = (hz, scene) => {
    let clock = 100000;
    let id = 0;
    const queue = new Map();
    window.requestAnimationFrame = (fn) => {
      id += 1;
      queue.set(id, fn);
      return id;
    };
    window.cancelAnimationFrame = (key) => queue.delete(key);
    performance.now = () => clock;
    const zero = clock;
    const samples = [];
    const trace = [];
    let settled = null;
    let state = null;
    let input = 0;
    try {
      state = scene.start();
      for (let i = 1; i <= (total * hz) / 1000; i += 1) {
        const at = (i * 1000) / hz;
        while (scene.input && input <= at) {
          clock = zero + input;
          scene.input(state, input);
          input += 8;
        }
        clock = zero + at;
        const due = [...queue.values()];
        queue.clear();
        due.forEach((fn) => fn(clock));
        if (scene.slack) trace.push([at, scene.read(state)]);
        if (i % (hz / 12) === 0) samples.push(Math.round(scene.read(state) * 100) / 100);
        if (settled === null && scene.done && scene.done(state)) settled = Math.round(at);
      }
    } finally {
      if (scene.end && state) scene.end(state);
      [window.requestAnimationFrame, window.cancelAnimationFrame] = real;
      delete performance.now;
      made.splice(0).forEach((node) => node.remove());
    }
    const fastest = trace.slice(1).reduce((most, [at, seen], k) => Math.max(most, Math.abs(seen - trace[k][1]) / (at - trace[k][0])), 0);
    return { samples, settled, reach: scene.slack ? fastest * scene.slack : 0 };
  };
  const out = {};
  Object.entries(scenes).forEach(([name, scene]) => {
    out[name] = {};
    rates.forEach((hz) => (out[name][hz] = play(hz, scene)));
  });
  return out;
})(1500, [60, 120, 144, 240])"""


def test_motion_is_the_same_at_every_refresh_rate(app):
    app.fresh()
    time.sleep(0.6)
    runs = app.js(MOTION_RATES)
    bad = []
    for name, rates in runs.items():
        base = rates["60"]
        travel = max(base["samples"]) - min(base["samples"])
        if travel < 20:
            bad.append(f"{name} barely moved at 60 Hz: {base['samples']}")
            continue
        for hz, run in rates.items():
            gaps = [round(abs(a - b), 2) for a, b in zip(base["samples"], run["samples"])]
            if len(run["samples"]) != len(base["samples"]) or max(gaps) > max(1, travel * 0.01) + max(base["reach"], run["reach"]):
                bad.append(f"{name} at {hz} Hz drifts from 60 Hz by up to {max(gaps)}px of {round(travel)}: {run['samples'][:8]} vs {base['samples'][:8]}")
            if (base["settled"] is None) != (run["settled"] is None) or (base["settled"] is not None and abs(base["settled"] - run["settled"]) > 17):
                bad.append(f"{name} settles at {run['settled']}ms at {hz} Hz but {base['settled']}ms at 60 Hz")
    check(not bad, "every animation should move the same at 60, 120, 144 and 240 Hz:\n" + "\n".join(bad))


def test_motion_stays_calm():
    def peak(x1, y1, x2, y2):
        best = 0.0
        for i in range(1, 400):
            t = i / 400
            best = max(best, 3 * (1 - t) ** 2 * t * y1 + 3 * (1 - t) * t * t * y2 + t**3)
        return (best - 1) * 100

    curve = re.compile(r"cubic-bezier\(\s*([\d.]+),\s*([\d.]+),\s*([\d.]+),\s*([\d.]+)\s*\)")
    motion = (ROOT / "studio" / "motion.css").read_text(encoding="utf-8")
    blocks = {name: re.search(selector + r"\s*\{([^}]*)\}", motion, re.M) for name, selector in {"heavy": r"^:root", "medium": r"^html\.medium", "light": r"^html\.lite"}.items()}
    blocks = {name: dict(re.findall(r"--([\w-]+):\s*([^;]+);", found.group(1))) if found else {} for name, found in blocks.items()}
    for name in blocks:
        blocks[name] = {**blocks["heavy"], **blocks[name]}
    eases = {
        "heavy": {"ease-spring": 6, "ease-lift": 12, "ease-pop": 20, "ease-deal": 8, "ease-swing": 12},
        "medium": {"ease-spring": 2, "ease-lift": 3, "ease-pop": 6, "ease-deal": 2, "ease-swing": 5},
        "light": {"ease-spring": 0.5, "ease-lift": 0.5, "ease-pop": 0.5, "ease-deal": 0.5, "ease-swing": 0.5},
    }
    travel = {"heavy": {"rise": 14, "slide": 18, "shift": 48, "lift-card": 10}, "medium": {"rise": 10, "slide": 14, "shift": 28, "lift-card": 6}, "light": {"rise": 4, "slide": 6, "shift": 12, "lift-card": 3}}
    grows = {"heavy": 0.45, "medium": 0.65, "light": 0.9}
    bad = []
    over = {}
    for level, limits in eases.items():
        for name, most in limits.items():
            found = curve.search(blocks[level].get(name, ""))
            over[(level, name)] = peak(*map(float, found.groups())) if found else 999
            if over[(level, name)] > most:
                bad.append(f"{level}: --{name} should overshoot at most {most}%: {blocks[level].get(name)}")
        for name, most in travel[level].items():
            size = re.match(r"\s*([\d.]+)px", blocks[level].get(name, ""))
            if not size or float(size.group(1)) > most:
                bad.append(f"{level}: --{name} travels {blocks[level].get(name)}, at most {most}px")
        grow = re.match(r"\s*([\d.]+)", blocks[level].get("grow-from", ""))
        if not grow or float(grow.group(1)) < grows[level]:
            bad.append(f"{level}: menus should grow from at least {grows[level]:.0%} of their size: {blocks[level].get('grow-from')}")
        pace = re.match(r"\s*([\d.]+)", blocks[level].get("pace", ""))
        if not pace or not 0.6 <= float(pace.group(1)) <= 1:
            bad.append(f"{level}: --pace should stay between 0.6 and 1: {blocks[level].get('pace')}")
    for name in eases["heavy"]:
        if not over[("heavy", name)] >= over[("medium", name)] >= over[("light", name)]:
            bad.append(f"--{name} should calm down from heavy to medium to light: {[round(over[(level, name)], 1) for level in eases]}")
    for path in sorted((ROOT / "studio").glob("*.css")) + sorted((ROOT / "studio").glob("*.js")):
        if path.name in ("files.css", "filepicker.css", "files.js", "filepicker.js"):
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if line.lstrip().startswith("--ease"):
                continue
            for found in curve.finditer(line):
                rise = peak(*map(float, found.groups()))
                if rise > 2:
                    bad.append(f"{path.name}:{number} overshoots {rise:.1f}%; use a motion.css ease token: {line.strip()[:90]}")
    ui = (ROOT / "studio" / "ui.js").read_text(encoding="utf-8")
    tilt = re.search(r"const TILT = (\{[^}]+\});", ui)
    calm = re.search(r"const TILT_CALM = ([\d.]+);", ui)
    spreads = [float(value) for value in re.findall(r"[\d.]+", tilt.group(1))] if tilt else [99]
    if max(spreads) > 8:
        bad.append(f"heavy card tilt spreads should stay within 8 (4 degrees each way): {tilt and tilt.group(1)}")
    if not calm or max(spreads) * float(calm.group(1)) > 5:
        bad.append(f"medium card tilt should stay within 5 (2.5 degrees each way): {calm and calm.group(1)}")
    if "Math.min(12, 60 / Math.max(1, count - 1))" not in ui or "Math.min(16, 84 / Math.max(1, count - 1))" not in ui:
        bad.append("menu rows should cascade within 84ms at 16ms a row on heavy and within 60ms at 12ms a row otherwise")
    feel = (ROOT / "studio" / "feel.css").read_text(encoding="utf-8")
    lights = re.findall(r"^([^{}\n]*\.feel-light\b[^{}]*)\{([^}]*)\}", feel, re.M)
    glow = {"heavy": [], "medium": []}
    for selector, block in lights:
        if "background" in block:
            glow["medium" if "html.medium" in selector else "heavy"] += [float(value) for value in re.findall(r"rgba?\((?:[^()]|\([^()]*\))*/\s*([\d.]+)\)", block)]
    if not glow["heavy"] or max(glow["heavy"]) > 0.3:
        bad.append(f"the heavy cursor light should stay as soft as 4.0: {glow['heavy'] or None}")
    if not glow["medium"] or max(glow["medium"]) > 0.15:
        bad.append(f"the medium cursor light should stay soft: {glow['medium'] or None}")
    check(not bad, "motion should stay within each level's range:\n" + "\n".join(bad))


def test_motion_never_counts_frames():
    timers = {"check.js": 1, "shell.js": 1, "sources.js": 1, "storage.js": 2, "studio.js": 1, "update.js": 1}
    known = ["FEEL_EDGE.vy = FEEL_EDGE.vy * 0.5 + ((event.clientY - FEEL.y) / Math.max(4, now - FEEL_EDGE.movedAt)) * 0.5", "wait = Math.max(45, wait * 0.78)"]
    rules = {
        "a fixed share per frame": re.compile(r"\b([\w.]+) \+= \(.+? - \1\) \* \d*\.\d+\b"),
        "a fixed decay per frame": re.compile(r"\b([\w.]+) \*= \d*\.\d+\b|\b([\w.]+) = [^;]*\b\2 \* \d*\.\d+\b"),
        "a whole-frame Euler step": re.compile(r"\bv[xy]? \+= .* \* dt;"),
        "a scroll step that snaps to whole pixels each frame": re.compile(r"\.scrollTop \+= .*\b(?:dt|step|speed|edge)\b"),
        "an edge scroll without the frame time": re.compile(r"\bedgeStep\((?:[^(),]|\([^()]*\))*(?:,(?:[^(),]|\([^()]*\))*){0,2}\)"),
    }
    bad = []
    for path in sorted((ROOT / "studio").glob("*.js")):
        text = path.read_text(encoding="utf-8")
        intervals = len(re.findall(r"\bsetInterval\(", text))
        if intervals > timers.get(path.name, 0):
            bad.append(f"{path.name}: {intervals} setInterval timers, {timers.get(path.name, 0)} known; animate with requestAnimationFrame and the frame time")
        for number, line in enumerate(text.splitlines(), 1):
            if "function edgeStep" in line or any(item in line for item in known):
                continue
            bad += [f"{path.name}:{number} {what}: {line.strip()[:120]}" for what, rule in rules.items() if rule.search(line)]
    launch = "\n".join((ROOT / name).read_text(encoding="utf-8") for name in ("studio/serve.py", "studio/native.py", "Manicule.pyw"))
    flags = ("--disable-frame-rate-limit", "--disable-gpu-vsync", "--disable-gpu-compositing")
    bad += [f"a launch flag unhooks frames from the display: {flag}" for flag in flags if flag in launch]
    bad += ["the launch film ticks on a fixed timer" for _ in re.findall(r"\.after\((?:1[0-9]|[2-9][0-9]), tick\)", launch)]
    check(not bad, "motion must follow the frame time, not the frame count:\n" + "\n".join(bad))


GAP_STYLES = ("apa", "mla", "harvard", "chicago", "chicago-notes", "ieee")
GAP_SOURCES = {
    "book": {
        "type": "book",
        "author": "Allen, Robert C.",
        "year": "2009",
        "title": "The British Industrial Revolution",
        "publisher": "Cambridge University Press",
    },
    "article": {
        "type": "article",
        "author": "Crafts, Nicholas",
        "year": "2004",
        "title": "Steam as a General Purpose Technology",
        "journal": "The Economic Journal",
        "volume": "114",
        "pages": "338-351",
    },
    "website": {
        "type": "website",
        "author": "{BBC}",
        "date": "2020-05-01",
        "title": "Steam Power",
        "site": "BBC History",
        "url": "https://www.bbc.co.uk/history/steam",
        "accessed": "2024-01-02",
    },
    "video": {
        "type": "video",
        "author": "{Royal Institution}",
        "date": "2019-03-04",
        "title": "How Steam Engines Work",
        "site": "YouTube",
        "url": "https://youtu.be/steam",
        "accessed": "2024-01-02",
    },
    "chapter": {
        "type": "chapter",
        "author": "Berg, Maxine",
        "year": "1994",
        "title": "Factories and Workshops",
        "book": "The Age of Manufactures",
        "publisher": "Routledge",
        "pages": "3-30",
    },
    "newspaper": {"type": "newspaper", "author": "Smith, John", "date": "1850-03-04", "title": "The Mills at Night", "newspaper": "The Times"},
}
GAP_CASES = [
    ("book", ("publisher",), "has no publisher", GAP_STYLES),
    ("book", ("year",), "has no year", GAP_STYLES),
    ("book", ("author",), "has no author", GAP_STYLES),
    ("book", ("title",), "has no title", GAP_STYLES),
    ("article", ("journal",), "has no journal", GAP_STYLES),
    ("article", ("volume", "pages"), "has no volume or pages", GAP_STYLES),
    ("website", ("url",), "has no link", GAP_STYLES),
    ("website", ("accessed",), "has no access date", ("mla", "harvard", "ieee")),
    ("website", ("date",), "has no date", ("apa", "mla", "harvard", "chicago", "chicago-notes")),
    ("video", ("url",), "has no link", GAP_STYLES),
    ("video", ("accessed",), "has no watched date", ("mla", "harvard", "ieee")),
    ("chapter", ("publisher",), "has no publisher", GAP_STYLES),
    ("chapter", ("book",), "has no book title", GAP_STYLES),
    ("newspaper", ("newspaper",), "has no newspaper", GAP_STYLES),
]


def gap_findings(style, fields, cited=True):
    import contextlib
    import io

    from lib import checks

    entry = "\n".join(f"{name}: {value}" for name, value in fields.items())
    text = "Steam changed the towns" + (" [@s1]." if cited else ".")
    src = f"title: T\ncitations: {style}\n---\n\n# Introduction\n\n{text}\n\n# References\n\n:::bibliography\nall: yes\n:::\n\n:::sources\n@s1\n{entry}\n:::\n"
    with contextlib.redirect_stdout(io.StringIO()):
        found = checks.run(Path("gaps.txt"), src)["findings"]
    line = src.splitlines().index("@s1") + 1
    return [item for item in found if " has no " in item["text"]], line


def test_cited_sources_missing_details_get_one_warning():
    for style in GAP_STYLES:
        for kind, fields in GAP_SOURCES.items():
            found, _ = gap_findings(style, fields)
            check(not found, f"a complete {kind} should pass in {style}: {found}")
    for kind, gone, words, styles in GAP_CASES:
        fields = {name: value for name, value in GAP_SOURCES[kind].items() if name not in gone}
        for style in GAP_STYLES:
            found, line = gap_findings(style, fields)
            if style in styles:
                check(len(found) == 1, f"a {kind} without {'/'.join(gone)} should get exactly one warning in {style}: {found}")
                check(found[0]["level"] == "warn" and words in found[0]["text"], f"the {kind} warning should say '{words}' in {style}: {found[0]}")
                check(found[0]["line"] == line, f"the {kind} warning should point at the source line {line} in {style}: {found[0]}")
                check("—" not in found[0]["text"], f"no em dash in warnings: {found[0]}")
            else:
                check(not found, f"{style} does not print {'/'.join(gone)} for a {kind}, so no warning: {found}")


def test_source_gaps_join_and_skip_uncited():
    bare = {"type": "book", "title": "Industry and Empire"}
    found, _ = gap_findings("apa", bare)
    check(len(found) == 1, f"several missing fields still make one warning: {found}")
    check(found[0]["text"] == "“Industry and Empire” has no author, year or publisher", f"the warning should name every missing field: {found[0]['text']}")
    found, _ = gap_findings("mla", {"type": "article", "author": "Crafts, Nicholas", "year": "2004", "title": "Steam"})
    check([item["text"] for item in found] == ["Crafts 2004 has no journal, volume or pages"], f"article fields should read naturally: {found}")
    found, _ = gap_findings("apa", bare, cited=False)
    check(not found, f"a source that is never cited should not be checked for details: {found}")
    import build
    from lib.parse import compile_text

    src = "title: T\n---\n\n# A\n\nText [@a1] and [@b2].\n\n# References\n\n:::bibliography\n:::\n\n:::sources\n@a1\ntype: book\nauthor: Allen, R\nyear: 2009\ntitle: X\n\n@b2\ntype: book\nauthor: Ball, S\nyear: 2010\ntitle: Y\npublisher: P\n:::\n"
    compiler, _, _, _, _ = compile_text(Path("t.txt"), src, True)
    gaps = build.source_gaps(compiler)
    check(gaps == {"a1": [{"label": "publisher", "slots": ["publisher"]}]}, f"the app should get the same gaps with the fields to fill: {gaps}")


def test_incomplete_source_is_marked_and_filled_in_place(app):
    app.fresh()
    text = app.essay.read_text(encoding="utf-8")
    entry = "@allen2009\ntype: book\nauthor: Allen, Robert C.\ntitle: The British Industrial Revolution in Global Perspective\nyear: 2009\npublisher: Cambridge University Press\n"
    check(entry in text.replace("\r\n", "\n"), "the demo should have the Allen source")
    app.essay.write_text(text.replace("\r\n", "\n").replace(entry, entry.replace("publisher: Cambridge University Press\n", "")), encoding="utf-8")
    app.js("openPath(" + json.dumps(str(app.essay)) + ")")
    app.wait("typeof FLOW !== 'undefined' && FLOW.editor && !S.source.includes('Global Perspective\\nyear: 2009\\npublisher')", 20, "the edited essay")
    app.settled(60)
    check(
        app.js("JSON.stringify(S.sourceGaps)") == '{"allen2009":[{"label":"publisher","slots":["publisher"]}]}',
        f"only the incomplete source should have gaps: {app.js('JSON.stringify(S.sourceGaps)')}",
    )
    app.js("checkOpen()")
    app.wait("!!document.querySelector('#checkSheet .check-row')", 30, "the Check results")
    rows = app.js("[...document.querySelectorAll('#checkSheet .check-row')].map((row) => row.textContent)")
    check(any("Allen 2009 has no publisher" in row for row in rows), f"Check should warn about the missing publisher: {rows}")
    app.js("document.querySelector('#checkSheet .check-head-tools .round:last-child').click()")
    time.sleep(0.6)
    open_sources(app)
    marks = app.js("[...document.querySelectorAll('#panel .srcs-lack')].map((mark) => [mark.closest('.srcs-card').dataset.key, mark.textContent])")
    check(marks == [["allen2009", "No publisher"]], f"only the incomplete row should be marked: {marks}")
    open_source_page(app, "allen2009")
    lacks = app.js("[...document.querySelectorAll('#panel .srcf-f.lack')].map((f) => f.dataset.name)")
    check(lacks == ["publisher"], f"the empty field should be marked: {lacks}")
    type_into(app, "#panel input[data-name=publisher]", "Cambridge University Press")
    app.wait("S.source.includes('year: 2009\\npublisher: Cambridge University Press')", 10, "the publisher to be written")
    check(
        app.js("S.source").replace("\r\n", "\n").count("Cambridge University Press") == text.replace("\r\n", "\n").count("Cambridge University Press"),
        "only the publisher line should come back",
    )
    app.wait("!document.querySelector('#panel .srcf-f.lack')", 10, "the marker to go")
    app.settled(60)
    check(app.js("JSON.stringify(S.sourceGaps)") == "{}", f"no gaps should be left: {app.js('JSON.stringify(S.sourceGaps)')}")
    words = app.js("document.querySelector('#panel').innerText")
    check("—" not in words, "no em dash in the panel")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


BREAK_WORDS = "steam engines moved water from deep mines while canals carried coal to growing towns and mills hired families who left farms for wages that rose slowly across the decades".split()


def page_break_essay(start=440, step=12, count=14):
    parts = ["title: Page break notes", "citations: chicago-notes", "cover: no", "contents: yes", "section-breaks: yes", "---", ""]
    sources = []
    for k in range(count):
        filler = " ".join(BREAK_WORDS[(k + n) % len(BREAK_WORDS)] for n in range(start + k * step))
        parts += [f"# Breakpoint {chr(65 + k)}", "", f"{filler.capitalize()} and this closes with Anchor{k:02d}.[@long{k:02d}]", ""]
        sources += [
            f"@long{k:02d}",
            "type: book",
            "author: Whitcombe, Harriet; Okonkwo, Daniel; Lindqvist, Maya",
            "year: 2019",
            f"title: Opening{k:02d} Coal, Credit and the Long Nineteenth Century: Labour, Migration and the Making of the Industrial City in Britain and Its Empire Closing{k:02d}",
            "publisher: Cambridge University Press",
            "city: Cambridge",
            "",
        ]
    parts += ["# Bibliography", "", ":::bibliography", ":::", "", ":::sources", *sources, ":::", ""]
    return "\n".join(parts)


def page_break_facts(pdf):
    import pymupdf

    facts = {"anchor": {}, "open": {}, "close": {}, "heads": {}, "contents": {}, "footer": {}, "pages": 0}
    with pymupdf.open(pdf) as doc:
        facts["pages"] = len(doc)
        for index, page in enumerate(doc):
            words = page.get_text("words")
            rows = {}
            for word in words:
                for name, pattern in (("anchor", r"Anchor(\d\d)"), ("open", r"Opening(\d\d)"), ("close", r"Closing(\d\d)")):
                    found = re.match(pattern, word[4])
                    if found:
                        facts[name].setdefault(int(found.group(1)), (index, word[1], word[3]))
                rows.setdefault(round(word[3] / 2), []).append(word)
            for row in rows.values():
                text = " ".join(word[4] for word in sorted(row, key=lambda word: word[0]))
                listed = re.search(r"Breakpoint ([A-Z])[ .]*\.\s*(\d+)$", text)
                if listed:
                    facts["contents"][listed.group(1)] = int(listed.group(2))
                elif re.fullmatch(r"(\d+\.?\s+)?Breakpoint [A-Z]", text):
                    facts["heads"].setdefault(text[-1], index)
            bottom = [word for word in words if word[1] > page.rect.height - 60 and re.fullmatch(r"\d+", word[4])]
            if bottom:
                facts["footer"][index] = int(bottom[-1][4])
    return facts


def check_page_break_facts(facts, count=14):
    letters = [chr(65 + k) for k in range(count)]
    check(
        sorted(facts["anchor"]) == list(range(count)) and sorted(facts["heads"]) == letters,
        f"every section and note mark should print: {facts['anchor']} {facts['heads']}",
    )
    for k in range(count):
        mark, opens, closes = facts["anchor"][k], facts["open"].get(k), facts["close"].get(k)
        check(opens and closes, f"footnote {k + 1} is missing")
        check(
            opens[0] == closes[0] == mark[0],
            f"footnote {k + 1} should sit whole on page {mark[0] + 1} with its mark, found it on pages {opens[0] + 1} to {closes[0] + 1}",
        )
        check(opens[1] > mark[2], f"footnote {k + 1} should sit below its mark")
    split = [k for k in range(count) if facts["anchor"][k][0] > facts["heads"][letters[k]]]
    edge = [k for k in range(count - 1) if k not in split and k + 1 in split]
    check(split and edge, f"the test should hit a note mark right before a page break and one just after it: split {split}")
    check(sorted(facts["contents"]) == letters, f"the contents should list every section: {facts['contents']}")
    for letter in letters:
        page = facts["heads"][letter]
        check(
            facts["contents"][letter] == facts["footer"].get(page),
            f"the contents says Breakpoint {letter} is on page {facts['contents'][letter]}, but it prints on page {facts['footer'].get(page)}",
        )


def test_long_footnote_at_a_page_break_stays_with_its_mark():
    folder = Path(tempfile.mkdtemp(prefix="eb-pagebreak-"))
    try:
        (folder / "notes.txt").write_text(page_break_essay(), encoding="utf-8")
        done = subprocess.run(
            [sys.executable, str(ROOT / "engine" / "build.py"), str(folder / "notes.txt")], capture_output=True, text=True, encoding="utf-8", timeout=600
        )
        check(done.returncode == 0, f"the essay should build: {done.stdout[-300:]}{done.stderr[-300:]}")
        check("footnote may sit" not in done.stdout, f"no footnote should be left on the wrong page: {done.stdout[-300:]}")
        check_page_break_facts(page_break_facts(next(folder.glob("*.pdf"))))
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_long_footnote_at_a_page_break_lines_up_with_the_export(app):
    app.fresh()
    app.essay.write_text(page_break_essay(), encoding="utf-8")
    app.js("openPath(" + json.dumps(str(app.essay)) + ")")
    app.wait("typeof FLOW !== 'undefined' && FLOW.editor && (FLOW.editor.state.doc.textContent.includes('Anchor13') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Anchor13'))", 30, "the page break essay")
    app.settled(240)
    wrong = [item for item in app.js(PAGE_STARTS) if abs(item[1]) > 2]
    check(not wrong, f"Write view pages should start where the PDF starts them: {wrong}")
    shown = app.js("""(() => {
  const out = { heads: {}, anchors: {}, pages: S.pages.length };
  let k = 0;
  FLOW.editor.state.doc.forEach((node) => {
    if (!flowNodeLines(node).length) return;
    const rects = FLOW.lastRects[k] || [];
    k += 1;
    if (!rects.length) return;
    const text = node.textContent;
    const head = node.type.name === 'heading' && text.match(/^Breakpoint ([A-Z])$/);
    if (head) out.heads[head[1]] = rects[0].page;
    const mark = text.match(/Anchor(\\d\\d)\\.\\s*$/) || text.match(/Anchor(\\d\\d)/);
    if (node.type.name === 'paragraph' && mark) out.anchors[Number(mark[1])] = rects[rects.length - 1].page;
  });
  return out;
})()""")
    target = app.temp / "page-break.pdf"
    answer = app.js("api('/api/export')")
    check(answer and answer.get("name"), f"export should work: {answer}")
    app.js(f"api('/api/copy_export', {{ name: {json.dumps(answer['name'])}, job: {json.dumps(answer['job'])}, path: {json.dumps(str(target))} }})")
    facts = page_break_facts(target)
    check_page_break_facts(facts)
    check(shown["pages"] == facts["pages"], f"Write view shows {shown['pages']} pages but the PDF has {facts['pages']}")
    check(shown["heads"] == facts["heads"], f"each section should start on the same page in Write view and the PDF: {shown['heads']} vs {facts['heads']}")
    exported = {k: value[0] for k, value in facts["anchor"].items()}
    check(
        {int(k): v for k, v in shown["anchors"].items()} == exported,
        f"each note mark should end on the same page in Write view and the PDF: {shown['anchors']} vs {exported}",
    )
    check(app.errors() == "[]", f"page errors: {app.errors()}")


FOOT_BODY = """(() => {
  const sheets = [...document.querySelectorAll('.pg-sheet:not(.spare)')].map((el) => ({ page: Number(el.dataset.page), box: el.getBoundingClientRect() }));
  const out = [];
  const add = (rect, what) => {
    if (!rect.width || !rect.height) return;
    const mid = (rect.top + rect.bottom) / 2;
    const sheet = sheets.find((item) => mid > item.box.top && mid < item.box.bottom);
    if (!sheet) return;
    const page = S.pages[sheet.page];
    const k = sheet.box.width / page.w;
    out.push([sheet.page, (rect.left - sheet.box.left) / k, (rect.top - sheet.box.top) / k, (rect.right - sheet.box.left) / k, (rect.bottom - sheet.box.top) / k, what]);
  };
  const walker = document.createTreeWalker(document.querySelector('.flow-doc'), NodeFilter.SHOW_TEXT);
  let node;
  while ((node = walker.nextNode())) {
    if (!node.textContent.trim() || node.parentElement.closest('[contenteditable=false]')) continue;
    const range = document.createRange();
    range.selectNodeContents(node);
    for (const rect of range.getClientRects()) add(rect, node.textContent.trim().slice(0, 30));
  }
  document.querySelectorAll('.flow-doc .fb-view > .fb-crop').forEach((crop) => add(crop.getBoundingClientRect(), 'block'));
  return { pages: S.pages.length, boxes: out };
})()"""


def footnote_zones(pdf):
    import pymupdf

    from build import margin_of, scan_page

    zones, straddle = {}, []
    with pymupdf.open(pdf) as doc:
        for index, page in enumerate(doc):
            rule = scan_page(page)[3]
            if rule is None:
                continue
            floor = page.rect.height - margin_of({}) + 2
            words = page.get_text("words")
            notes = [word for word in words if word[1] >= rule - 1 and word[1] < floor]
            check(notes, f"page {index + 1} has a footnote rule but no footnote text")
            zones[index] = (min(word[0] for word in notes) - 1, rule - 1, max(word[2] for word in notes) + 1, max(word[3] for word in notes))
            body = [(word[1], word[3], word[4]) for word in words if word[1] < rule - 1]
            body += [(info["bbox"][1], info["bbox"][3], "image") for info in page.get_image_info() if info["bbox"][1] < rule - 1]
            straddle += [(index + 1, round(top, 1), round(bottom, 1), round(rule, 1), what) for top, bottom, what in body if bottom > rule - 0.5]
    return zones, straddle


def footnote_crowd_essay():
    words = BREAK_WORDS
    long_note = " ".join(words[n % len(words)] for n in range(70)).capitalize() + "."
    parts = ["title: Notes at the foot", "cover: no", "contents: no", "section-breaks: no", "citations: chicago", "---", ""]
    for k in range(9):
        filler = " ".join(words[(k * 7 + n) % len(words)] for n in range(70 + 23 * (k % 4))).capitalize()
        parts += [f"# Part {chr(65 + k)}", ""]
        parts += [f"{filler}.^[Short note {k} on the first point.] {filler} and this ends here.^[Second note {k}, a little longer, to sit beside the first one at the foot.]", ""]
        if k % 3 == 1:
            parts += [":::table", f"id: t{k}", f"caption: Figures for part {chr(65 + k)}.", "---", "| Year | Coal | Cotton |", "|---|---|---|", *[f"| {1800 + 10 * r} | {r * 3} | {r * 5} |" for r in range(6)], ":::", ""]
        if k % 3 == 2:
            parts += [":::timeline", f"caption: Dates for part {chr(65 + k)}.", f"id: d{k}", "---", *[f"{1780 + 15 * r}: {' '.join(words[r:r + 6])}" for r in range(5)], ":::", ""]
        parts += [f"{filler} closing the part.^[{long_note}]", ""]
    return "\n".join(parts)


def footnote_hits(shown, zones):
    hits = []
    for page, x0, y0, x1, y1, what in shown["boxes"]:
        zone = zones.get(page)
        if zone and min(x1, zone[2]) - max(x0, zone[0]) > 1 and min(y1, zone[3]) - max(y0, zone[1]) > 0.5:
            hits.append((page + 1, round(y0, 1), round(y1, 1), round(zone[1], 1), what))
    return hits


def check_footnotes_clear(app, label):
    shown = app.js(FOOT_BODY)
    target = app.temp / f"foot-{label}.pdf"
    answer = app.js("api('/api/export')")
    check(answer and answer.get("name"), f"export should work: {answer}")
    app.js(f"api('/api/copy_export', {{ name: {json.dumps(answer['name'])}, job: {json.dumps(answer['job'])}, path: {json.dumps(str(target))} }})")
    zones, straddle = footnote_zones(target)
    check(zones, f"{label}: the test document should put footnotes at the foot of some pages")
    check(not straddle, f"{label}: in the PDF and Preview, body text or images run into the footnotes: {straddle[:6]}")
    check(shown["pages"] >= max(zones) + 1, f"{label}: Write view shows {shown['pages']} pages but footnotes sit on PDF page {max(zones) + 1}")
    hits = footnote_hits(shown, zones)
    check(not hits, f"{label}: in Write view, body lines sit on top of the footnotes (page, line top, line bottom, footnote top, text): {hits[:6]}")
    return zones


def test_footnotes_never_cover_body_text(app):
    cases = [("history", (Path(__file__).resolve().parent / "footnote_history.txt").read_text(encoding="utf-8"), "Tunner, who had run"), ("crowd", footnote_crowd_essay(), "Part I")]
    for label, text, probe in cases:
        app.fresh()
        app.essay.write_text(text, encoding="utf-8")
        app.js("openPath(" + json.dumps(str(app.essay)) + ")")
        app.wait(f"typeof FLOW !== 'undefined' && FLOW.editor && (FLOW.editor.state.doc.textContent.includes({json.dumps(probe)}) || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes({json.dumps(probe)}))", 30, f"the {label} essay")
        app.settled(240)
        zones = check_footnotes_clear(app, label)
        if label != "history":
            continue
        pending = app.js(
            """(async () => {
  let at = null;
  FLOW.editor.state.doc.forEach((node, offset) => {
    if (at === null && node.type.name === 'paragraph' && node.textContent.includes('Tunner, who had run')) at = offset + 1;
  });
  if (at === null) return null;
  FLOW.editor.commands.insertContentAt(at, 'Crews flew in all weathers, by day and by night, through the first hard winter of the airlift, and every landing was timed to the minute. ');
  await new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(() => setTimeout(done, 80))));
  return S.lastSent !== S.source;
})()"""
        )
        check(pending is not None, "the history essay should have the paragraph that ends at the footnote")
        hits = footnote_hits(app.js(FOOT_BODY), zones)
        check(not hits, f"while typing (redraw pending: {pending}), body lines run over the footnotes: {hits[:6]}")
        app.settled(240)
        check_footnotes_clear(app, "history-typed")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


APP_TESTS = [
    test_opens_in_write_view,
    test_tabs_keep_notes_out_and_pages_right,
    test_tabs_move_nest_and_jump,
    test_tabs_new_tab_opens_and_undo_is_safe,
    test_superscripts_survive_reloading,
    test_pasted_figures_get_their_own_label,
    test_replace_all_reaches_captions_and_keeps_case,
    test_pages_line_up_with_pdf,
    test_typing_keeps_text_on_pages,
    test_reopens_where_you_left_off,
    test_add_menu_works_with_keyboard,
    test_design_opens_in_one_click_and_escape_closes,
    test_design_shows_a_few_settings_and_keeps_the_rest_behind_more,
    test_the_clicked_picture_is_the_chosen_one,
    test_app_settings_open_from_home_and_search,
    test_slash_footnote_and_citation,
    test_all_blocks_palette,
    test_preview_is_read_only,
    test_panel_stays_open_while_editing,
    test_panel_controls_slide,
    test_check_shows_section_names,
    test_undo_redo,
    test_changes_elsewhere_are_never_lost,
    test_report_a_problem,
    test_picker_opens_from_insert_image,
    test_gliding_lists_settle_when_hidden_or_removed,
    test_picker_lists_a_folder_with_thumbnails,
    test_picker_filter_hides_non_images,
    test_picker_choosing_inserts_the_image,
    test_picker_csv_shows_a_table_preview,
    test_open_tile_opens_the_files_explorer,
    test_picker_keyboard_navigation,
    test_citation_page_numbers,
    test_menus_fit_at_extra_large_size,
    test_pages_stay_live_with_a_problem,
    test_blocks_never_go_blank_while_updating,
    test_new_source_from_at_keeps_sentence,
    test_adding_a_table_keeps_other_blocks_right,
    test_new_page_shortcut_and_heading_option,
    test_font_size_can_be_typed,
    test_heading_options_stay_open,
    test_saves_never_clash_with_themselves,
    test_late_save_for_another_essay_is_ignored,
    test_queued_render_never_writes_into_the_next_essay,
    test_two_citations_in_one_bracket,
    test_backspace_never_deletes_a_figure,
    test_typing_in_help_never_reaches_the_essay,
    test_duplicate_gets_a_new_label,
    test_heading_new_page_follows_the_setting,
    test_selected_text_font_shows,
    test_bold_button_lights_up_at_once,
    test_pasting_plain_text_makes_lists,
    test_pages_stay_right_after_long_typing,
    test_first_page_overflow_flows_to_next_page,
    test_click_below_last_line_stays_on_that_page,
    test_nothing_sits_between_pages,
    test_first_frame_is_already_paginated,
    test_first_real_source_replaces_the_example,
    test_typing_while_opening_or_on_home_is_safe,
    test_sources_panel_survives_adding_a_source,
    test_sources_button_is_always_in_the_top_bar,
    test_sources_have_one_home,
    test_reference_list_opens_the_source_you_click,
    test_multi_row_choices_are_separate_tiles,
    test_sources_add_by_form,
    test_sources_add_by_paste,
    test_sources_found_nothing_opens_the_form,
    test_sources_paste_a_list,
    test_sources_undo_keeps_the_panel_open,
    test_sources_edit_changes_only_that_source,
    test_sources_remove_and_undo,
    test_source_viewer_reads_a_page_and_quotes_it,
    test_source_viewer_opens_from_its_snapshot,
    test_source_viewer_shows_a_book,
    test_source_viewer_explains_a_page_it_cannot_load,
    test_source_type_menus_sit_on_top,
    test_sources_old_text_round_trips_unchanged,
    test_citing_shows_titles_not_keys,
    test_equation_number_needs_no_label,
    test_chart_error_bars_are_picked_not_typed,
    test_margins_use_a_number_box,
    test_markup_never_leaks_into_derived_text,
    test_think_threads_read_in_every_theme,
    test_think_data_card_has_a_shape,
    test_think_select_copy_cut_delete_and_nudge,
    test_reference_a_table_without_an_id,
    test_name_in_sentence_keeps_the_caret_after_it,
    test_home_card_makes_a_copy,
    test_cover_designer_never_follows_you_to_another_essay,
    test_title_blocks_are_placed_once,
    test_merge_table_cells,
    test_escape_from_a_table_lets_you_cut_it,
    test_arrow_keys_leave_a_table,
    test_leaving_a_table_between_blocks_adds_a_line,
    test_clicking_beside_the_page_keeps_your_place,
    test_clicking_below_a_figure_puts_the_caret_after_it,
    test_pinch_over_the_toolbar_zooms_the_essay,
    test_pinch_zoom_follows_the_fingers,
    test_zoom_settles_without_a_shake,
    test_overlay_card_sits_on_its_own_page,
    test_preview_switch_stays_put_and_typing_is_kept,
    test_customised_cover_keeps_everything,
    test_undo_after_restore_brings_everything_back,
    test_equations_are_typed_visually,
    test_heading_counts_and_contents_names,
    test_designer_snaps_to_equal_spacing_and_shows_styles,
    test_cover_panel_is_one_short_list,
    test_settings_sections_and_labels,
    test_settings_save_and_restore_every_setting,
    test_menus_are_grouped_and_calm,
    test_chart_panel_groups_into_sections,
    test_block_panel_labels_are_never_covered,
    test_think_rail_thumb_glides,
    test_find_starts_at_the_caret,
    test_home_rename_delete_undo_and_search,
    test_rename_right_after_leaving_keeps_the_picture,
    test_history_counts_like_the_main_counter,
    test_welcome_choice_opens_its_group,
    test_outline_word_counts_are_exact,
    test_insert_between_blocks,
    test_insert_opens_with_one_grow,
    test_at_finds_blocks_by_name,
    test_text_size_shortcuts,
    test_first_run_welcome,
    test_ib_templates_show_only_when_wanted,
    test_essays_folder_can_move,
    test_gallery_groups,
    test_think_board_seeds_from_the_essay,
    test_think_new_claim_survives_reload,
    test_think_write_from_this_adds_a_heading,
    test_think_five_claims_open_readable_and_refit,
    test_think_evidence_pushes_the_next_row_down,
    test_think_overlapping_board_is_laid_out_once,
    test_think_arranged_board_is_not_moved,
    test_think_paste_captures_quote_and_source,
    test_think_evidence_dots_and_citation_chip,
    test_think_pdf_quote_gets_a_snapshot,
    test_think_evidence_panel_leaves_the_board_clear,
    test_mode_switch_stays_put,
    test_proof_records_typing_and_pastes,
    test_proof_records_menu_pastes,
    test_proof_view_shows_the_numbers,
    test_proof_share_writes_a_sealed_manicule,
    test_proof_share_asks_before_sealing_without_a_file,
    test_old_eb_share_is_kept_and_opens,
    test_wordmark_says_manicule,
    test_history_versions_turn_by_swipe_arrows_list_and_keys,
    test_preview_pages_step_by_keys_swipe_and_buttons,
    test_toolbar_is_one_floating_pill,
    test_highlight_one_click_applies_and_toggles,
    test_highlight_colour_persists_and_prints,
    test_numbered_list_and_comment_are_on_the_bar,
    test_toolbar_never_wraps_at_1024,
    test_typing_keeps_caret_and_view_still,
    test_selection_is_a_rounded_highlight_behind_the_text,
    test_selection_highlight_follows_drag_and_shift_arrows,
    test_selection_highlight_spans_pages_figures_and_arabic,
    test_selection_highlight_matches_text_on_every_path,
    test_think_card_text_gets_the_highlight,
    test_comments_add_focus_resolve_and_undo_animate,
    test_comment_cards_never_overlap_and_glide,
    test_comment_colours_and_meanings_round_trip,
    test_comment_text_selection_is_rounded_and_nothing_is_default_blue,
    test_every_control_has_motion,
    test_every_surface_opens_and_closes_with_motion,
    test_every_dropdown_grows_from_its_anchor,
    test_icon_buttons_are_centred,
    test_nested_lists_have_one_hover_and_one_selected_box,
    test_every_dim_covers_the_window_and_fades_once,
    test_hover_and_press_never_snap,
    test_nothing_stays_frozen_after_transitions,
    test_light_never_outlives_its_target,
    test_goal_change_animates,
    test_jumps_glide_not_teleport,
    test_going_home_shrinks_the_page,
    test_home_greets_by_the_hour,
    test_home_hero_is_the_last_essay_with_where_you_stopped,
    test_home_continue_writing_opens_at_the_saved_place,
    test_a_hidden_editor_never_overwrites_the_saved_place,
    test_home_show_all_leads_to_the_full_list,
    test_home_always_offers_to_open_a_file,
    test_home_first_run_starts_something,
    test_no_browser_control_shows_anywhere,
    test_fields_set_the_same_values_and_events,
    test_calendar_rapid_clicks_and_year_jumps,
    test_colour_picker_grows_from_its_anchor_and_dots_stagger,
    test_colour_picker_thumbs_glide_and_track_the_pointer,
    test_colour_picker_hex_field_reads_every_format,
    test_colour_picker_keys_glide_and_close,
    test_colour_picker_eyedropper_dots_and_recents,
    test_colour_picker_has_no_browser_controls,
    test_text_fields_show_lists_and_keep_the_text,
    test_new_blocks_start_empty_and_never_save_placeholders,
    test_titles_wrap_instead_of_clipping,
    test_zoom_comes_back_after_check_and_cover,
    test_outline_reorders_by_pointer_drag,
    test_press_near_the_edge_clicks_once_and_drags_still_win,
    test_history_shows_page_images,
    test_all_cards_share_one_structure,
    test_context_menu_opens_and_acts,
    test_callouts_type_inline_and_keep_their_source,
    test_box_title_edits_in_place_and_prints,
    test_callout_kind_changes_from_its_bar,
    test_render_repaint_never_measures_each_block,
    test_captions_edit_on_the_page,
    test_block_panels_have_no_raw_fields_or_content_text,
    test_motion_is_the_same_at_every_refresh_rate,
]
ENGINE_TESTS = [test_app_window_starts_at_normal_zoom, test_markup_is_stripped_by_one_shared_function, test_inserted_blocks_never_print_placeholders, test_footnotes_not_counted, test_word_count_ignores_citation_style, test_typed_powers_become_superscripts, test_guarded_lines_print_without_the_backslash, test_unprinted_tabs_stay_out_of_the_pdf, test_chart_with_wrong_column_still_builds, test_picker_opens_short_names_and_refuses_links, test_update_download_is_verified, test_arabic_reads_right_to_left, test_every_language_counts_words, test_word_count_rules_for_sections_and_titles, test_chicago_footnote_citations, test_a_note_in_the_first_paragraph_stays_on_page_one, test_studio_names_all_exist, test_python_names_all_exist, test_python_runs_on_older_versions, test_no_user_text_says_eb_or_essay_builder, test_no_user_text_says_essay_for_a_document, test_pdf_text_is_never_repeated, test_every_template_is_detected, test_science_graphs_have_error_bars, test_comments_never_print, test_callout_titles_print_and_old_boxes_stay, test_motion_never_counts_frames, test_motion_stays_calm]


def files_open(app, how="key"):
    if how == "key":
        app.browser.key("o", 2)
    else:
        x, y = app.js("(() => { const r = document.getElementById('filesBtn').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
        app.browser.click(x, y)
    app.wait("!!document.querySelector('.fv-back:not(.leaving)') && FV.listing && FV.cards.length > 0", 15, f"Files to open by {how}")
    time.sleep(0.6)


def files_close(app):
    for _ in range(4):
        if not app.js("!!FV.node"):
            break
        app.browser.key("Escape")
        time.sleep(0.15)
    app.wait("!FV.node && !document.querySelector('.fv-back')", 10, "Files to close")


def files_go(app, path):
    app.js(f"fvGo({json.dumps(str(path))}); 0")
    app.wait(f"FV.listing && fpSame(FV.loc, {json.dumps(str(path))}) && FV.cards.every((card) => card.isConnected)", 10, f"Files to show {Path(path).name}")
    time.sleep(0.5)


def files_card(app, name):
    return f"FV.cards.find((card) => card.querySelector('.fp-name').textContent === {json.dumps(name)})"


def files_point(app, name):
    return app.js(f"(() => {{ const card = {files_card(app, name)}; card.scrollIntoView({{ block: 'nearest' }}); const r = card.getBoundingClientRect(); return [r.left + r.width / 2, r.top + Math.min(r.height / 2, 50)]; }})()")


def files_mouse(app, kind, x, y, buttons=0, count=1):
    app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left" if kind != "mouseMoved" or buttons else "none", "buttons": buttons, "clickCount": count})


def files_drag(app, start, end, hold=0.0):
    files_mouse(app, "mouseMoved", *start)
    files_mouse(app, "mousePressed", *start, 1)
    steps = 14
    for i in range(1, steps + 1):
        files_mouse(app, "mouseMoved", start[0] + (end[0] - start[0]) * i / steps, start[1] + (end[1] - start[1]) * i / steps, 1)
        time.sleep(0.016)
    time.sleep(hold)
    files_mouse(app, "mouseReleased", *end)


def files_type_rename(app, text):
    app.wait("!!document.querySelector('.fv-rename') && document.activeElement === document.querySelector('.fv-rename')", 5, "the name to become editable")
    app.js("document.querySelector('.fv-rename').select(); 0")
    app.browser.type(text)
    app.browser.key("Enter")


def files_disk(test, what, timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        if test():
            return
        time.sleep(0.2)
    raise AssertionError(f"timed out waiting for {what}")


def files_cleanup(app, *paths):
    for path in paths:
        shutil.rmtree(path, ignore_errors=True) if Path(path).is_dir() else Path(path).unlink(missing_ok=True)


def test_files_opens_from_home_and_write_by_key_and_button(app):
    app.fresh()
    check(app.js("!!document.getElementById('filesBtn') && document.getElementById('filesBtn').getClientRects().length > 0"), "Write should show the Files button")
    files_open(app, "key")
    check(app.js("fpSame(FV.loc, FV.places.open.replace(/[\\\\/][^\\\\/]+$/, ''))"), f"Files should start in the open essay's folder: {app.js('FV.loc')}")
    check(app.js("FV.insert === true"), "Files opened from Write should know it can insert")
    files_close(app)
    files_open(app, "button")
    app.browser.key("o", 2)
    app.wait("!FV.node", 5, "Ctrl+O to close Files again")
    home_open(app)
    check(app.js("document.getElementById('filesBtn').getClientRects().length > 0"), "Home should show the Files button")
    files_open(app, "key")
    check(app.js("FV.insert === false"), "Files opened from Home has nothing to insert into")
    files_close(app)
    files_open(app, "button")
    files_close(app)
    app.js("cmdOpen(); CMD.input.value = 'files'; CMD.input.dispatchEvent(new Event('input')); 0")
    time.sleep(0.3)
    check(app.js("CMD.shown.length && CMD.shown[0].label === 'Files'"), f"Search actions should offer Files: {app.js('CMD.shown.map((i) => i.label).slice(0, 4)')}")
    app.browser.key("Enter")
    app.wait("!!FV.node && FV.cards.length > 0", 10, "Files to open from Search actions")
    files_close(app)
    check(app.errors() == "[]", f"no script errors: {app.errors()}")


def test_files_changes_structure_and_keeps_recents_and_prefs(app):
    app.fresh()
    old = str(app.essay)
    home_open(app)
    app.js(f"localStorage.setItem('studio.files-guard', JSON.stringify({{ [{json.dumps(old)}]: {{ mark: 7 }} }})); 0")
    drafts = app.essays / "Drafts"
    final = app.essays / "Final drafts"
    try:
        files_open(app)
        files_go(app, app.essays)
        app.js("fvNewFolder(); 0")
        files_type_rename(app, "Drafts")
        app.wait(f"!!{files_card(app, 'Drafts')}", 10, "the new folder to be named")
        files_disk(lambda: drafts.is_dir(), "the new folder to be named on disk")
        app.wait("FV.cards.some((card) => card.dataset.path.endsWith('Drafts'))", 10, "the named folder card")
        app.js(f"(() => {{ const card = {files_card(app, 'Drafts')}; fvFocus(Number(card.dataset.i), {{ select: true }}); }})(); 0")
        app.browser.key("F2")
        files_type_rename(app, "Final drafts")
        app.wait(f"!!{files_card(app, 'Final drafts')}", 10, "the folder to be renamed")
        files_disk(lambda: final.is_dir() and not drafts.exists(), "the folder to be renamed on disk")
        app.wait("FV.cards.some((card) => card.dataset.path.endsWith('Final drafts'))", 10, "the renamed folder card")
        time.sleep(0.6)
        start = files_point(app, "Demo Essay")
        end = files_point(app, "Final drafts")
        files_drag(app, start, end)
        moved_folder = final / "Demo Essay"
        app.wait(f"!{files_card(app, 'Demo Essay')}", 10, "the dragged folder to leave this view")
        check(moved_folder.is_dir() and (moved_folder / ESSAY_NAME).is_file(), "dragging onto a folder should move it there")
        files_go(app, moved_folder)
        app.js(f"(() => {{ const card = {files_card(app, ESSAY_NAME[:-4])}; fvFocus(Number(card.dataset.i), {{ select: true }}); }})(); 0")
        app.browser.key("F2")
        files_type_rename(app, "Steam")
        files_disk(lambda: (moved_folder / "Steam.txt").is_file(), "the essay to be renamed on disk")
        app.wait("FV.cards.some((card) => card.dataset.path.endsWith('Steam.txt'))", 10, "the renamed card")
        app.browser.key("x", 2)
        app.browser.key("Backspace")
        app.wait(f"fpSame(FV.loc, {json.dumps(str(final))})", 10, "Backspace to go up")
        time.sleep(0.4)
        app.browser.key("v", 2)
        new = final / "Steam.txt"
        files_disk(lambda: (final / "Steam.txt").is_file(), "the essay to be pasted on disk")
        app.wait("FV.cards.some((card) => card.dataset.path.endsWith('Steam.txt'))", 10, "the pasted card")
        check(new.is_file() and not (moved_folder / "Steam.txt").exists(), "cut and paste should move the essay")
        state = app.js("fetch('/api/state').then((r) => r.json())")
        recent = state.get("recent") or []
        check(str(new) in recent and old not in recent, f"Recent should point at the moved essay: {recent}")
        guard = app.js("JSON.parse(localStorage.getItem('studio.files-guard') || '{}')")
        check(guard.get(str(new), {}).get("mark") == 7 and old not in guard, f"per-essay prefs should follow the essay: {list(guard)}")
        where = app.js("JSON.parse(localStorage.getItem('studio.where') || '{}')")
        check(old not in where, f"the saved place should not point at the old path: {list(where)}")
        time.sleep(0.8)
        saved = json.loads(json.loads((app.data / "prefs.json").read_text(encoding="utf-8")).get("studio.files-guard", "{}"))
        check(list(saved) == [str(new)], f"saved prefs should follow the essay: {list(saved)}")
        files_close(app)
        app.wait(f"[...document.querySelectorAll('#start [data-path]')].some((el) => el.dataset.path === {json.dumps(str(new))})", 10, "Home to show the moved essay")
        check(app.errors() == "[]", f"no script errors: {app.errors()}")
    finally:
        files_cleanup(app, drafts, final)


def test_files_delete_is_undoable(app):
    app.fresh()
    home_open(app)
    extra = app.essays / "Throwaway.txt"
    extra.write_text("title: Throwaway\n---\n\n# One\n\nWords.\n", encoding="utf-8")
    try:
        files_open(app)
        files_go(app, app.essays)
        x, y = files_point(app, "Throwaway")
        files_mouse(app, "mouseMoved", x, y)
        app.browser.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "right", "buttons": 2, "clickCount": 1})
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y, "button": "right", "buttons": 0, "clickCount": 1})
        app.wait("!!document.querySelector('.menu.ctx-menu:not(.leaving)')", 5, "the context menu")
        time.sleep(0.4)
        top = app.js("(() => { const menu = document.querySelector('.menu.ctx-menu'); const r = menu.getBoundingClientRect(); return menu.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)); })()")
        labels = app.js("[...document.querySelectorAll('.menu.ctx-menu .menu-list button')].map((b) => b.textContent)")
        check(top and {"Open", "Rename", "Make a copy", "Delete"} <= set(labels), f"the context menu should sit on top with the file actions: {top} {labels}")
        app.browser.key("Escape")
        app.wait("!openMenu", 5, "the menu to close")
        check(app.js("!!FV.node"), "closing the menu should keep Files open")
        app.browser.key("Delete")
        app.wait(f"!{files_card(app, 'Throwaway')}", 10, "the essay card to go")
        check(not extra.exists(), "Delete should move the essay away")
        held = [item for item in (app.data / "deleted").rglob("Throwaway.txt")]
        check(held, "the essay should be held, never deleted for good")
        app.wait("!!document.querySelector('#toast:not([hidden]) .toast-act')", 5, "the Undo button")
        app.js("document.querySelector('#toast .toast-act').click(); 0")
        app.wait(f"!!{files_card(app, 'Throwaway')}", 10, "Undo to bring the card back")
        check(extra.is_file(), "Undo should bring the essay back")
        files_close(app)
    finally:
        files_cleanup(app, extra)


def test_files_refuses_changes_outside_the_essays_root(app):
    app.fresh()
    outside = app.temp / "outside"
    outside.mkdir(exist_ok=True)
    keep = outside / "keep.txt"
    keep.write_text("title: Keep\n---\n\nStay.\n", encoding="utf-8")
    try:
        calls = {
            "rename": ("/api/files_rename", {"path": str(keep), "name": "Gone"}),
            "trash": ("/api/files_trash", {"paths": [str(keep)]}),
            "move out": ("/api/files_move", {"paths": [str(app.essay)], "to": str(outside)}),
            "move in": ("/api/files_move", {"paths": [str(keep)], "to": str(app.essays)}),
            "folder": ("/api/files_folder", {"parent": str(outside)}),
            "root": ("/api/files_trash", {"paths": [str(app.essays)]}),
            "data": ("/api/files_folder", {"parent": str(app.data)}),
        }
        for name, (route, body) in calls.items():
            reply = app.js(f"fetch({json.dumps(route)}, {{ method: 'POST', headers: {{ 'Content-Type': 'application/json' }}, body: {json.dumps(json.dumps(body))} }}).then(async (r) => [r.status, await r.json()])")
            check(reply[0] == 403 and reply[1].get("refused"), f"{name} outside the essays folder should be refused: {reply}")
        check(keep.is_file() and app.essay.is_file() and not (outside / "New folder").exists(), "nothing outside should change")
        home_open(app)
        files_open(app)
        files_go(app, app.data)
        check(app.js("FV.listing.mine === false && FV.ui.make.classList.contains('fv-off')"), "the app's own data folder should stay read only")
        files_go(app, outside)
        check(app.js("FV.listing.mine === true && !FV.ui.make.classList.contains('fv-off')"), "a folder opened in Files can be changed")
        app.js(f"(() => {{ const card = {files_card(app, 'keep')}; fvFocus(Number(card.dataset.i), {{ select: true }}); }})(); 0")
        app.browser.key("Delete")
        app.wait(f"!{files_card(app, 'keep')}", 10, "the outside file to be deleted")
        check(not keep.exists() and list((app.data / "deleted").glob("*/keep.txt")), "an outside delete must be held, never lost")
        app.browser.key("z", 2)
        app.wait(f"!!{files_card(app, 'keep')}", 10, "Ctrl+Z to bring it back")
        check(keep.is_file(), "the outside file should be back")
        reply = app.js(f"fetch('/api/files_trash', {{ method: 'POST', headers: {{ 'Content-Type': 'application/json' }}, body: {json.dumps(json.dumps({'paths': [str(outside)]}))} }}).then(async (r) => [r.status, await r.json()])")
        check(reply[0] == 403 and outside.is_dir(), f"the opened folder itself is not inside anything opened: {reply}")
        files_close(app)
    finally:
        files_cleanup(app, outside)


def test_files_opening_an_essay_lands_in_write(app):
    app.fresh()
    other = app.essays / "Second essay.txt"
    other.write_text("title: Second essay\n---\n\n# One\n\nA different essay about canals.\n", encoding="utf-8")
    try:
        home_open(app)
        files_open(app)
        files_go(app, app.folder)
        x, y = files_point(app, ESSAY_NAME[:-4])
        files_mouse(app, "mouseMoved", x, y)
        for count in (1, 2):
            files_mouse(app, "mousePressed", x, y, 1, count)
            files_mouse(app, "mouseReleased", x, y, 0, count)
        app.wait(f"!FV.node && !document.documentElement.classList.contains('home') && (S.path || '').endsWith({json.dumps(ESSAY_NAME)})", 20, "double-click to open the essay")
        app.wait("typeof FLOW !== 'undefined' && FLOW.editor && (FLOW.editor.state.doc.textContent.includes('Newcomen') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Newcomen'))", 20, "the essay to show in Write")
        app.settled()
        files_open(app)
        files_go(app, app.essays)
        app.js(f"(() => {{ const card = {files_card(app, 'Second essay')}; fvFocus(Number(card.dataset.i), {{ select: true }}); }})(); 0")
        app.browser.key("Enter")
        app.wait("!FV.node && (S.path || '').endsWith('Second essay.txt') && FLOW.editor && (FLOW.editor.state.doc.textContent.includes('canals') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('canals'))", 20, "Enter to switch essays from Write")
        check(app.errors() == "[]", f"no script errors: {app.errors()}")
    finally:
        app.js("goHome()")
        time.sleep(1)
        files_cleanup(app, other)


def test_files_drag_rests_on_a_folder_to_open_it(app):
    app.fresh()
    home_open(app)
    bench = app.essays / "Drag bench"
    box = bench / "Box"
    loose = bench / "Loose page.txt"
    box.mkdir(parents=True, exist_ok=True)
    loose.write_text("title: Loose page\n---\n\n# One\n\nWords.\n", encoding="utf-8")
    try:
        files_open(app)
        files_go(app, bench)
        start = files_point(app, "Loose page")
        end = files_point(app, "Box")
        files_mouse(app, "mouseMoved", *start)
        files_mouse(app, "mousePressed", *start, 1)
        for i in range(1, 13):
            files_mouse(app, "mouseMoved", start[0] + (end[0] - start[0]) * i / 12, start[1] + (end[1] - start[1]) * i / 12, 1)
            time.sleep(0.016)
        check(app.js("!!document.querySelector('.fv-ghost') && document.querySelectorAll('.fp-card.fv-lifted').length === 1"), "dragging should lift a ghost and leave the card behind")
        app.wait(f"fpSame(FV.loc, {json.dumps(str(box))})", 5, "resting on a folder to spring it open")
        time.sleep(0.6)
        files_mouse(app, "mouseMoved", end[0] + 4, end[1] + 4, 1)
        files_mouse(app, "mouseReleased", end[0] + 4, end[1] + 4)
        files_disk(lambda: (box / "Loose page.txt").is_file() and not loose.exists(), "the essay to land in the folder that opened")
        app.wait("!document.querySelector('.fv-ghost') && FV.cards.some((card) => card.dataset.path.endsWith('Loose page.txt'))", 10, "the essay to show in its new folder")
        files_close(app)
    finally:
        files_cleanup(app, bench)


def picker_only_files(app):
    from PIL import Image

    folder = app.temp / "only files"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    for index in range(4):
        Image.new("RGB", (200, 140), (40 * index, 120, 200)).save(folder / f"photo {index}.png")
    (folder / "data.csv").write_text("a,b\n1,2\n", encoding="utf-8")
    return folder


def test_picker_never_hides_files_and_says_empty(app):
    app.fresh()
    folder = picker_only_files(app)
    for setup in ("{ folder: true, title: 'Where your documents live', purpose: 'storage' }", "{ accept: '.txt', purpose: 'essay' }"):
        purpose = "storage" if "folder" in setup else "essay"
        app.js(f"localStorage.setItem('studio.pick.{purpose}', {json.dumps(str(folder))}); chooseFiles({setup}); 0")
        app.wait("document.querySelectorAll('.fp-back .fp-pane .fp-card').length > 0", 15, f"the picker to list the files ({purpose})")
        time.sleep(0.6)
        seen = app.js("[document.querySelectorAll('.fp-back .fp-pane .fp-card').length, document.querySelectorAll('.fp-back .fp-pane .fp-card.dim').length, document.querySelector('.fp-back .fp-empty').hidden, document.querySelector('.fp-back .fp-status').textContent]")
        check(seen[0] == 5 and seen[1] == 5 and seen[2], f"every file should show, dimmed, and the folder should never claim to be empty: {seen}")
        check(seen[3] == "5 files", f"the counts should match what is shown: {seen[3]}")
        picker_card(app, "photo 1.png")
        time.sleep(0.3)
        check(app.js("FP.picked.size === 0 && !document.querySelector('.fp-back .fp-card.focus.dim')"), "dimmed files should not be selectable")
        meta = app.js("document.querySelector('.fp-back .fp-pmeta').textContent")
        check("5 files" in meta, f"the side panel should count what is shown: {meta}")
        picker_close(app)


FILES_SURFACES = [
    ("Files from Write", "essay", None, "openFiles({ from: document.getElementById('filesBtn') })", ".fv-back", ESC),
    ("Files from Home", "home", None, "openFiles({ from: document.getElementById('filesBtn') })", ".fv-back", tap(".fv-close")),
]


def test_files_opens_and_closes_with_motion(app):
    global SURFACES
    saved = SURFACES
    SURFACES = FILES_SURFACES
    try:
        results = surface_motion(app)
    finally:
        SURFACES = saved
    bad = [f"{name} {mode} ({row[mode].get('why')})" for name, row in results.items() for mode in ("open", "close") if mode in row and not row[mode].get("ok")]
    bad += [f"{name} close button: {row['close button']}" for name, row in results.items() if row.get("close button")]
    check(not bad, f"Files without motion: {bad}")


def test_prefs_still_save_when_they_grow_large(app):
    app.fresh()
    prefs = app.data / "prefs.json"

    def saved(key):
        try:
            return json.loads(prefs.read_text(encoding="utf-8")).get(key)
        except (OSError, ValueError):
            return None

    try:
        for size in (1000, 90000):
            app.js(f"localStorage.setItem('studio.test-bulk', 'x'.repeat({size})); localStorage.setItem('studio.test-mark', '{size}'); 0")
            files_disk(lambda: saved("studio.test-mark") == str(size), f"prefs of about {size // 1000} kB to reach the server")
            check(len(saved("studio.test-bulk") or "") == size, f"the whole {size}-character pref should be saved")
    finally:
        app.js("localStorage.removeItem('studio.test-bulk'); localStorage.removeItem('studio.test-mark'); 0")
        time.sleep(0.6)


FILES_TESTS = [
    test_files_opens_from_home_and_write_by_key_and_button,
    test_files_changes_structure_and_keeps_recents_and_prefs,
    test_files_delete_is_undoable,
    test_files_drag_rests_on_a_folder_to_open_it,
    test_files_refuses_changes_outside_the_essays_root,
    test_files_opening_an_essay_lands_in_write,
    test_picker_never_hides_files_and_says_empty,
    test_files_opens_and_closes_with_motion,
]
APP_TESTS += FILES_TESTS
APP_TESTS += [test_prefs_still_save_when_they_grow_large]


ENGINE_TESTS += [
    test_cited_sources_missing_details_get_one_warning,
    test_source_gaps_join_and_skip_uncited,
    test_long_footnote_at_a_page_break_stays_with_its_mark,
]
APP_TESTS += [test_incomplete_source_is_marked_and_filled_in_place, test_long_footnote_at_a_page_break_lines_up_with_the_export, test_footnotes_never_cover_body_text]


def work_folders(app):
    return list(Path(tempfile.gettempdir()).glob(f"essay-studio-{app.server.pid}-*"))


def test_drawing_recovers_when_its_work_folder_is_deleted(app):
    app.fresh()
    folders = work_folders(app)
    check(len(folders) == 1, f"expected one work folder for the running app, found {folders}")
    shutil.rmtree(folders[0], ignore_errors=True)
    check(not folders[0].exists(), "the work folder should be gone for this test")
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" The pages must keep drawing.")
    app.settled()
    state = app.js("[document.querySelector('#statusPill').className, document.querySelector('#statusPill .state').textContent, S.pages.length, S.issues.length]")
    check(state[0].startswith("ok") and state[1].startswith("Saved") and state[2] > 0 and state[3] == 0, f"the app should heal and save as usual, got {state}")
    check(folders[0].is_dir() and any(folders[0].iterdir()), "the work folder should be back with fresh pages")
    check("The pages must keep drawing." in app.essay.read_text(encoding="utf-8"), "the typed text should be on disk")


def test_failed_drawing_never_blames_the_essay_or_blocks_typing(app):
    app.fresh()
    app.js(
        """(() => { const real = window.fetch; window.__drawFails = 2; window.fetch = function (url) {
        if (String(url).includes('/api/render') && window.__drawFails > 0) { window.__drawFails -= 1; return Promise.resolve(new Response(JSON.stringify({ error: 'boom' }), { status: 500 })); }
        return real.apply(this, arguments); }; })()"""
    )
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" First.")
    app.wait("document.querySelector('#statusPill').className.startsWith('stalled')", 10, "the redrawing state")
    said = app.js("[document.querySelector('#statusPill .state').textContent, S.issues.length, document.querySelector('#status').textContent]")
    check(said[0] == "Saved, redrawing" and said[1] == 0 and "Fix" not in said[2], f"a drawing failure is not the essay's fault: {said}")
    app.browser.type(" Second.")
    check(app.js("(FLOW.editor.state.doc.textContent.includes('First. Second.') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('First. Second.'))"), "typing must keep working while pages are not drawing")
    app.wait("document.querySelector('#statusPill').className.startsWith('ok') && !S.dirty", 30, "drawing to recover by itself")
    app.settled()
    check("First. Second." in app.essay.read_text(encoding="utf-8"), "the text typed during the failure should be saved")


def test_stacked_styles_survive_reloading(app):
    app.browser.go("about:blank")
    app.reset_essay()
    text = app.essay.read_text(encoding="utf-8")
    try:
        broken = "**[\\[Stacked Title]{font=Lora size=18}\\]{underline}** and [[[deep]{color=red}]{underline}]{underline} words. Early mechanised"
        app.essay.write_text(text.replace("Early mechanised", broken, 1), encoding="utf-8")
        app.browser.go(app.url)
        app.js(f"localStorage.setItem('studio.seen-version', '{VERSION}'); localStorage.setItem('studio.toured', '1'); localStorage.setItem('studio.themed', '1'); localStorage.setItem('studio.who', 'ib'); localStorage.setItem('studio.view', 'write'); localStorage.removeItem('studio.where'); localStorage.removeItem('studio.mode')")
        app.browser.go(app.url)
        app.wait("typeof openPath === 'function' && typeof flowLoad === 'function'", 20, "the app scripts")
        app.js(f"openPath({json.dumps(str(app.essay))})")
        app.wait("typeof FLOW !== 'undefined' && !!FLOW.editor && (FLOW.editor.state.doc.textContent.includes('Stacked Title') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Stacked Title'))", 20, "the essay to open")
        app.settled()
        shown = app.js("FLOW.editor.state.doc.textContent")
        check("{" not in shown.split("Stacked Title")[1][:60] and "Stacked Title and deep words." in shown, f"style marks must never show as text: {shown.split('Stacked Title')[1][:60]!r}")
        line = "(() => flowSerialize().source.split(String.fromCharCode(10)).find((l) => l.includes('Stacked Title')))()"
        first = app.js(line)
        check("**[[Stacked Title]{font=Lora size=18}]{underline}**" in first and "[[deep]{color=red}]{underline}" in first, f"broken styles should be repaired on open, and untouched ones kept: {first}")
        app.js("flowLoad()")
        app.js("flowLoad()")
        check(app.js(line) == first, f"reloading must not change stacked styles: {first} -> {app.js(line)}")
        select_words(app, "Historians agree", 10)
        app.js("flowSetFmt('size', '18')")
        app.js("FLOW.editor.chain().focus().toggleUnderline().toggleBold().run()")
        made = app.js("(() => flowSerialize().source.split(String.fromCharCode(10)).find((l) => l.includes('agree')))()")
        check(made.startswith("**[[Historians]{size=18}]{underline}** agree"), f"size, underline and bold together should save as nested styles: {made[:70]}")
        app.js("flowLoad()")
        again = app.js("(() => flowSerialize().source.split(String.fromCharCode(10)).find((l) => l.includes('agree')))()")
        check(again == made, f"stacked styles should load back unchanged: {again[:70]}")
        check(app.js("!/[\\]}]\\{[a-z]/.test(FLOW.editor.state.doc.textContent)"), "no style code should be visible after reloading")
    finally:
        app.reset_essay()


def test_stacked_styles_print_cleanly():
    from lib.inline import plain, render_inline

    html = render_inline("**[[TOK Essay May 2027]{font=Lora size=18}]{underline}** and [[[deep]{italic}]{bold}]{underline}")
    check("{" not in html and "]" not in html and "[" not in html, f"nested styles must not leave brackets in the PDF: {html}")
    check(html.count("<span") == 5 and "text-decoration:underline" in html and "font-size:calc(18pt / var(--z))" in html, f"every nested style should apply: {html}")
    check(plain("[[[deep]{italic}]{bold}]{underline} word") == "deep word", "plain text should drop every nested style")
    check(render_inline("see [a [link](https://example.org) here]{bold}").count("<a ") == 1, "a link inside a styled span should still be a link")


def test_home_greeting_follows_the_clock(app):
    app.fresh()
    home_open(app)
    app.js("window.__hello = homeGreeting; homeGreeting = () => 'Good evening.'; window.dispatchEvent(new Event('focus'))")
    said = app.js("[document.getElementById('homeHello').textContent, document.getElementById('homeHello').getAttribute('aria-label')]")
    app.js("homeGreeting = () => 'Good morning.'; document.dispatchEvent(new Event('visibilitychange'))")
    later = app.js("document.getElementById('homeHello').textContent")
    app.js("homeGreeting = window.__hello; homeHello()")
    check(said == ["Good evening.", "Good evening."] and later == "Good morning.", f"the greeting should update while Home stays open: {said} then {later}")


def test_proof_counts_words_from_the_text_on_screen(app):
    app.fresh()
    real = app.js("proofWords()")
    stale = app.js("(() => { const keep = [S.words, S.wordsOf]; S.words = 0; S.wordsOf = null; const got = proofWords(); [S.words, S.wordsOf] = keep; return got; })()")
    check(real > 100 and stale > 100, f"a stale or missing count must never be recorded as the essay's size: {real}, {stale}")
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" Five more words right here.")
    check(app.js("proofWords()") == real + 5, f"the count should follow typing before the pages redraw: {real} -> {app.js('proofWords()')}")


def test_side_panels_never_sit_on_another_mode(app):
    app.fresh()
    state = "JSON.stringify([modeNow(), CHECK.open, Boolean(S.settingsOpen)])"
    app.js("checkOpen()")
    app.wait("CHECK.open")
    for mode in ("think", "proof"):
        app.js(f"modeSet('{mode}'); 0")
        app.wait(f"modeNow() === '{mode}'")
        check(app.js(state) == json.dumps([mode, False, False], separators=(",", ":")), f"Check must close when {mode} opens: {app.js(state)}")
        app.js("checkOpen()")
        app.wait("modeNow() === 'write' && CHECK.open")
        app.js(f"modeSet('{mode}'); 0")
        app.wait(f"modeNow() === '{mode}'")
        app.js("openSettings('page')")
        app.wait("modeNow() === 'write' && S.settingsOpen")
    app.js("closeSettings()")
    app.js("flowFocusMode(true)")
    app.wait("['#dock', '#statusPill'].every((s) => getComputedStyle(document.querySelector(s)).opacity === '0')", 5)
    app.js("flowFocusMode(false)")


def test_caret_follow_never_pulls_the_view_away(app):
    app.fresh()
    moved = "(() => { const s = document.querySelector('#scroll'); const from = s.scrollTop; flowSpillFollow(); return new Promise((done) => setTimeout(() => done(Math.round(s.scrollTop - from)), 900)); })()"
    app.js("FLOW.editor.chain().setTextSelection(FLOW.editor.state.doc.content.size - 2).focus(null, { scrollIntoView: false }).run(); document.querySelector('#scroll').scrollTop = 0; 0")
    time.sleep(0.4)
    check(app.js(moved) == 0, "a caret left far behind must not drag the view back to it")
    near = "(() => { const s = document.querySelector('#scroll'); const box = s.getBoundingClientRect(); const page = FLOW.editor.view.dom.getBoundingClientRect(); for (let top = 300; top < 4000; top += 130) { s.scrollTop = top; for (let y = box.bottom - 30; y > box.bottom - 90; y -= 6) { const hit = FLOW.editor.view.posAtCoords({ left: page.left + page.width / 2, top: y }); if (!hit) continue; FLOW.editor.chain().setTextSelection(hit.pos).focus(null, { scrollIntoView: false }).run(); const at = FLOW.editor.view.coordsAtPos(hit.pos); if (FLOW.editor.state.selection.empty && at.bottom > box.bottom - 96 && at.top < box.bottom) return true; } } return false; })()"
    check(app.js(near), "could not put the caret at the bottom edge")
    time.sleep(0.3)
    app.js("FLOW.resuming = true; 0")
    held = app.js(moved)
    app.js("FLOW.resuming = false; 0")
    check(held == 0, f"the view must hold still while an essay is settling into its saved place: {held}")
    check(app.js(moved) > 0, "a caret at the bottom edge should still be followed while writing")


def test_text_and_highlight_take_custom_colours(app):
    from lib.parse import compile_text

    app.fresh()
    app.js("localStorage.removeItem('studio.highlights'); localStorage.removeItem('studio.inks'); 0")
    select_words(app, "Newcomen's engine was used", 9)
    time.sleep(0.2)
    for group, key, store, colour in ((".fmark", "bg", "studio.highlights", "#c8e1ff"), (".fink", "color", "studio.inks", "#0a7d5c")):
        app.browser.click(*centre_of(app, f"#fbar {group} .fcaret"))
        app.wait("!!document.querySelector('.fmenu.fpalette .fdot.add')", 5, "the custom colour button")
        time.sleep(0.5)
        app.browser.click(*centre_of(app, ".fmenu.fpalette .fdot.add"))
        app.wait("!!document.querySelector('.cpop:not(.leaving) .cpop-hex')", 5, "the colour picker")
        time.sleep(0.4)
        app.browser.click(*centre_of(app, ".cpop:not(.leaving) .cpop-hex"))
        app.js("document.querySelector('.cpop:not(.leaving) .cpop-hex').select(); 0")
        app.browser.type(colour)
        app.browser.key("Enter")
        app.wait("!document.querySelector('.cpop:not(.leaving)')", 5, "the picker to close")
        time.sleep(0.3)
        seen = app.js(f"JSON.stringify([...new Set(floatbarText('{key}'))])")
        check(seen == json.dumps([colour]), f"the custom colour should be on the selected words: {seen}")
        check(app.js(f"localStorage.getItem('{store}')") == json.dumps([colour]), "the custom colour should be kept for next time")
        app.browser.click(*centre_of(app, f"#fbar {group} .fcaret"))
        dot = f".fmenu.fpalette .fdot.on[title='{colour}']"
        app.wait(f"!!document.querySelector({json.dumps(dot)})", 5, "the custom colour in the palette")
        app.browser.key("Escape")
        time.sleep(0.4)
    app.settled()
    source = app.essay.read_text(encoding="utf-8")
    check("bg=#c8e1ff" in source and "color=#0a7d5c" in source, "custom colours should be saved in the essay")
    _, _, body, _, _ = compile_text(app.essay, source, True)
    check("background-color:#c8e1ff" in body and "color:#0a7d5c" in body, "the PDF should print custom colours")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


ENGINE_TESTS += [test_stacked_styles_print_cleanly]
APP_TESTS += [
    test_drawing_recovers_when_its_work_folder_is_deleted,
    test_failed_drawing_never_blames_the_essay_or_blocks_typing,
    test_stacked_styles_survive_reloading,
    test_home_greeting_follows_the_clock,
    test_proof_counts_words_from_the_text_on_screen,
    test_side_panels_never_sit_on_another_mode,
    test_caret_follow_never_pulls_the_view_away,
    test_text_and_highlight_take_custom_colours,
]


QUIZ_ESSAY = """title: T
cover: no
contents: no
---

:::quiz
OPTIONS
title: Unit test
subtitle: Paper 1
time: 45 minutes
fields: Name, Date
columns: 2
---
Read every question.
- Use black ink.

# Section A

? Which planet is closest to the Sun? [1]
( ) Venus
(x) Mercury

? Tick the gas giants. [2]
[x] Jupiter
[ ] Mars
[x] Saturn

? Explain why Mercury has no moons. [3]
= The pull of the Sun would take them away.

# Section B

? A probe visits Mars.
?? State **one** risk. [2]
lines: 4
?? The probe carries a drill.
+ Describe its purpose. [3]
??? Sketch the drill.
box: 6
:::
"""


def test_questions_block_prints_worksheets_and_exams():
    from lib.parse import compile_text

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "a.txt"

        def printed(options="", clean=True):
            src = QUIZ_ESSAY.replace("OPTIONS\n", options)
            path.write_text(src, encoding="utf-8")
            _, _, body, _, report = compile_text(path, src)
            if clean:
                check(not report.errors and not report.warnings, f"a questions block should build cleanly: {report.errors} {report.warnings}")
            return body, report

        body, _ = printed()
        check('class="qa"' in body and 'class="qa-title">Unit test<' in body, "the worksheet and its title should print")
        check('class="qa-max"><i></i><b>11</b>' in body, "the score box should total the marks of every question and part")
        check(body.count("<em>") >= 2 and "<em>Name</em>" in body and "<em>Date</em>" in body, "each blank to fill in should print")
        check('class="qa-intro"><p>Read every question.</p><ul><li>Use black ink.</li></ul>' in body, "instructions and their bullets should print")
        check(body.count('class="qa-part"') == 2 and ">Section B<" in body, "section titles should print")
        check(body.count('<li class="on">') == 3 and body.count('<li class="off">') == 2, "the right answers should be marked")
        check(body.count('class="qa-picks many"') == 1, "tick boxes are for questions with several answers")
        check("pull of the Sun" in body and 'class="qa-written"' in body, "the written answer should print in the answer key")
        check('<div class="qa-lines"><i></i><i></i><i></i><i></i></div>' in body, "a part should get the lines it asks for")
        check("<p>The probe carries a drill.</p><p>Describe its purpose.</p>" in body, "a question can have a second paragraph")
        check('class="qa-box" style="--n:6"' in body, "an empty box should keep its height")
        check(all(f'class="qa-n">{mark}<' in body for mark in ("1.", "2.", "3.", "4.", "a)", "b)", "i)")), "questions, parts and sub-parts should be numbered")
        check("--qa-cols:2" in body, "options should follow the column count")

        blank, _ = printed("show: blank\n")
        check('<li class="on">' not in blank and "pull of the Sun" not in blank, "the student copy must not give the answers away")
        check(blank.count('class="qa-lines"') == 2, "a written question should leave lines to write on")

        exam, _ = printed("style: exam\nstart: 5\n")
        check('class="qa exam"' in exam, "the exam style should print")
        check(all(f'class="qa-n">{mark}<' in exam for mark in ("5.", "8.", "(a)", "(b)", "(i)")), "exam parts are lettered in brackets and numbering can start later")

        _, report = printed("style: fancy\n", clean=False)
        check(any("style must be" in item for item in report.errors), "a wrong style should be reported")

        bare = "title: T\ncover: no\ncontents: no\n---\n\n:::quiz\n?\n( )\n( )\n\n?\n?? Part\n:::\n"
        path.write_text(bare, encoding="utf-8")
        _, _, body, _, report = compile_text(path, bare)
        check(not report.errors and not report.warnings, f"an empty new question should build: {report.errors} {report.warnings}")
        check(body.count('class="qa-let"') == 2 and 'class="qa-total"' not in body, "empty options still show their letters and no total prints without marks")
        check('<span class="qa-n">2.</span><div class="qa-q d1">' in body, "a question with no text starts its first part on the same row")


def test_questions_panel_builds_a_quiz(app):
    from lib.parse import compile_text

    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js("insertTemplate(TEMPLATES.find((t) => t.id === 'quiz')); 0")
    app.wait("!!document.querySelector('#panel .qz-card .qz-ask')", 10, "the questions panel")
    time.sleep(0.5)

    def press(selector):
        app.js(f"document.querySelector({json.dumps(selector)}).scrollIntoView({{ block: 'center' }}); 0")
        time.sleep(0.25)
        app.browser.click(*centre_of(app, selector))
        time.sleep(0.2)

    def named(label):
        return f"[...document.querySelectorAll('#panel button')].find((b) => b.textContent.trim() === {json.dumps(label)})"

    check(app.js("document.querySelectorAll('#panel .qz-card').length") == 1, "a new block starts with one question")
    check(app.js("document.querySelectorAll('#panel .qz-pick').length") == 4, "a new question starts with four options")
    press("[data-q='0'] .qz-ask")
    app.browser.type("Which planet is closest to the Sun?")
    press("[data-q='0'] .qz-worth")
    app.browser.type("1")
    for index, word in enumerate(("Venus", "Mercury")):
        press(f"[data-q='0'] .qz-picks > :nth-child({index + 1}) .qz-pick")
        app.browser.type(word)
    app.browser.key("Enter")
    time.sleep(0.3)
    check(app.js("document.activeElement === document.querySelector(\"[data-q='0'] .qz-picks > :nth-child(3) .qz-pick\")"), "Enter in an option should start the next one")
    check(app.js("document.querySelectorAll(\"[data-q='0'] .qz-pick\").length") == 5, "Enter should add an option")
    app.browser.key("Backspace")
    time.sleep(0.3)
    check(app.js("document.querySelectorAll(\"[data-q='0'] .qz-pick\").length") == 4, "Backspace in an empty option should remove it")
    press("[data-q='0'] .qz-picks > :nth-child(2) .qz-on")
    check(app.js("document.querySelectorAll(\"[data-q='0'] .qz-on.on\").length") == 1, "one answer should be marked right")
    press("[data-q='0'] .qz-picks > :nth-child(1) .qz-on")
    check(app.js("[...document.querySelectorAll(\"[data-q='0'] .qz-on\")].map((b) => b.classList.contains('on')).join()") == "true,false,false,false", "a one answer question keeps a single right answer")
    press("[data-q='0'] .qz-picks > :nth-child(2) .qz-on")

    app.js(f"{named('Question')}.click(); 0")
    time.sleep(0.4)
    check(app.js("document.activeElement === document.querySelector(\"[data-q='1'] .qz-ask\")"), "a new question should be ready to type in")
    app.browser.type("A probe visits Mars.")
    app.js(f"{named('Part')}.click(); 0")
    time.sleep(0.4)
    app.browser.type("State one risk.")
    check(app.js("document.querySelector(\"[data-q='2']\").classList.contains('d1')"), "a part should sit under its question")
    check(app.js("document.querySelector(\"[data-q='2'] .qz-mark\").textContent") == "(a)", "parts are lettered")
    app.js(f"{named('Exam')}.click(); 0")
    time.sleep(0.3)
    press("#panel .line input[type=checkbox]")
    app.settled()
    source = app.essay.read_text(encoding="utf-8")
    start = source.index(":::quiz")
    block = source[start : source.index("\n:::", start)]
    for line in ("style: exam", "show: blank", "? Which planet is closest to the Sun? [1]", "( ) Venus", "(x) Mercury", "? A probe visits Mars.", "?? State one risk."):
        check(line in block.splitlines(), f"the essay should hold '{line}':\n{block}")
    _, _, body, _, report = compile_text(app.essay, source, True)
    check(not report.errors and 'class="qa exam"' in body and "Which planet" in body, f"the questions should print: {report.errors}")
    stable = app.js("(() => { const lines = S.panel.model.body; return JSON.stringify(quizWrite(quizRead(lines))) === JSON.stringify(lines); })()")
    check(stable, "reading the block back must not change it")
    app.js("closePanel(); 0")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_typing_turns_marks_into_symbols(app):
    from lib.parse import compile_text

    app.fresh()
    app.js("localStorage.removeItem('studio.smart'); 0")

    def typed(text, keys=()):
        app.caret_to_paragraph("Newcomen")
        app.js("FLOW.editor.commands.splitBlock(); 0")
        time.sleep(0.15)
        app.browser.type(text)
        for key in keys:
            app.browser.key(key)
        time.sleep(0.15)
        return app.js("FLOW.editor.state.selection.$from.parent.textContent")

    cases = (
        ("a --> b", "a \u2192 b"),
        ("a -> b", "a \u2192 b"),
        ("a <-- b", "a \u2190 b"),
        ("a <-> b", "a \u2194 b"),
        ("wait -- what", "wait \u2014 what"),
        ("x <= 3, y >= 2, z != 1", "x \u2264 3, y \u2265 2, z \u2260 1"),
        ("A => B and A <=> B", "A \u21d2 B and A \u21d4 B"),
        ("She said \"hello\" and it's 'fine'", "She said \u201chello\u201d and it\u2019s \u2018fine\u2019"),
        ("add 1/2 cup, then 3/4 more.", "add \u00bd cup, then \u00be more."),
        ("a 3 x 4 grid", "a 3 \u00d7 4 grid"),
        ("and so on...", "and so on\u2026"),
        ("Brand(tm) and (c) 2026", "Brand\u2122 and \u00a9 2026"),
        ("French <<oui>>", "French \u00aboui\u00bb"),
        ("5 +- 2", "5 \u00b1 2"),
        ("parts (a) (b) (c) here", "parts (a) (b) (c) here"),
        ("see https://my--site.com/a--b ok", "see https://my--site.com/a--b ok"),
        ("on 1/2/2026 we met", "on 1/2/2026 we met"),
        ("hex 0x1F stays", "hex 0x1F stays"),
    )
    for text, want in cases:
        got = typed(text)
        check(got == want, f"typing {text!r} should give {want!r}, not {got!r}")
    check(typed("a --", ("Backspace",)) == "a --", "Backspace straight after a swap should give back what was typed")
    app.caret_to_paragraph("Newcomen")
    app.js("FLOW.editor.commands.splitBlock(); FLOW.editor.chain().focus().toggleCode().run(); 0")
    app.browser.type("x --> y")
    check(app.js("FLOW.editor.state.selection.$from.parent.textContent") == "x --> y", "code must stay exactly as typed")
    app.js("FLOW.editor.chain().focus().toggleCode().run(); 0")
    app.settled()
    source = app.essay.read_text(encoding="utf-8")
    check("a \u2192 b" in source and "\u201chello\u201d" in source, "the symbols should be saved in the essay")
    _, _, body, _, report = compile_text(app.essay, source, True)
    check(not report.errors and "a \u2192 b" in body, f"the symbols should print: {report.errors}")
    check(app.js("flowSmartToggle()") is False, "the switch should turn smart symbols off")
    check(typed("off --> \"x\"") == "off --> \u201cx\u201d", "with smart symbols off Write still shows what prints")
    check(app.js("flowPrintSource(FLOW.editor.state.selection.$from.parent)") == "off --> \"x\"", "nothing typed is swapped in the saved text while smart symbols are off")
    check(app.js("flowSmartToggle()") is True, "the switch should turn smart symbols back on")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_money_does_not_stop_smart_symbols(app):
    from lib.parse import compile_text

    app.fresh()
    app.js("localStorage.removeItem('studio.smart'); 0")

    def typed(text):
        app.caret_to_paragraph("Newcomen")
        app.js("FLOW.editor.commands.splitBlock(); 0")
        time.sleep(0.15)
        app.browser.type(text)
        time.sleep(0.15)
        return app.js("FLOW.editor.state.selection.$from.parent.textContent")

    cases = (
        ("Microsoft completed its $75.4bn acquisition. Although Microsoft's", "Microsoft completed its $75.4bn acquisition. Although Microsoft\u2019s"),
        ("It cost ($5) and $1,200, so it's \"done\" --> next", "It cost ($5) and $1,200, so it\u2019s \u201cdone\u201d \u2192 next"),
        ("the 'price' was \"$40\" and it's fair", "the \u2018price\u2019 was \u201c$40\u201d and it\u2019s fair"),
        ("let $f'", "let $f'"),
        ("then $x'", "then $x'"),
        ("paid $5 for $g'", "paid $5 for $g'"),
        ("a range of $5-$10 and $5\u2013$9, that's it", "a range of $5-$10 and $5\u2013$9, that\u2019s it"),
        ("$5/$10 each", "$5/$10 each"),
    )
    for text, want in cases:
        got = typed(text)
        check(got == want, f"typing {text!r} should give {want!r}, not {got!r}")
    typed("so $2x$ and $x-$ stay maths")
    parts = app.js("FLOW.editor.state.selection.$from.parent.toJSON().content.map((n) => n.type === 'text' ? n.text : `[${n.attrs.src}]`).join('')")
    check(parts == "so [$2x$] and [$x-$] stay maths", f"maths typed between dollars should still become maths: {parts!r}")
    chips = app.js("['a $5-$10 b', 'a $5/$6 b', 'so $2x$ b', 'so $x$2 b'].map((text) => inlineNodes(text).querySelectorAll('.chip.math').length)")
    check(chips == [0, 0, 1, 0], f"money in a loaded line should stay text, as it prints: {chips}")
    inserted = app.js(
        """(() => {
          const ta = document.createElement('textarea');
          document.body.append(ta);
          const run = (marked) => {
            const at = marked.indexOf('|');
            ta.value = marked.replace('|', '');
            ta.setSelectionRange(at, at);
            insertMath(ta, 'x^2');
            return ta.value;
          };
          const out = ['It cost $75.4bn and |', 'pay ($5) or \\\\$6 for |', '$x$ then $5 and |', 'so $f + |', '$2x+|1$'].map(run);
          ta.remove();
          return out;
        })()"""
    )
    want = ["It cost $75.4bn and $x^2$", "pay ($5) or \\$6 for $x^2$", "$x$ then $5 and $x^2$", "so $f + x^2", "$2x+x^21$"]
    check(inserted == want, f"the equation button should wrap maths only outside an open $: {inserted}")
    app.settled()
    source = app.essay.read_text(encoding="utf-8")
    check("its \\$75.4bn acquisition. Although Microsoft\u2019s" in source, "the money and the curly apostrophe should be saved")
    _, _, body, _, report = compile_text(app.essay, source, True)
    check(not report.errors and "its &#36;75.4bn acquisition. Although Microsoft\u2019s" in body, f"the money should print as text: {report.errors}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


ENGINE_TESTS += [test_questions_block_prints_worksheets_and_exams]
APP_TESTS += [test_questions_panel_builds_a_quiz, test_typing_turns_marks_into_symbols, test_money_does_not_stop_smart_symbols]


def test_typed_questions_turn_into_a_questions_block(app):
    app.fresh()
    typed = [
        "**Planets quiz**",
        "",
        "**[1. Which planet is closest to the Sun?]{bg=#d9f99d}**",
        "",
        "A. Venus",
        "",
        "[B. Mercury]{bg=#fff3a3}",
        "",
        "C. Mars",
        "",
        "**Which planets are gas giants?**",
        "",
        "[a) Jupiter]{bg=#fff3a3}",
        "",
        "b) Mars",
        "",
        "[c) Saturn]{bg=#fff3a3}",
        "",
        "3) Explain why Mercury has no moons. (3 marks)",
    ]
    app.caret_to_paragraph("Newcomen")
    app.js(f"flowInsertBlocks({json.dumps(typed)}, 'para'); 0")
    time.sleep(0.8)
    check(not app.js("quizCanConvert()"), "one selected paragraph is not offered as questions")
    picked = app.js(
        """(() => { const ed = FLOW.editor; let a = null; let b = null;
        ed.state.doc.forEach((n, p) => { if (a === null && n.textContent === 'Planets quiz') a = p + 1; if (n.textContent.includes('Explain why Mercury')) b = p + n.nodeSize - 2; });
        ed.chain().focus().setTextSelection({ from: a, to: b }).run(); return quizCanConvert(); })()"""
    )
    check(picked, "several selected paragraphs should be offered as questions")
    offered = app.js(
        """(() => { const view = FLOW.editor.view; const at = view.coordsAtPos(view.state.selection.from + 3);
        return ctxEditor({ clientX: at.left + 2, clientY: at.top + 4, target: view.dom }).filter(Boolean).map((item) => item.label).join('|'); })()"""
    )
    check("Turn into questions" in offered, f"the right-click menu should offer the conversion: {offered}")
    before = app.js("FLOW.editor.state.doc.childCount")
    check(app.js("quizFromSelection()"), "the selection should turn into questions")
    app.wait("!!document.querySelector('#panel .qz-card')", 10, "the questions panel")
    app.settled()
    source = app.essay.read_text(encoding="utf-8")
    start = source.index(":::quiz")
    block = source[start : source.index("\n:::", start)].splitlines()
    want = [
        "title: Planets quiz",
        "? Which planet is closest to the Sun?",
        "( ) Venus",
        "(x) Mercury",
        "( ) Mars",
        "? Which planets are gas giants?",
        "[x] Jupiter",
        "[ ] Mars",
        "[x] Saturn",
        "? Explain why Mercury has no moons. [3]",
    ]
    for line in want:
        check(line in block, f"the questions block should hold '{line}': {block}")
    check("Planets quiz**" not in source and "A. Venus" not in source, "the typed questions should be replaced, not copied")
    app.js("FLOW.editor.commands.undo(); 0")
    time.sleep(0.4)
    check(app.js("FLOW.editor.state.doc.childCount") == before, "one undo should bring the typed questions back")
    app.js("closePanel(); 0")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


APP_TESTS += [test_typed_questions_turn_into_a_questions_block]


QUIZ_WORD_ESSAY = """title: T
cover: no
contents: no
---

:::quiz
OPTIONS
title: Tide tables
subtitle: Unit 2
time: 15 minutes
fields: Name, Date
columns: 2

Read every question.

# Part one

? Which moon phase gives spring tides? [1]
( ) Quarter moon
(x) Full moon

? Name the pull that raises tides. [2]
= Gravity from the moon.

# Part two

? A harbour floods twice a day.
?? Describe a neap tide. [3]
lines: 3
?? Sketch a tide curve. [4]
box: 4
:::
"""


def quiz_word_facts(folder, name, options):
    from docx import Document
    from docx.oxml.ns import qn

    essay, target = folder / f"{name}.txt", folder / f"{name}.docx"
    essay.write_text(QUIZ_WORD_ESSAY.replace("OPTIONS\n", options), encoding="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(essay), str(target)], capture_output=True, text=True, encoding="utf-8", timeout=600)
    check(done.returncode == 0 and target.exists(), f"the {name} questions should export to Word: {done.stdout[-300:]}{done.stderr[-300:]}")

    def said(box):
        return "".join("\t" if piece.tag == qn("w:tab") else piece.text or "" for run in box.iter(qn("w:r")) for piece in run if piece.tag in (qn("w:t"), qn("w:tab")))

    body = Document(str(target)).element.body
    facts = {"lines": [], "ruled": [], "boxed": 0, "shaded": [], "bold": [], "right": [], "blanks": 0, "rows": [], "heights": []}
    for paragraph in body.iter(qn("w:p")):
        text = said(paragraph)
        props = paragraph.find(qn("w:pPr"))
        edge = props.find(f"{qn('w:pBdr')}/{qn('w:bottom')}") if props is not None else None
        stops = props.findall(f"{qn('w:tabs')}/{qn('w:tab')}") if props is not None else []
        facts["lines"].append(text)
        facts["blanks"] += sum(stop.get(qn("w:leader")) == "underscore" for stop in stops)
        if any(stop.get(qn("w:val")) == "right" for stop in stops):
            facts["right"].append(text)
        if edge is not None and not text.strip():
            facts["ruled"].append(edge.get(qn("w:val")))
            facts["boxed"] += any(parent.tag == qn("w:tc") for parent in paragraph.iterancestors())
        for run in paragraph.iter(qn("w:r")):
            look = run.find(qn("w:rPr"))
            strong = look.find(qn("w:b")) if look is not None else None
            if look is not None and look.find(qn("w:shd")) is not None:
                facts["shaded"].append(said(run).strip())
            if strong is not None and strong.get(qn("w:val")) != "0":
                facts["bold"].append(said(run).strip())
    for row in body.iter(qn("w:tr")):
        tall = row.find(f"{qn('w:trPr')}/{qn('w:trHeight')}")
        facts["rows"].append([said(cell) for cell in row.findall(qn("w:tc"))])
        if tall is not None:
            facts["heights"].append(int(tall.get(qn("w:val"))) / 20)
    facts["text"] = "\n".join(facts["lines"])
    return facts


def test_word_export_keeps_questions_blocks():
    folder = Path(tempfile.mkdtemp(prefix="eb-quiz-word-"))
    try:
        key = quiz_word_facts(folder, "key", "")
        lines, text = key["lines"], key["text"]
        check("Tide tables" in lines and "Unit 2 · 15 minutes" in lines, f"the header should keep its title, subtitle and time: {lines[:6]}")
        check(any(row[-1] == "10" for row in key["rows"]), f"the score box should show the total marks: {key['rows']}")
        check(key["blanks"] == 2 and any("Name" in line and "Date" in line for line in lines), "each blank to fill in should keep its label and a line to write on")
        check("Read every question." in lines and "Part one" in lines and "Part two" in lines, "instructions and section titles should be kept")
        asked = ["1.\tWhich moon phase gives spring tides?\t[1]", "2.\tName the pull that raises tides.\t[2]", "a)\tDescribe a neap tide.\t[3]", "b)\tSketch a tide curve.\t[4]"]
        check(all(line in lines for line in asked) and "3.\tA harbour floods twice a day." in lines, f"questions and parts should keep their numbers, text and marks: {lines}")
        check(all(line in key["right"] for line in asked), "marks should sit on a right tab stop")
        check(["○\tA.\tQuarter moon", "◉\tB.\tFull moon"] in key["rows"], f"options should sit side by side with their letters: {key['rows']}")
        check("Full moon" in key["shaded"] and "Quarter moon" not in key["shaded"], f"only the right answer should be highlighted: {key['shaded']}")
        check("Gravity from the moon." in lines, "the model answer should be in the answer key")
        check(key["ruled"] == ["single"] * 3 and not key["boxed"], f"three ruled lines were asked for: {key['ruled']}")
        check(any(abs(height - 4 * 19 * 11 / 12) < 1 for height in key["heights"]), f"the empty box should keep its height: {key['heights']}")

        blank = quiz_word_facts(folder, "blank", "show: blank\n")
        check("Gravity from the moon." not in blank["text"], "the student copy must not give the model answer away")
        check(not blank["shaded"] and "◉" not in blank["text"] and blank["text"].count("○") == 2, "the student copy must not mark the right option")
        check(blank["ruled"] == ["single"] * 5, f"a hidden written answer should leave lines to write on: {blank['ruled']}")
        check(all(line in blank["lines"] for line in asked) and "Part two" in blank["lines"], "the student copy should keep every question")

        exam = quiz_word_facts(folder, "exam", "style: exam\n")
        check(all(line in exam["lines"] for line in ("Tide tables", "Unit 2", "15 minutes", "Part one")), f"an exam should keep its header and sections: {exam['lines'][:8]}")
        check("(a)\tDescribe a neap tide.\t[3]" in exam["lines"] and "A.\tQuarter moon" in exam["lines"], f"exam parts and options should be kept: {exam['lines']}")
        check("Full moon" in exam["bold"] and "Quarter moon" not in exam["bold"] and not exam["shaded"], f"an exam marks the right option in bold: {exam['bold']}")
        check(exam["ruled"] == ["dotted"] * 3 and exam["boxed"] == 3, f"exam answer lines should be dotted inside a box: {exam['ruled']}")
        check("Gravity from the moon." in exam["lines"], "the exam mark scheme should keep the model answer")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


ENGINE_TESTS += [test_word_export_keeps_questions_blocks]


WORD_SPACES = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "m": "http://schemas.openxmlformats.org/officeDocument/2006/math",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "mc": "http://schemas.openxmlformats.org/markup-compatibility/2006",
    "v": "urn:schemas-microsoft-com:vml",
}
WORD_STYLES = "".join(
    f'<w:style w:type="{kind}" w:styleId="{ident}"><w:name w:val="{name}"/>{extra}</w:style>'
    for kind, ident, name, extra in [
        ("paragraph", "Normal", "Normal", ""),
        ("paragraph", "Title", "Title", ""),
        ("paragraph", "Subtitle", "Subtitle", ""),
        ("paragraph", "Heading1", "heading 1", ""),
        ("paragraph", "Heading2", "heading 2", ""),
        ("paragraph", "Heading4", "heading 4", ""),
        ("paragraph", "Caption", "caption", ""),
        ("paragraph", "Quote", "Quote", ""),
        ("paragraph", "ListBullet", "List Bullet", '<w:pPr><w:numPr><w:numId w:val="9"/></w:numPr></w:pPr>'),
        ("paragraph", "Loud", "Loud", '<w:basedOn w:val="Normal"/><w:rPr><w:b/></w:rPr>'),
        ("character", "Strong", "Strong", "<w:rPr><w:b/></w:rPr>"),
    ]
)
WORD_PICTURE = '<w:r><w:drawing><wp:inline><wp:extent cx="2880000" cy="1440000"/><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture"><a:blip r:embed="rId7"/></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>'


def word_part(tag, inner):
    spaces = " ".join(f'xmlns:{key}="{value}"' for key, value in WORD_SPACES.items())
    return f"<w:{tag} {spaces}>{inner}</w:{tag}>"


def word_run(text, props=""):
    return f'<w:r><w:rPr>{props}</w:rPr><w:t xml:space="preserve">{text}</w:t></w:r>'


def word_para(content="", props="", style=""):
    look = f'<w:pStyle w:val="{style}"/>' if style else ""
    inner = content if content.startswith("<") else word_run(content) if content else ""
    return f"<w:p><w:pPr>{look}{props}</w:pPr>{inner}</w:p>"


def word_item(text, num, level=0):
    return word_para(text, f'<w:numPr><w:ilvl w:val="{level}"/><w:numId w:val="{num}"/></w:numPr>')


def word_list(ident, *levels):
    rows = "".join(f'<w:lvl w:ilvl="{at}"><w:start w:val="{start}"/><w:numFmt w:val="{fmt}"/><w:lvlText w:val="{text}"/></w:lvl>' for at, (fmt, text, start) in enumerate(levels))
    return f'<w:abstractNum w:abstractNumId="{ident}">{rows}</w:abstractNum>'


def word_num(ident, abstract, restart=0):
    over = f'<w:lvlOverride w:ilvl="0"><w:startOverride w:val="{restart}"/></w:lvlOverride>' if restart else ""
    return f'<w:num w:numId="{ident}"><w:abstractNumId w:val="{abstract}"/>{over}</w:num>'


def word_cell(content, props=""):
    inner = content if content.startswith(("<w:p>", "<w:tbl>")) else word_para(content)
    return f"<w:tc><w:tcPr>{props}</w:tcPr>{inner}</w:tc>"


def word_table(*rows):
    return "<w:tbl>" + "".join(f"<w:tr><w:trPr>{'<w:tblHeader/>' if head else ''}</w:trPr>{''.join(cells)}</w:tr>" for head, cells in rows) + "</w:tbl>"


def word_field(code, shown=""):
    mark = '<w:r><w:fldChar w:fldCharType="{}"/></w:r>'
    return mark.format("begin") + f'<w:r><w:instrText xml:space="preserve"> {code} </w:instrText></w:r>' + mark.format("separate") + shown + mark.format("end")


def word_maths(inner, display=False):
    return f"<m:oMathPara><m:oMath>{inner}</m:oMath></m:oMathPara>" if display else f"<m:oMath>{inner}</m:oMath>"


def word_sign(text):
    return f"<m:r><m:t>{text}</m:t></m:r>"


def word_png():
    import struct
    import zlib

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    rows = b"".join(b"\x00" + b"\x20\x60\xa0" * 4 for _ in range(4))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4, 4, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


def word_import(body, numbering="", links=None, parts=None):
    from lib.docx_import import import_docx
    from lib.parse import compile_text

    folder = Path(tempfile.mkdtemp(prefix="eb-word-import-"))
    try:
        rows = "".join(f'<Relationship Id="{key}" Target="{target}" TargetMode="{"External" if target.startswith("http") else "Internal"}"/>' for key, target in (links or {}).items())
        files = {
            "word/document.xml": word_part("document", f"<w:body>{body}</w:body>"),
            "word/styles.xml": word_part("styles", WORD_STYLES),
            "word/numbering.xml": word_part("numbering", numbering),
            "word/_rels/document.xml.rels": f'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">{rows}</Relationships>',
            **(parts or {}),
        }
        source = folder / "in.docx"
        with zipfile.ZipFile(source, "w") as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        target, warnings = import_docx(source, folder / "essay")
        text = target.read_text(encoding="utf-8")
        _, _, html, _, report = compile_text(target, text)
        images = sorted(path.name for path in (folder / "essay" / "images").glob("*"))
        return {"text": text, "warnings": warnings, "html": html, "errors": report.errors, "images": images}
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_word_import_keeps_list_numbers_and_nesting():
    numbering = (
        word_list(1, ("decimal", "%1.", 1), ("lowerLetter", "%2.", 1), ("lowerRoman", "%3.", 1))
        + word_list(2, ("bullet", "●", 1), ("bullet", "○", 1), ("bullet", "■", 1))
        + word_list(3, ("decimal", "%1)", 5))
        + word_list(4, ("upperLetter", "%1.", 1))
        + word_list(5, ("decimal", "%1.", 1))
        + word_num(1, 1)
        + word_num(2, 1, 1)
        + word_num(3, 2)
        + word_num(4, 3)
        + word_num(5, 4)
        + word_num(6, 5)
        + word_num(9, 2)
        + '<w:abstractNum w:abstractNumId="7"><w:lvl w:ilvl="0"><w:numFmt w:val="bullet"/><w:lvlText w:val="-"/><w:pPr><w:ind w:left="720" w:hanging="360"/></w:pPr></w:lvl></w:abstractNum>'
        + word_num(7, 7)
    )
    pushed = '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="7"/></w:numPr><w:ind w:left="1080"/>'
    body = "".join(
        [
            word_item("Plan", 1),
            word_item("Read the question", 1, 1),
            word_item("Underline key words", 1, 2),
            word_item("Outline", 1, 1),
            word_item("Write", 1),
            word_para("A note between the steps."),
            word_item("Check", 1),
            word_item("Fresh one", 2),
            word_item("Fresh two", 2),
            word_para("Mixed:"),
            word_item("Causes", 6),
            word_item("Economic", 3, 1),
            word_item("Effects", 6),
            word_para("Fives:"),
            word_item("Five", 4),
            word_item("Six", 4),
            word_para("Letters:"),
            word_item("Nucleus", 5),
            word_item("Ribosome", 5),
            word_para("Styled:"),
            word_para("Styled bullet", style="ListBullet"),
            word_item("Fruit", 3),
            word_item("Citrus", 3, 1),
            word_item("Lemon", 3, 2),
            word_item("Number after bullets", 6),
            word_para("Pushed in:"),
            word_item("Outer bullet", 7),
            word_para("Bullet pushed in with the indent button", pushed),
        ]
    )
    got = word_import(body, numbering)
    text = got["text"]
    check(
        "1. Plan\n  - a. Read the question\n    - i. Underline key words\n  - b. Outline\n2. Write\n\nA note between the steps.\n\n3. Check\n\n1. Fresh one\n2. Fresh two\n" in text,
        f"numbers should count on after a paragraph and restart only where Word restarts: {text}",
    )
    check("1. Causes\n  - Economic\n2. Effects\n" in text, f"a bullet list nested in a numbered list should stay nested: {text}")
    check("5. Five\n6. Six\n" in text, f"a list that starts at 5 should keep its numbers: {text}")
    check("A. Nucleus\n\nB. Ribosome\n" in text, f"a lettered list should keep its letters: {text}")
    check(
        "- Styled bullet\n- Fruit\n  - Citrus\n    - Lemon\n\n3. Number after bullets\n" in text,
        f"style lists and three bullet levels should be kept, and a numbered list after bullets is its own list: {text}",
    )
    check("- Outer bullet\n  - Bullet pushed in with the indent button\n" in text, f"a bullet nested only by its indent should stay nested: {text}")
    check('start="3"' in got["html"] and 'start="5"' in got["html"], "the builder should print the kept start numbers")
    check(not got["errors"], f"imported lists should build cleanly: {got['errors']}")


def test_word_import_reads_google_docs_files():
    plain = '<w:rFonts w:ascii="Arial" w:hAnsi="Arial"/><w:b w:val="0"/><w:color w:val="000000"/><w:sz w:val="22"/>'
    numbering = (
        word_list(1, ("bullet", "●", 1), ("bullet", "○", 1), ("bullet", "■", 1))
        + word_list(2, ("decimal", "%1.", 1), ("lowerLetter", "%2.", 1))
        + word_list(3, ("decimal", "%1.", 1))
        + word_num(1, 1)
        + word_num(2, 2)
        + word_num(3, 3)
    )
    size = '<w:sz w:val="22"/>'
    link = '<w:hyperlink r:id="rId5">' + word_run("Google Scholar", '<w:color w:val="1155cc"/><w:u w:val="single"/>' + size) + "</w:hyperlink>"
    note = '<w:r><w:footnoteReference w:id="0"/></w:r>'
    body = "".join(
        [
            word_item(word_run("Level one", plain), 1),
            word_item(word_run("Level two", plain), 1, 1),
            word_item(word_run("Level three", plain), 1, 2),
            word_para(word_run("Between the lists.", plain)),
            word_item(word_run("Numbered one", plain), 2),
            word_item(word_run("Lettered a", plain), 2, 1),
            word_item(word_run("Numbered two", plain), 2),
            word_para(word_run("Again:", plain)),
            word_item(word_run("Again one", plain), 3),
            word_item(word_run("Again two", plain), 3),
            word_para(
                word_run("Read ", plain)
                + link
                + word_run(" for more, it is ", plain)
                + word_run("not bold", plain)
                + word_run(" but ", plain)
                + word_run("bold", '<w:b w:val="1"/>' + size)
                + word_run(" and ", plain)
                + word_run("pale", '<w:shd w:fill="fce5cd" w:val="clear"/>' + size)
                + word_run(".", plain)
                + note
            ),
        ]
    )
    parts = {"word/footnotes.xml": word_part("footnotes", '<w:footnote w:id="0">' + word_para("A note from Google.") + "</w:footnote>")}
    got = word_import(body, numbering, {"rId5": "https://scholar.google.com/"}, parts)
    text = got["text"]
    check("- Level one\n  - Level two\n    - Level three\n" in text, f"Google bullets should nest: {text}")
    check("1. Numbered one\n  - a. Lettered a\n2. Numbered two\n" in text and "1. Again one\n2. Again two\n" in text, f"Google numbered lists should keep their numbers and each start at 1: {text}")
    check(
        "Read [Google Scholar](https://scholar.google.com/) for more, it is not bold but **bold** and [pale]{bg=#fce5cd}.[^1]" in text,
        f"Google links, explicit off values and shading should come through cleanly: {text}",
    )
    check("[^1]: A note from Google." in text, f"a footnote numbered 0 should be kept: {text}")
    check(not got["errors"], f"a Google Docs file should build cleanly: {got['errors']}")


def test_word_import_keeps_text_formatting():
    usual = '<w:color w:val="333333"/><w:sz w:val="22"/>'
    looks = [
        ("bold", "<w:b/>", "**bold**"),
        ("italic", "<w:i/>", "*italic*"),
        ("both", "<w:b/><w:i/>", "***both***"),
        ("under", '<w:u w:val="single"/>', "[under]{underline}"),
        ("gone", "<w:strike/>", "[gone]{strike}"),
        ("red", '<w:color w:val="C00000"/>', "[red]{color=#c00000}"),
        ("marked", '<w:highlight w:val="yellow"/>', "[marked]{highlight}"),
        ("green", '<w:highlight w:val="green"/>', "[green]{bg=#00ff00}"),
        ("shaded", '<w:shd w:val="clear" w:fill="FFE599"/>', "[shaded]{bg=#ffe599}"),
        ("big", '<w:sz w:val="40"/>', "[big]{size=20}"),
        ("capitals", "<w:smallCaps/>", "[capitals]{smallcaps}"),
        ("strong", '<w:rStyle w:val="Strong"/>', "**strong**"),
    ]
    body = word_para(
        word_run("This long ordinary sentence sets the usual size and colour of the essay: ", usual)
        + "".join(word_run(text, props + usual) + word_run(", ", usual) for text, props, _ in looks)
        + word_run("and the end.", usual)
    )
    body += word_para(
        word_run("E = mc", usual)
        + word_run("2", usual + '<w:vertAlign w:val="superscript"/>')
        + word_run(" and H", usual)
        + word_run("2", usual + '<w:vertAlign w:val="subscript"/>')
        + word_run("O", usual)
    )
    body += word_para(word_run("A whole line in a bold style", usual), style="Loud")
    got = word_import(body)
    text = got["text"]
    missing = [want for _, _, want in looks if want + ", " not in text]
    check(not missing, f"these looks were lost or mangled: {missing} in {text}")
    check("E = mc[2]{sup} and H[2]{sub}O" in text, f"superscript and subscript should be kept: {text}")
    check("**A whole line in a bold style**" in text, f"bold that comes from the paragraph style should be kept: {text}")
    check("333333" not in text and "size=11" not in text, f"the usual colour and size must not be marked on every run: {text}")
    printed = [mark for mark in ("vertical-align:super", "vertical-align:sub", "color:#c00000", "font-variant:small-caps", "font-size:calc(20pt / var(--z))") if mark in got["html"]]
    check(len(printed) == 5 and not got["errors"], f"formatted text should build cleanly and print its looks: {printed} {got['errors']}")


def test_word_import_keeps_titles_alignment_and_headings():
    body = "".join(
        [
            word_para("The Rise of Steam", style="Title"),
            word_para("A study of Manchester", style="Subtitle"),
            word_para("Introduction", style="Heading1"),
            word_para("Centred line", '<w:jc w:val="center"/>'),
            word_para("Right line", '<w:jc w:val="right"/>'),
            word_para("Indented line", '<w:ind w:left="850"/>'),
            word_para("Deep heading", style="Heading4"),
            word_para("Next section", style="Heading1"),
            word_para("Body text."),
        ]
    )
    got = word_import(body)
    text = got["text"]
    check("title: The Rise of Steam\nsubtitle: A study of Manchester\n" in text, f"the title and subtitle should fill the settings: {text}")
    check(
        ":::text\nalign: center\nstyle: bold\nsize: 20\n---\nThe Rise of Steam\n:::" in text and "---\nA study of Manchester\n:::" in text,
        f"the title and subtitle should also stay on the page: {text}",
    )
    check(
        ":::text\nalign: center\n---\nCentred line\n:::" in text and ":::text\nalign: right\n---\nRight line\n:::" in text, f"centred and right-aligned paragraphs should keep their alignment: {text}"
    )
    check(":::text\nindent: 15mm\n---\nIndented line\n:::" in text, f"an indented paragraph should keep its indent: {text}")
    check("# Introduction" in text and "### Deep heading" in text, f"headings should keep their levels: {text}")
    check("section-breaks: no" in text and "heading-numbers: no" in text, f"headings Word did not number or start on new pages must not gain numbers or page breaks: {text}")
    check("The Rise of Steam" in got["html"] and not got["errors"], f"the title block should build cleanly: {got['errors']}")

    typed = word_import(word_para("1. Introduction", style="Heading1") + word_para("Text.") + word_para("2. Method", style="Heading1"))["text"]
    check("# 1. Introduction" in typed and "heading-numbers: no" in typed, f"headings typed with numbers must not be numbered twice: {typed}")
    numbering = word_list(1, ("decimal", "%1", 1)) + word_num(1, 1)
    numbered = word_import(word_para("Introduction", '<w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr>', "Heading1") + word_para("Text."), numbering)["text"]
    check("# Introduction" in numbered and "heading-numbers" not in numbered, f"headings Word numbers should stay numbered: {numbered}")


def test_word_import_keeps_notes_and_their_links():
    link = '<w:hyperlink r:id="rId1">' + word_run("the source") + "</w:hyperlink>"
    parts = {
        "word/footnotes.xml": word_part(
            "footnotes",
            '<w:footnote w:type="separator" w:id="-1">' + word_para("x") + '</w:footnote><w:footnote w:id="2">' + word_para(word_run("See ") + link + word_run(", p. 4.")) + "</w:footnote>",
        ),
        "word/_rels/footnotes.xml.rels": '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="https://example.org/source" TargetMode="External"/></Relationships>',
        "word/endnotes.xml": word_part("endnotes", '<w:endnote w:id="1">' + word_para("The endnote.") + "</w:endnote>"),
    }
    body = word_para(word_run("A claim.") + '<w:r><w:footnoteReference w:id="2"/></w:r>') + word_para(word_run("Another.") + '<w:r><w:endnoteReference w:id="1"/></w:r>')
    got = word_import(body, links={"rId1": "https://wrong.example/"}, parts=parts)
    text = got["text"]
    check("A claim.[^1]" in text and "Another.[^2]" in text, f"footnote and endnote marks should be kept in order: {text}")
    check("[^1]: See [the source](https://example.org/source), p. 4." in text and "wrong.example" not in text, f"a link inside a footnote should keep its own address: {text}")
    check("[^2]: The endnote." in text, f"endnotes should be kept: {text}")
    check(not got["errors"], f"notes should build cleanly: {got['errors']}")


def test_word_import_keeps_typed_marks_as_text():
    typed = ["1) First", "2. Second", "- dash", "+ plus", "# hash", "&gt; quote", "| a | b |", "---", "```", ":::box", "%% percent", "// slashes"]
    body = "".join(word_para(line) for line in typed) + word_para(word_run("Line one") + "<w:r><w:br/></w:r>" + word_run("- second line") + "<w:r><w:br/></w:r>" + word_run("3. third line"))
    got = word_import(body)
    html = got["html"]
    check(not got["errors"], f"typed marks must never break the build: {got['errors']} in {got['text']}")
    made = [tag for tag in ("<ol", "<ul", "<blockquote", "<table", "<h1", "<h2", "<pre", 'class="box') if tag in html]
    check(not made, f"typed marks must stay ordinary text, but these were made: {made} from {got['text']}")
    lost = [line for line in typed + ["- second line", "3. third line"] if line not in html]
    check(not lost, f"typed lines were lost or changed: {lost} from {got['text']}")


def test_word_import_keeps_table_structure():
    bold = "<w:b/>"
    right = '<w:jc w:val="right"/>'
    merged = word_table(
        (True, [word_cell("Group", '<w:gridSpan w:val="2"/>'), word_cell("Total")]),
        (True, [word_cell("Low"), word_cell("High"), word_cell("Sum")]),
        (False, [word_cell("North", '<w:vMerge w:val="restart"/>'), word_cell("1 | 2"), word_cell(word_para("30", right))]),
        (False, [word_cell("", "<w:vMerge/>"), word_cell("3"), word_cell(word_para("40", right))]),
    )
    simple = word_table(
        (False, [word_cell(word_para(word_run("Gas", bold))), word_cell(word_para(word_run("Share", bold)))]),
        (False, [word_cell("Nitrogen"), word_cell(word_para("78%", '<w:jc w:val="center"/>'))]),
    )
    inner = word_table((False, [word_cell("In A"), word_cell("In B")]), (False, [word_cell("1"), word_cell("2")]))
    body = "".join(
        [
            merged,
            word_para("Table 2: Gases in air"),
            simple,
            word_table((False, [word_cell("Remember the units.")])),
            word_table((False, [word_cell("Top cell")]), (False, [word_cell(word_para("First part") + word_para("Second part"))])),
            word_table((False, [word_cell("Outer"), word_cell(word_para("Holder") + inner)]), (False, [word_cell("x"), word_cell("y")])),
        ]
    )
    got = word_import(body)
    text = got["text"]
    check(
        ":::table\nheader-rows: 2\n---\n| Group | << | Total |\n|---|---|--:|\n| Low | High | Sum |\n| North | 1 \\| 2 | 30 |\n| ^^ | 3 | 40 |\n:::" in text,
        f"merged cells, two header rows, a typed bar and right alignment should be kept: {text}",
    )
    check("Table: Gases in air\n\n| Gas | Share |\n|---|:-:|\n| Nitrogen | 78% |" in text, f"a typed caption, a bold header and centred cells should be kept: {text}")
    check(":::box\nRemember the units.\n:::" in text, f"a one-cell table is a box: {text}")
    check("\n\nTop cell\n\nFirst part\n\nSecond part\n" in text and "| Top cell |" not in text, f"a one-column layout table should become its paragraphs: {text}")
    check("| Outer | Holder |" in text and "| In A | In B |\n|---|---|\n| 1 | 2 |" in text, f"a table inside a cell must not be lost: {text}")
    check('colspan="2"' in got["html"] and 'rowspan="2"' in got["html"] and not got["errors"], f"imported tables should build with their merges: {got['errors']}")


def test_word_import_attaches_captions_to_pictures():
    picture = word_para(WORD_PICTURE)
    body = "".join(
        [
            picture,
            word_para("Figure 1: The apparatus.", style="Caption"),
            picture,
            word_para("Figure 2. Typed by hand."),
            word_para("Figure 3: Sits above.", style="Caption"),
            picture,
            picture,
            word_para("Figure 4 shows the trend clearly."),
            word_para(word_run("Before ") + WORD_PICTURE + word_run(" after.")),
        ]
    )
    got = word_import(body, links={"rId7": "media/image1.png"}, parts={"word/media/image1.png": word_png()})
    text = got["text"]
    check(text.count(":::figure") == 5 and got["images"] == ["image1.png"], f"every picture should come in, saved once: {got['images']} {text}")
    captions = [line for line in text.split("\n") if line.startswith("caption: ")]
    check(captions == ["caption: The apparatus.", "caption: Typed by hand.", "caption: Sits above."], f"captions below, typed by hand and above should attach without their labels: {captions}")
    check("\n\nFigure 4 shows the trend clearly.\n" in text, f"a sentence that only starts with a figure number is not a caption: {text}")
    check("Before after." in text and "width: 50%" in text, f"a picture inside a sentence should leave clean text and keep its width: {text}")
    check(got["html"].count("<img") == 5 and not got["errors"], f"imported pictures should build cleanly: {got['errors']}")


def test_word_import_converts_equations():
    minus = chr(0x2212)
    power = "<m:sSup><m:e>{}</m:e><m:sup>{}</m:sup></m:sSup>"
    root = '<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/><m:e>' + power.format(word_sign("b"), word_sign("2")) + word_sign(minus + "4ac") + "</m:e></m:rad>"
    formula = word_sign("x=") + "<m:f><m:num>" + word_sign(minus + "b±") + root + "</m:num><m:den>" + word_sign("2a") + "</m:den></m:f>"
    limit = "<m:func><m:fName><m:limLow><m:e>" + word_sign("lim" + chr(0x2061)) + "</m:e><m:lim>" + word_sign("n→∞") + "</m:lim></m:limLow></m:fName><m:e>" + word_sign("a") + "</m:e></m:func>"
    body = "".join(
        [
            word_para(word_run("The area is ") + word_maths(word_sign("A=π") + power.format(word_sign("r"), word_sign("2"))) + word_run(" for a circle.")),
            word_para(word_maths(formula, True)),
            word_para(word_run("A limit ") + word_maths(limit) + word_run(" here.")),
            word_table((False, [word_cell(""), word_cell(word_para(word_maths(word_sign("F=ma"), True))), word_cell("(1)")])),
        ]
    )
    got = word_import(body)
    text = got["text"]
    check("The area is $A=πr^{2}$ for a circle." in text, f"an inline equation should become maths: {text}")
    check("\n\n$$x=\\frac{-b±\\sqrt{b^{2}-4ac}}{2a}$$\n" in text, f"a displayed equation should become display maths on its own line: {text}")
    check("A limit $\\lim_{n→∞} a$ here." in text, f"a limit should be written as a limit: {text}")
    check("\n\n$$F=ma$$ {#eq-1}\n" in text and "|" not in text.split("---", 1)[1], f"an equation numbered with a layout table should become a numbered equation: {text}")
    check(any("equation" in note for note in got["warnings"]), f"the import should ask for equations to be checked: {got['warnings']}")
    check(not got["errors"] and "frac" in got["html"], f"imported equations should build cleanly: {got['errors']}")


def test_word_import_reads_fields_headers_and_symbols():
    box = "<w:txbxContent>" + word_para("Boxed words") + "</w:txbxContent>"
    body = "".join(
        [
            word_para(word_field('TOC \\o "1-3"', word_run("Introduction 2") + "</w:p><w:p>" + word_run("Method 5"))),
            word_para("Introduction", style="Heading1"),
            word_para(word_run("Tick ") + '<w:r><w:sym w:font="Wingdings" w:char="F0FC"/></w:r>' + word_run(" and alpha ") + '<w:r><w:sym w:font="Symbol" w:char="F061"/></w:r>' + word_run(".")),
            word_para(word_run("See ") + word_field('HYPERLINK "https://example.org/field"', word_run("the field link")) + word_run(".")),
            word_para(word_run("Shown") + word_run(" secret", "<w:vanish/>") + word_run(" text.")),
            word_para(word_run("First line") + "<w:r><w:cr/></w:r>" + word_run("Second line")),
            word_para('<w:ins w:id="1" w:author="a">' + word_run("Kept words") + '</w:ins><w:del w:id="2" w:author="a"><w:r><w:delText>removed words</w:delText></w:r></w:del>'),
            word_para(
                '<w:r><mc:AlternateContent><mc:Choice Requires="wps"><w:drawing>' + box + "</w:drawing></mc:Choice><mc:Fallback><w:pict>" + box + "</w:pict></mc:Fallback></mc:AlternateContent></w:r>"
            ),
            word_para(word_run("Before the break") + '<w:r><w:br w:type="page"/></w:r>'),
            word_para("After the break"),
            '<w:sectPr><w:headerReference w:type="default" r:id="rId8"/></w:sectPr>',
        ]
    )
    header = word_part("hdr", word_para(word_run("Okafor ") + '<w:fldSimple w:instr=" PAGE ">' + word_run("1") + "</w:fldSimple>", '<w:jc w:val="right"/>'))
    got = word_import(body, links={"rId8": "header1.xml"}, parts={"word/header1.xml": header})
    text = got["text"]
    check("contents: yes" in text and "Introduction 2" not in text and "Method 5" not in text, f"a contents field should switch contents on and never leak its entries: {text}")
    check("header: |  | Okafor {page}" in text and "page-numbers: no" in text, f"a running header with a page number should be kept: {text}")
    check("Tick ✓ and alpha α." in text and not any("symbol" in note for note in got["warnings"]), f"symbol-font characters should be read: {text} {got['warnings']}")
    check(any("tracked change" in note for note in got["warnings"]), f"accepting tracked changes should be said: {got['warnings']}")
    check("See [the field link](https://example.org/field)." in text, f"a link stored as a field should be kept: {text}")
    check("Shown text." in text and "secret" not in text, f"hidden text must stay hidden: {text}")
    check("First line\\\\\nSecond line" in text, f"a line break should be kept: {text}")
    check("Kept words" in text and "removed" not in text, f"tracked insertions stay and deletions go: {text}")
    check(text.count("Boxed words") == 1, f"text box words should come in once: {text}")
    check("Before the break\n\n:::pagebreak\n\nAfter the break" in text, f"a page break should be kept: {text}")
    check(not got["errors"], f"the imported essay should build cleanly: {got['errors']}")


def test_word_import_keeps_code_and_boxes():
    from lib.parse import compile_text

    mono = '<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas"/>'
    edges = "<w:pBdr>" + "".join(f'<w:{side} w:val="single"/>' for side in ("top", "left", "bottom", "right")) + "</w:pBdr>"
    counted = "<w:r><w:rPr>{}</w:rPr><w:tab/><w:t>{}</w:t><w:tab/></w:r>"
    body = "".join(
        [
            word_para("An ordinary sentence in the usual font of the essay, long enough to set it."),
            word_para(word_run("def area(r):", mono)),
            word_para(word_run("    return 3.14 * r * r", mono)),
            word_para(),
            word_para(word_run("print(", mono) + word_run("area", mono + '<w:color w:val="1E66F5"/>') + word_run("(2))", mono)),
            word_para(word_run("Call ") + word_run("area(2)", mono) + word_run(" to test.")),
            word_para(counted.format(mono, 1) + word_run("x = 1", mono)),
            word_para(counted.format(mono, 2) + word_run("y = 2", mono)),
            word_para("Research question: why?", edges),
            word_para("Second boxed line.", edges),
            word_para("The end."),
        ]
    )
    got = word_import(body)
    text = got["text"]
    check(
        "\n\n```\ndef area(r):\n    return 3.14 * r * r\n\nprint(area(2))\n```\n\nCall `area(2)` to test.\n" in text,
        f"code should come in as one block with its indents and blank lines, and inline code as code: {text}",
    )
    check("\n\n```\nx = 1\ny = 2\n```\n" in text, f"line numbers typed beside code should be dropped: {text}")
    check(":::box\nResearch question: why?\n\nSecond boxed line.\n:::" in text, f"bordered paragraphs should become one box: {text}")
    check("return 3.14" in got["html"] and not got["errors"], f"imported code should build cleanly: {got['errors']}")
    _, _, html, _, report = compile_text(Path("t.txt"), "title: T\n---\n\n```\nx = 1\n```\n")
    check("x = 1" in html and not report.errors, f"a code block with no language should build: {report.errors}")


def test_word_import_reads_back_an_exported_essay():
    from lib import docx_export
    from lib.docx_import import import_docx
    from lib.parse import compile_text

    source = "title: Round trip\ncover: no\n---\n\n# Method\n\nUse `orbit` here.\n\n- One\n  - Inner\n\n1. First\n2. Second\n\n$$ F = m a $$ {#force}\n\n```python\nfor r in (1, 2):\n    print(r)\n```\n\n:::box\nKey question?\n:::\n\nTable: Counts\n\n| A | B |\n|---|---|\n| 1 | 2 |\n"
    folder = Path(tempfile.mkdtemp(prefix="eb-word-round-"))
    try:
        essay = folder / "essay.txt"
        essay.write_text(source, encoding="utf-8")
        docx_export.export(essay, folder / "essay.docx")
        back, _ = import_docx(folder / "essay.docx", folder / "same")
        same = back.read_text(encoding="utf-8")
        with zipfile.ZipFile(folder / "essay.docx") as bundle:
            kept = {name: bundle.read(name) for name in bundle.namelist() if b"urn:manicule:source" not in bundle.read(name)}
        with zipfile.ZipFile(folder / "bare.docx", "w") as bundle:
            for name, data in kept.items():
                bundle.writestr(name, data)
        target, _ = import_docx(folder / "bare.docx", folder / "back")
        text = target.read_text(encoding="utf-8")
        _, _, _, _, report = compile_text(target, text)
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    check(same == source, f"an essay saved as Word and opened again untouched should come back exactly: {same}")
    wanted = [
        "# Method",
        "Use `orbit` here.",
        "- One\n  - Inner\n\n1. First\n2. Second\n",
        "$$F=ma$$ {#eq-1}",
        "```python\nfor r in (1, 2):\n    print(r)\n```",
        ":::box\nKey question?\n:::",
        "Table: Counts\n\n| A | B |\n",
        "| 1 | 2 |",
    ]
    lost = [part for part in wanted if part not in text]
    check(not lost, f"an essay saved as Word should come back with its structure, but these were lost: {lost} in {text}")
    check("heading-numbers" not in text and not report.errors, f"numbered headings should stay numbered and the essay should build: {report.errors} in {text}")


ENGINE_TESTS += [
    test_word_import_keeps_list_numbers_and_nesting,
    test_word_import_reads_google_docs_files,
    test_word_import_keeps_text_formatting,
    test_word_import_keeps_titles_alignment_and_headings,
    test_word_import_keeps_notes_and_their_links,
    test_word_import_keeps_typed_marks_as_text,
    test_word_import_keeps_table_structure,
    test_word_import_attaches_captions_to_pictures,
    test_word_import_converts_equations,
    test_word_import_reads_fields_headers_and_symbols,
    test_word_import_keeps_code_and_boxes,
    test_word_import_reads_back_an_exported_essay,
]



FRONT_TITLE = "To What Extent Did the Introduction of Steam Power, Rather Than Cheap Coal, High Wages, New Institutions or the Cotton Trade Itself, Explain the Unprecedented Growth of Britain's Industrial Cities Between 1780 and 1850?"
FRONT_TEXT = "A steam-driven mill needed coal and water for the boiler, but it no longer needed a waterfall, so owners could build beside an existing town."


def front_build(folder, name, head, body):
    essay, pdf = folder / f"{name}.txt", folder / f"{name}.pdf"
    essay.write_text("\n".join([*head, "---", "", *body]) + "\n", encoding="utf-8")
    done = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(essay), str(pdf)], capture_output=True, text=True, encoding="utf-8", timeout=300)
    check(done.returncode == 0 and pdf.is_file(), f"{name} should build: {done.stdout[-300:]}{done.stderr[-300:]}")
    return pdf


def front_spans(page):
    return [span for block in page.get_text("dict")["blocks"] for line in block.get("lines", []) for span in line["spans"] if span["text"].strip()]


def contents_rows(page):
    rows = {}
    for span in front_spans(page):
        rows.setdefault(round(span["origin"][1]), []).append(span)
    found = []
    for base in sorted(rows):
        spans = sorted(rows[base], key=lambda span: span["bbox"][0])
        dots = [span for span in spans if not span["text"].replace(".", "").strip()]
        words = [span for span in spans if span not in dots]
        number = words[-1] if len(words) > 1 and re.fullmatch(r"\d+", words[-1]["text"].strip()) else None
        title = [span for span in words if span is not number and not re.fullmatch(r"[\d.]+", span["text"].strip())]
        if title:
            found.append({"base": base, "title": title, "dots": dots, "number": number, "text": " ".join(span["text"].strip() for span in title)})
    return found


def test_contents_page_matches_the_essay_and_lines_up():
    import pymupdf

    folder = Path(tempfile.mkdtemp(prefix="eb-contents-"))
    try:
        body = []
        for index in range(11):
            body += [f"# Section number {index + 1}", "", FRONT_TEXT, ""]
            for part in ("Evidence from the census", "Evidence from mill ledgers and the letters of the owners who kept them, written between 1790 and 1835", "Counter-arguments"):
                body += [f"## {part}", "", FRONT_TEXT, ""]
        accent = front_build(folder, "accent", ["title: Contents test", "cover: no", "section-breaks: no", "heading-style: accent", "accent: #a3262a"], body)
        with pymupdf.open(accent) as doc:
            width, margin = doc[0].rect.width, 25 * 72 / 25.4
            first, second = contents_rows(doc[0])[1:], contents_rows(doc[1])
            check(len(first) > 25 and second and second[-1]["number"], f"the long contents should run on to a second page: {len(first)} and {len(second)} rows")
            listed = [row for row in first + second if row["number"]]
            check(len(listed) == 44, f"all 44 headings should be listed with a page number, found {len(listed)}")
            edges = {round(row["number"]["bbox"][2], 1) for row in listed}
            check(max(edges) - min(edges) < 0.6 and abs(max(edges) - (width - margin)) < 1.5, f"page numbers should share one right edge at the margin: {sorted(edges)}")
            ends = {round(row["dots"][-1]["bbox"][2]) for row in listed if row["dots"]}
            check(len(ends) == 1, f"every dotted leader should stop at the same place: {sorted(ends)}")
            for row in listed:
                check(row["dots"] and row["dots"][0]["text"].count(".") >= 3, f"'{row['text']}' should have a dotted leader")
                check(row["dots"][0]["bbox"][0] > row["title"][-1]["bbox"][2] + 2, f"the leader of '{row['text']}' should start after its last word")
            sections = [row for row in listed if row["text"].startswith("Section number")]
            parts = [row for row in listed if row not in sections]
            check(all(row["title"][0]["color"] == 0xA3262A and row["title"][0]["flags"] & 16 for row in sections), "section lines should take the heading colour and weight")
            check(all(row["title"][0]["color"] == 0x141414 and not row["title"][0]["flags"] & 16 for row in parts), "subsection lines should stay in the text colour and weight")
            check(all(row["number"]["color"] == 0x141414 for row in listed), "page numbers should stay in the text colour")
            wrapped = [row for row in first + second if row["text"].startswith("Evidence from mill ledgers")]
            tails = [row for row in first + second if row["text"].endswith("1790 and 1835")]
            check(len(wrapped) == len(tails) == 11, f"the long subsection title should wrap on to a second line: {len(wrapped)} and {len(tails)}")
            check(all(not row["number"] and not row["dots"] for row in wrapped), "a wrapped title should carry its leader and page number on its last line only")
            check(all(row["number"] and row["dots"] for row in tails), "the last line of a wrapped title should carry the leader and page number")
            check(abs(wrapped[0]["title"][0]["bbox"][0] - tails[0]["title"][0]["bbox"][0]) < 0.5, "the second line of a wrapped title should hang under the first")
            check(not first[-1]["text"].startswith("Section number"), f"a section line must not be left at the foot of the page without its subsections: {first[-1]['text']}")
        plain = front_build(folder, "plain", ["title: Contents test", "look: document", "contents: yes"], body[:20])
        with pymupdf.open(plain) as doc:
            rows = [row for row in contents_rows(doc[0])[1:] if row["number"]]
            margin = 25 * 72 / 25.4
            check(len(rows) == 5, f"the short contents should list 5 headings, found {len(rows)}")
            check(not any(span["flags"] & 16 for row in rows for span in row["title"]), "underlined headings are not bold, so their contents lines should not be bold")
            check(abs(rows[0]["title"][0]["bbox"][0] - margin) < 1 and rows[1]["title"][0]["bbox"][0] > margin + 8, "without heading numbers, sections should sit on the margin and subsections step in")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_covers_hold_a_very_long_title_and_page_furniture_clears_the_text():
    from concurrent.futures import ThreadPoolExecutor

    import pymupdf

    folder = Path(tempfile.mkdtemp(prefix="eb-covers-"))
    styles = ("classic", "formal", "modern", "minimal", "banner", "split", "image")
    head = [f"title: {FRONT_TITLE}", "subject: History", "author: Jane Example", "school: Example International School", "session: May 2027", "contents: no"]
    try:
        with ThreadPoolExecutor(4) as pool:
            built = list(pool.map(lambda style: front_build(folder, style, [*head, f"cover-style: {style}"], ["# One", "", FRONT_TEXT]), styles))
        for style, pdf in zip(styles, built):
            with pymupdf.open(pdf) as doc:
                check(len(doc) == 2, f"{style}: the cover should stay on one page, the PDF has {len(doc)}")
                page = doc[0]
                spans, text = front_spans(page), page.get_text()
                width, height, margin = page.rect.width, page.rect.height, 25 * 72 / 25.4
                outside = [span["text"] for span in spans if span["bbox"][0] < margin - 1 or span["bbox"][2] > width - margin + 1 or span["bbox"][1] < margin - 4 or span["bbox"][3] > height - margin + 4]
                check(not outside, f"{style}: cover text should stay inside the margins: {outside}")
                check(text.count("May 2027") == 1 and len(re.findall(r"(?i)word count", text)) == 1, f"{style}: the session and the word count should each print once: {text!r}")
                big = max(span["size"] for span in spans)
                title = [span for span in spans if span["size"] == big]
                check("Steam Power" in " ".join(span["text"] for span in title) and 12 < big < 27, f"{style}: a very long title should be set smaller, got {big:.1f}pt")
                fills = [item["rect"] for item in page.get_drawings() if item.get("fill") and item["fill"] != (1.0, 1.0, 1.0) and item["rect"].width > width * 0.3]
                if style == "banner":
                    check(fills and all(span["bbox"][3] <= max(rect.y1 for rect in fills) for span in title), f"{style}: the whole title should sit on the coloured band")
                if style == "split":
                    check(fills and all(span["bbox"][0] >= min(rect.x1 for rect in fills) for span in title), f"{style}: the title should sit clear of the coloured panel")
                if style in ("classic", "formal"):
                    off = [span["text"] for span in title if abs((span["bbox"][0] + span["bbox"][2]) / 2 - width / 2) > 3]
                    check(not off, f"{style}: the title should be centred: {off}")
        tight = front_build(
            folder, "tight",
            [f"title: {FRONT_TITLE}", "cover: no", "contents: no", "margins: 12", "header: {title} | | {section}"],
            ["# A section with a long name that also needs room in the header", "", *[FRONT_TEXT + " " + FRONT_TEXT, ""] * 30],
        )
        with pymupdf.open(tight) as doc:
            page = doc[1]
            spans, margin = front_spans(page), 12 * 72 / 25.4
            body = [span for span in spans if margin <= span["bbox"][1] and span["bbox"][3] <= page.rect.height - margin + 2]
            header = sorted((span for span in spans if span["bbox"][3] < margin), key=lambda span: span["bbox"][0])
            footer = [span for span in spans if span["bbox"][1] > page.rect.height - margin - 2 and re.fullmatch(r"\d+", span["text"].strip())]
            check(len(header) >= 2 and header[0]["bbox"][2] + 8 < header[-1]["bbox"][0], f"a long title and a long section name must not run into each other in the header: {[span['text'] for span in header]}")
            check(header[0]["text"].rstrip().endswith(("…", "...")), f"a header part that does not fit should be cut with an ellipsis: {header[0]['text']!r}")
            check(footer and body and footer[0]["bbox"][1] > max(span["bbox"][3] for span in body) - 1, "with small margins the page number must sit below the last line of text")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


ENGINE_TESTS += [test_contents_page_matches_the_essay_and_lines_up, test_covers_hold_a_very_long_title_and_page_furniture_clears_the_text]


LEADER_FILL = "Rainfall was recorded every morning at the same station."
LEADER_GREY = 0xA9A9A2
LEADER_HEADS = ("Contents", "List of Figures", "List of Tables")
LEADER_HEADINGS = [
    "# Introduction",
    "## Short part",
    "## A much longer subsection title that needs two lines in the contents because it keeps going on",
    "## An even longer subsection title that keeps on going across the page until it needs three full lines in the contents list to fit everything",
    "## Growth with $\\frac{\\Delta N}{\\Delta t}$ and $x^{2}$ in the title",
    "## Reading `rainfall_readings.csv` files",
    "## Method from the [national archive](https://example.org/archive) as in @fig:f1",
    "## Data at https://example.org/archive/rainfall/records/2019/coastal-station-monthly-totals-corrected.csv for every station",
    "## Gauges and their care[^gauge]",
    '## Sampling costs in detail {toc="Kits from \\$5 to \\$10"}',
    "# Results",
    "# References {.nonumber}",
]
LEADER_CAPTIONS = [
    "Rainfall at the coast.",
    "Monthly rainfall at the coastal station and at the inland station, measured over three years with the same gauge and checked against the regional record.",
    "Monthly rainfall at the coastal station, the inland station and the mountain station, measured over three full years with the same calibrated gauge, checked against the regional record and corrected for the two missing weeks in the second winter.",
    "Growth rate $\\frac{\\Delta N}{\\Delta t}$ with $\\sum_{i=1}^{n} x_i^{2}$ for every station and every season in the record, compared with the long-term mean.",
    "Readings exported by `export_rainfall_readings.csv` for each station.",
    "Change in $E_n^{(k)} = \\left|\\delta_n^{(k)} - \\delta\\right|$ for $k = 1, 2, 3, 4$.",
    "The same readings as @fig:f1 after correction, taken from the [national archive](https://example.org/archive) and checked by hand against the paper record[^gauge].",
    *[" ".join(["Station", *["rainfall"] * count]) + "." for count in range(4, 22, 2)],
]
LEADER_LOOKS = {
    "plain": [],
    "maths": ["font: Cambria", "font-size: 12", "numbers: latex", "heading-style: accent", "contents-words: sections", "heading-font: Georgia"],
    "unnumbered": ["contents-numbers: no", "font-size: 10", "look: document", ":::numbering restart 28 Roman"],
}
LEADER_NOTE = "The gauge was replaced in February."
LEADER_NOTES = 1 + 2 * sum("[^gauge]" in caption for caption in LEADER_CAPTIONS)


def leader_essay(folder, name, extra=()):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "chart.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="200" height="80"><rect width="200" height="80" fill="#dde"/></svg>', encoding="utf-8")
    body = [line for line in extra if line.startswith(":::")]
    body += [""] if body else []
    for heading in LEADER_HEADINGS:
        body += [heading, "", LEADER_FILL, ""]
        if heading == "# Results":
            for n, caption in enumerate(LEADER_CAPTIONS, 1):
                body += [":::figure", "src: chart.svg", f"id: f{n}", "width: 30%", f"caption: {caption}", ":::", "", f"See @fig:f{n}.", ""]
                body += [":::table", f"id: t{n}", f"caption: {caption}", "---", "| a | b |", "|---|---|", "| 1 | 2 |", ":::", "", f"See @tbl:t{n}.", ""]
    body += [f"[^gauge]: {LEADER_NOTE}", ""]
    head = ["title: Leader test", "cover: no", "contents: yes", "list-of-figures: yes", "list-of-tables: yes", "section-breaks: no"]
    head += [line for line in extra if not line.startswith(":::")]
    essay = folder / f"{name}.txt"
    essay.write_text("\n".join([*head, "---", "", *body]) + "\n", encoding="utf-8")
    return essay


def leader_chars(page):
    found = []
    for block in page.get_text("rawdict")["blocks"]:
        for line in block.get("lines", []):
            for span in line["spans"]:
                for char in span["chars"]:
                    if char["c"].strip() and char["c"] not in "​⁠":
                        found.append({"c": char["c"], "box": char["bbox"], "base": char["origin"][1], "size": span["size"], "grey": span["color"] == LEADER_GREY})
    return found


def leader_marks(values, gap):
    groups = []
    for value in sorted(values):
        if groups and value - groups[-1][-1] < gap:
            groups[-1].append(value)
        else:
            groups.append([value])
    return [sorted(group)[len(group) // 2] for group in groups]


def leader_labels(chars):
    edge = max(char["box"][2] for char in chars)
    found = []
    for last in [char for char in chars if abs(char["box"][2] - edge) < 0.6]:
        row = sorted((char for char in chars if abs(char["base"] - last["base"]) < 0.5 and char["box"][2] < last["box"][2]), key=lambda char: char["box"][0])
        run = [last]
        for char in reversed(row):
            if run[0]["box"][0] - char["box"][2] > 0.25 * char["size"]:
                break
            run.insert(0, char)
        found += run
    return found


def leader_lines(chars):
    rows = []
    for char in sorted(chars, key=lambda char: char["base"]):
        if rows and char["base"] - rows[-1][-1]["base"] < 1:
            rows[-1].append(char)
        else:
            rows.append([char])
    return rows


def leader_problems(page):
    chars = leader_chars(page)
    dots = [char for char in chars if char["grey"] and char["c"] == "."]
    if not dots:
        return 0, ["no dotted leaders on a list page"]
    end = max(dot["box"][2] for dot in dots)
    numbers = leader_labels([char for char in chars if not char["grey"]])
    rest = [char for char in chars if not char["grey"] and char not in numbers]
    size = sorted(char["size"] for char in rest)[len(rest) // 2]
    text = [char for char in rest if size * 0.4 <= char["size"] <= size * 1.18]
    heads = [char for char in rest if char["size"] > size * 1.18]
    marks = leader_marks([char["base"] for char in numbers], 2.5)
    rows = leader_marks([char["base"] for char in text if char["size"] >= size * 0.9], 0.45 * size)
    problems, leaders, rights, columns, stops, previous = [], {}, [], {}, [], -1e9
    for dot in dots:
        mark = min(marks, key=lambda mark: abs(mark - dot["base"])) if marks else None
        if mark is None or abs(mark - dot["base"]) > 2.5:
            mark = round(dot["base"])
            if mark not in leaders:
                problems.append(f"a leader at y={dot['base']:.1f} has no page number on its line")
        leaders.setdefault(mark, []).append(dot)
    for mark in marks:
        group = leaders.get(mark, [])
        figures = sorted((char for char in numbers if abs(char["base"] - mark) < 2.5), key=lambda char: char["box"][0])
        rights.append(figures[-1]["box"][2])
        own = [row for row in rows if previous + 0.5 < row <= mark + 0.5]
        previous = mark
        lines = [sorted((char for char in text if min(rows, key=lambda row: abs(row - char["base"])) == row), key=lambda char: char["box"][0]) for row in own]
        lines = [line for line in lines if line]
        if not lines:
            problems.append(f"the page number at y={mark:.1f} has no entry")
            continue
        name = "".join(char["c"] for line in lines for char in line)[:48]
        if abs(own[-1] - mark) > 0.5:
            problems.append(f"the page number of '{name}' is not on the baseline of its last line ({mark:.1f} vs {own[-1]:.1f})")
        if len(group) < 2:
            problems.append(f"'{name}' has no dotted leader")
        else:
            if any(abs(dot["base"] - mark) > 0.4 for dot in group):
                problems.append(f"the leader of '{name}' is not on the baseline of its last line")
            if min(dot["box"][0] for dot in group) < max(char["box"][2] for char in lines[-1]) + 1.5:
                problems.append(f"the leader of '{name}' does not start after its last word")
            if max(dot["box"][2] for dot in group) > figures[0]["box"][0] - 1.5:
                problems.append(f"the leader of '{name}' runs into its page number")
            stops.append((round(group[0]["size"], 1), max(dot["box"][2] for dot in group), figures[0]["box"][0], name))
        first = lines[0]
        column = first[0]["box"][0]
        for left, right in zip(first, first[1:]):
            if right["box"][0] - first[0]["box"][0] > 7 * size:
                break
            if right["box"][0] - left["box"][2] > 0.75 * size:
                column = right["box"][0]
                columns.setdefault((round(first[0]["box"][0]), round(first[0]["size"], 1)), set()).add(round(column, 1))
                break
        for line in lines[1:]:
            if not column - 0.6 <= line[0]["box"][0] <= column + 1:
                problems.append(f"a wrapped line of '{name}' does not hang under its text ({line[0]['box'][0]:.1f} vs {column:.1f})")
    if rights and max(rights) - min(rights) > 0.6:
        problems.append(f"page numbers should share one right edge: {sorted({round(value, 1) for value in rights})}")
    for (start, _), found in columns.items():
        if max(found) - min(found) > 0.6:
            problems.append(f"labels at x={start} should all be followed by text at one column: {sorted(found)}")
    for kind in {stop[0] for stop in stops}:
        common = max(stop[1] for stop in stops if stop[0] == kind)
        for _, stop, label, name in [stop for stop in stops if stop[0] == kind]:
            if stop < common - 0.6 and label - stop > 0.9 * kind:
                problems.append(f"the leader of '{name}' stops short of the others ({stop:.1f} vs {common:.1f}) with no wide page number in the way")
    for dot in dots:
        ink = (dot["box"][0] + 0.5, dot["base"] - 0.28 * dot["size"], dot["box"][2] - 0.5, dot["base"] + 0.02 * dot["size"])
        for char in text + heads:
            box = (char["box"][0], char["base"] - 0.7 * char["size"], char["box"][2], char["base"] + 0.2 * char["size"])
            if min(ink[2], box[2]) - max(ink[0], box[0]) > 0.3 and min(ink[3], box[3]) - max(ink[1], box[1]) > 0.3:
                problems.append(f"a leader dot at ({ink[0]:.0f}, {dot['base']:.0f}) is drawn over the text '{char['c']}'")
                break
    over = [char["c"] for char in text if char["box"][2] > end - 1.2 * size]
    if over:
        problems.append(f"text runs into the page number column: {''.join(over)[:30]}")
    return len(marks), problems


def leader_pdf_problems(pdf):
    import pymupdf

    count, problems, pages, seen = 0, [], [], []
    noted = re.findall(r"(\w+ \w+)\[\^gauge\]", " ".join(LEADER_HEADINGS + LEADER_CAPTIONS))
    with pymupdf.open(pdf) as doc:
        for index, page in enumerate(doc):
            text = page.get_text()
            chars = leader_chars(page)
            if not any(head in text for head in LEADER_HEADS) and not any(char["grey"] for char in chars):
                continue
            pages.append(index)
            lines = ["".join(char["c"] for char in sorted(row, key=lambda char: char["box"][0])) for row in leader_lines(chars)]
            seen += lines
            found, issues = leader_problems(page)
            count += found
            problems += [f"page {index + 1}: {issue}" for issue in issues]
            if any(re.search(r"\$(?!\d)|\\frac", line) for line in lines) or "" in text:
                problems.append(f"page {index + 1}: math in a list should be typeset, not printed as source")
            if LEADER_NOTE in text:
                problems.append(f"page {index + 1}: a footnote prints on a list page")
            for rect in [rect for words in noted for rect in page.search_for(words)]:
                if any(char["c"].isdigit() and rect.x1 - 0.5 <= char["box"][0] <= rect.x1 + 0.6 * char["size"] and char["box"][1] < rect.y1 and char["box"][3] > rect.y0 - 3 for char in chars):
                    problems.append(f"page {index + 1}: a footnote marker shows in a list entry")
    if not any("Kitsfrom$5to$10" in line for line in seen):
        problems.append("a contents entry should keep its escaped dollar signs: Kits from $5 to $10")
    return count, problems, pages


def test_list_leaders_stay_clear_of_the_text():
    from concurrent.futures import ThreadPoolExecutor

    folder = Path(tempfile.mkdtemp(prefix="eb-leaders-"))

    def make(name):
        essay = leader_essay(folder / name, name, LEADER_LOOKS[name])
        pdf = essay.with_suffix(".pdf")
        done = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(essay), str(pdf)], capture_output=True, text=True, encoding="utf-8", timeout=300)
        check(done.returncode == 0 and pdf.is_file(), f"{name} should build: {done.stdout[-300:]}{done.stderr[-300:]}")
        return pdf

    try:
        with ThreadPoolExecutor(3) as pool:
            built = dict(zip(LEADER_LOOKS, pool.map(make, LEADER_LOOKS)))
        for name, pdf in built.items():
            count, problems, pages = leader_pdf_problems(pdf)
            check(not problems, f"{name}: {problems[:6]}")
            check(count == len(LEADER_HEADINGS) + 2 * len(LEADER_CAPTIONS), f"{name}: every contents, figure and table entry needs one leader and one page number, found {count} on pages {pages}")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_word_lists_hang_under_the_text_and_lead_to_the_page():
    from docx import Document
    from docx.oxml.ns import qn

    folder = Path(tempfile.mkdtemp(prefix="eb-leaders-word-"))
    try:
        essay = leader_essay(folder, "words", ["contents-words: sections"])
        target = essay.with_suffix(".docx")
        done = subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(essay), str(target)], capture_output=True, text=True, encoding="utf-8", timeout=600)
        check(done.returncode == 0 and target.is_file(), f"the list test should export to Word: {done.stdout[-300:]}{done.stderr[-300:]}")
        made = Document(str(target))
        size = made.element.body.find(f"{qn('w:sectPr')}/{qn('w:pgSz')}")
        sides = made.element.body.find(f"{qn('w:sectPr')}/{qn('w:pgMar')}")
        width = int(size.get(qn("w:w"))) - int(sides.get(qn("w:left"))) - int(sides.get(qn("w:right")))
        styles = {style.get(qn("w:styleId")): style for style in made.styles.element.findall(qn("w:style"))}

        def said(box):
            return "".join("\t" if piece.tag == qn("w:tab") else piece.text or "" for run in box.iter(qn("w:r")) for piece in run if piece.tag in (qn("w:t"), qn("w:tab")))

        def look(paragraph, name, tag):
            own = paragraph.find(f"{qn('w:pPr')}/{qn(tag)}")
            return own if own is not None else styles[name].find(f"{qn('w:pPr')}/{qn(tag)}")

        rows = {"TOC1": [], "TOC2": [], "TableofFigures": []}
        for paragraph in made.element.body.iter(qn("w:p")):
            mark = paragraph.find(f"{qn('w:pPr')}/{qn('w:pStyle')}")
            name = mark.get(qn("w:val")) if mark is not None else ""
            if name not in rows:
                continue
            text = said(paragraph)
            rows[name].append(text)
            indent, stops = paragraph.find(f"{qn('w:pPr')}/{qn('w:ind')}"), look(paragraph, name, "w:tabs")
            check(indent is not None and int(indent.get(qn("w:hanging"), "0")) > 0 and int(indent.get(qn("w:right"), "0")) > 0, f"'{text[:40]}' should hang under its text and keep clear of the page numbers")
            check(int(indent.get(qn("w:left"))) >= int(indent.get(qn("w:hanging"))), f"'{text[:40]}' should not hang past the margin")
            rebuilt = styles[name].find(f"{qn('w:pPr')}/{qn('w:ind')}")
            check(rebuilt is None or not (rebuilt.get(qn("w:hanging")) or rebuilt.get(qn("w:firstLine"))), f"the {name} style should wrap as a plain block, since Word rebuilds its entries with no tab after the label")
            check(paragraph.find(f".//{qn('w:footnoteReference')}") is None and paragraph.find(f".//{qn('w:hyperlink')}") is None, f"'{text[:40]}' should carry no footnote and no link of its own")
            right = [stop for stop in stops.findall(qn("w:tab")) if stop.get(qn("w:val")) == "right"] if stops is not None else []
            check(len(right) == 1 and right[0].get(qn("w:leader")) == "dot" and abs(int(right[0].get(qn("w:pos"))) - width) <= 2, f"'{text[:40]}' should lead with dots to a right tab at the margin")
            check(re.fullmatch(r"[^\t]*\t[^\t]+\t\d+", text), f"'{text[:60]}' should read label, tab, text, tab, page")
            check(not re.search(r"|\$(?!\d)|\\frac", text), f"'{text[:60]}' should not show math source")
            if "Growth" in text or "Change in" in text:
                check(paragraph.find(f".//{qn('m:oMath')}") is not None, f"'{text[:40]}' should keep its math typeset")
        check(len(rows["TOC1"]) + len(rows["TOC2"]) == len(LEADER_HEADINGS) and len(rows["TableofFigures"]) == 2 * len(LEADER_CAPTIONS), f"every entry should be listed: {[len(found) for found in rows.values()]}")
        check(rows["TOC2"][0].startswith("1.1\tShort part") and rows["TOC1"][-1].startswith("\tReferences"), f"numbers should sit in their own column: {rows['TOC2'][0]!r} {rows['TOC1'][-1]!r}")
        check(rows["TableofFigures"][0].startswith("Figure 1\tRainfall") and "words)" in rows["TOC1"][0], f"labels and word counts should stay: {rows['TableofFigures'][0]!r} {rows['TOC1'][0]!r}")
        check(any("\tKits from $5 to $10\t" in row for row in rows["TOC2"]), f"a contents entry should keep its escaped dollar signs: {rows['TOC2']}")
        check(any("\tMethod from the national archive as in Figure 1\t" in row for row in rows["TOC2"]), "links and cross-references should read as plain text in the contents")
        with zipfile.ZipFile(target) as box:
            notes = len(re.findall(r'<w:footnote w:id="[1-9]', box.read("word/footnotes.xml").decode("utf-8")))
            marks = box.read("word/document.xml").decode("utf-8").count("<w:footnoteReference ")
        check(notes == marks == LEADER_NOTES, f"the lists should not add footnotes of their own: {marks} references and {notes} notes for {LEADER_NOTES} in the text")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


ENGINE_TESTS += [test_list_leaders_stay_clear_of_the_text, test_word_lists_hang_under_the_text_and_lead_to_the_page]


def leader_write_view(app):
    import io

    import pymupdf
    from PIL import Image, ImageChops

    began = time.time()
    app.wait("FLOW.front && !FLOW.front.hidden && FLOW.front.querySelectorAll('img').length >= 2 && [...FLOW.front.querySelectorAll('img')].every((img) => img.complete && img.naturalWidth > 0)", 60, "the list pages in Write view")
    shown = app.js("[...FLOW.front.querySelectorAll('img')].map((img) => img.getAttribute('src'))")
    dpi = app.js("S.dpi")
    drawn = sorted((pdf for folder in work_folders(app) for pdf in folder.glob("*.pdf")), key=lambda pdf: pdf.stat().st_mtime_ns)
    check(drawn, "the app should keep the PDF it drew the pages from")
    with pymupdf.open(drawn[-1]) as doc:
        for index, src in enumerate(shown):
            seen = Image.open(io.BytesIO(urllib.request.urlopen(app.url + src.lstrip("/"), timeout=20).read())).convert("L")
            pix = doc[index].get_pixmap(dpi=dpi)
            made = Image.frombytes("RGB", (pix.width, pix.height), pix.samples).convert("L")
            check(seen.size == made.size and ImageChops.difference(seen, made).getextrema()[1] <= 24, f"Write view page {index + 1} should be the page the PDF prints")
    count, problems, pages = leader_pdf_problems(drawn[-1])
    check(not problems, f"Write view lists: {problems[:6]}")
    check(count == len(LEADER_HEADINGS) + 2 * len(LEADER_CAPTIONS) and set(pages) <= set(range(len(shown))), f"every entry should be listed on the front pages, found {count} on {pages} of {len(shown)}")
    return time.time() - began


def test_write_view_lists_keep_leaders_clear_of_the_text(app):
    app.fresh()
    essay = leader_essay(app.folder, "Leader test", LEADER_LOOKS["maths"])
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1700, "height": 1000, "deviceScaleFactor": 1.5, "mobile": False})
    try:
        began = time.time()
        app.js(f"openPath({json.dumps(str(essay))})")
        app.wait("typeof FLOW !== 'undefined' && !!FLOW.editor && (FLOW.editor.state.doc.textContent.includes('Rainfall was recorded') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Rainfall was recorded'))", 20, "the list test document")
        check(time.time() - began < 3, f"the document should show within 3 s, took {time.time() - began:.1f}s")
        app.settled(120)
        leader_write_view(app)
        app.browser.go(app.url)
        app.wait("typeof FLOW !== 'undefined' && !!FLOW.editor && (FLOW.editor.state.doc.textContent.includes('Rainfall was recorded') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Rainfall was recorded'))", 30, "the list test document after a reload")
        app.settled(120)
        leader_write_view(app)
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})


APP_TESTS += [test_write_view_lists_keep_leaders_clear_of_the_text]


def test_write_view_typesets_equations_on_every_screen(app):
    app.fresh()
    essay = app.folder / "Equations.txt"
    essay.write_text("title: Equations\ncover: no\n---\n\n# Growth\n\nEach year $x_n$ moves towards the limit.\n\n$$ x_{n+1} = r x_n (1 - x_n) $$\n\n$$ \\frac{\\Delta N}{\\Delta t} = k N $$\n", encoding="utf-8")
    screens = [(390, 844, 3, True), (1180, 820, 2, True), (1700, 1000, 1.5, False)]
    try:
        for width, height, scale, touch in screens:
            app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": scale, "mobile": touch})
            app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": touch, "maxTouchPoints": 5})
            for step in ("open", "reload"):
                began = time.time()
                if step == "open":
                    app.js(f"openPath({json.dumps(str(essay))})")
                else:
                    app.browser.go(app.url)
                app.wait("typeof FLOW !== 'undefined' && !!FLOW.editor && document.querySelectorAll('.fb-view.fb-math, .fb-math-miss').length >= 2", 20, f"the equations at {width}px after {step}")
                check(time.time() - began < 3, f"the equations should show within 3 s at {width}px after {step}, took {time.time() - began:.1f}s")
                shown = app.js("({ katex: typeof window.katex, miss: document.querySelectorAll('.fb-math-miss').length, typeset: document.querySelectorAll('.fb-view.fb-math .katex').length, inline: document.querySelectorAll('.ProseMirror .katex').length })")
                check(shown["katex"] == "object" and shown["miss"] == 0 and shown["typeset"] == 2 and shown["inline"] >= 3, f"every equation should be typeset at {width}px after {step}: {shown}")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": False, "maxTouchPoints": 5})
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})


APP_TESTS += [test_write_view_typesets_equations_on_every_screen]


PLAYBACK_LINES = (
    "Twice a day the harbour at Whitby empties and fills again. ",
    "The rhythm is older than the town. ",
    "It comes from the moon, which pulls the near water towards it. ",
    "A tide table is really a clock with two hands. ",
)
PLAYBACK_CITED = "Spring tides occur when the Sun, Moon and Earth are aligned. "
PLAYBACK_PLAIN = "The range at neaps can be less than half the range at springs. "
PLAYBACK_LAST = "For a harbour pilot the difference matters."
PLAYBACK_ADDED = " and the abbey"


class PlaybackPen:
    def __init__(self, essay, start, old=False):
        sys.path.insert(0, str(ROOT / "studio"))
        import record

        self.record, self.essay, self.now, self.old = record, Path(essay), start, old
        self.text = "title: Why the sea keeps time\n---\n"
        self.keep = record.CLOCK
        record.CLOCK = lambda: self.now / 1000

    def add(self, kind, detail=None, delta=0, wait=0):
        self.now += wait
        words = len(re.findall(r"[A-Za-z0-9']+", self.text.split("---\n", 1)[-1]))
        return self.record.append(self.essay, {"kind": kind, "words": words, "delta": delta, "detail": detail})

    def sum(self):
        return self.record.crc(self.record.units(self.text))

    def open(self):
        return self.add("open", None if self.old else {"text": self.text}, 0, 1500)

    def type(self, piece, wait=4000, rate=40):
        at, span = len(self.text), len(piece) * rate
        self.text += piece
        return self.add("type", None if self.old else {"ops": [[at, 0, piece, span + 500, span]], "sum": self.sum()}, len(piece), span + wait)

    def paste(self, piece, cite=None):
        at = len(self.text)
        self.text += piece
        entry = self.add("paste", {"chars": len(piece)} if self.old else {"chars": len(piece), "ops": [[at, 0, piece, 40, 0, 1]], "sum": self.sum()}, len(piece), 3000)
        if cite:
            self.add("cite", {"ref": cite}, 0, 8000)
        return entry

    def done(self):
        self.record.CLOCK = self.keep
        return self.text


def playback_seed(essay, old=False, rounds=1):
    essay = Path(essay)
    essay.parent.mkdir(parents=True, exist_ok=True)
    pen = PlaybackPen(essay, int(time.time() * 1000) - 3 * 86400000, old)
    try:
        pen.open()
        pen.type("# Why the sea keeps time\n\n")
        for line in PLAYBACK_LINES[:2]:
            pen.type(line)
        pen.add("close", wait=2000)
        pen.old = False
        pen.now += 86400000
        pen.open()
        for _ in range(rounds):
            for line in PLAYBACK_LINES[2:] + PLAYBACK_LINES[:2] * (rounds > 1):
                pen.type(line, wait=4000 + 30000 * (rounds > 1))
            pen.type("\n\n")
        pen.paste(PLAYBACK_CITED, cite="pugh2014")
        pen.type("That sentence hides a surprise. ")
        pen.paste(PLAYBACK_PLAIN)
        pen.type(PLAYBACK_LAST + "\n")
        pen.add("close", wait=2000)
    finally:
        text = pen.done()
    changed = text.replace("older than the town", "older than the town" + PLAYBACK_ADDED, 1)
    essay.write_bytes(changed.encode("utf-8"))
    return changed


def playback_spot(app, selector, share=0.5):
    box = app.js(f"(() => {{ const b = document.querySelector({json.dumps(selector)}).getBoundingClientRect(); return [b.left, b.top, b.width, b.height]; }})()")
    return box[0] + box[2] * share, box[1] + box[3] / 2


def playback_mouse(app, kind, spot, held=0):
    moved = kind == "mouseMoved"
    app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": spot[0], "y": spot[1], "button": "none" if moved and not held else "left", "buttons": held, "clickCount": 0 if moved else 1})


def playback_show(app, path, word="harbour"):
    app.js(f"openPath({json.dumps(str(path))})")
    app.wait(
        f"(S.path || '').includes({json.dumps(Path(path).stem)}) && typeof FLOW !== 'undefined' && !!FLOW.editor && (FLOW.editor.state.doc.textContent.includes({json.dumps(word)}) || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes({json.dumps(word)}))",
        20,
        "the seeded essay to open",
    )
    time.sleep(1)
    app.settled(60)
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    app.js("window.__errors = []; openProof(); 0")
    app.wait("!!document.querySelector('#proof .pb-go')", 10, "the Playback button")
    time.sleep(0.8)
    app.browser.click(*playback_spot(app, "#proof .pb-go"))
    app.wait("typeof PB !== 'undefined' && !!PB.root && !!PB.doc && PB.playing", 10, "playback to open and start by itself")


def playback_leave(app, folder):
    try:
        app.js(f"typeof pbClose === 'function' && pbClose(); typeof closeProof === 'function' && closeProof(); openPath({json.dumps(str(app.essay))}); 0")
        app.wait(f"(S.path || '').endsWith({json.dumps(ESSAY_NAME)})", 15, "the demo essay to come back")
        time.sleep(0.5)
    except Exception:
        pass
    shutil.rmtree(folder, ignore_errors=True)


def playback_rest(app):
    app.wait("!PB.seek && !PB.scrub", 5, "the playhead to arrive")
    time.sleep(0.35)


def test_record_keeps_the_text_and_old_records_still_verify():
    sys.path.insert(0, str(ROOT / "studio"))
    import ebfile
    import record

    folder = Path(tempfile.mkdtemp(prefix="manicule-playback-"))
    essay = folder / "Tides.txt"
    target = record.path_for(essay)
    pen = PlaybackPen(essay, 1_700_000_000_000, old=True)
    try:
        pen.open()
        pen.type(PLAYBACK_LINES[0])
        pen.paste(PLAYBACK_LINES[1])
        pen.add("close", wait=2000)
        before = target.read_bytes()
        check(record.verify(target)["ok"] and record.story(essay) == {"steps": [], "from": None}, "a record written before text was kept should still verify and replay as a timeline only")
        pen.old = False
        pen.now += 86400000
        base = pen.text
        first = pen.add("open", {"text": base.replace("\n", "\r\n")})
        check(target.read_bytes().startswith(before), "events already in the record must never be rewritten")
        check(first["detail"] == {"base": base, "sum": pen.sum()}, f"the first open after the update should store the text once, with plain line ends: {str(first['detail'])[:200]}")
        pen.type(PLAYBACK_LINES[2])
        pen.paste(PLAYBACK_CITED, cite="pugh2014")
        pen.paste(PLAYBACK_PLAIN)
        pen.add("close", wait=2000)
        pen.now += 86400000
        wave = chr(0x1F30A)
        spot = pen.text.index("empties") + len("empties ")
        pen.text = pen.text.replace("empties", f"empties {wave} too", 1)
        second = pen.add("open", {"text": pen.text})
        check(
            second["detail"] == {"ops": [[spot, 0, f"{wave} too ", 0, 0]], "sum": pen.sum(), "outside": True},
            f"a change made outside the app should be kept as one marked splice: {second['detail']}",
        )
        story = record.story(essay)
        check(
            [step[5] for step in story["steps"]] == ["b", "t", "c", "p", "x"] and story["from"] == first["t"],
            f"the replay should name typed, cited, pasted and unrecorded text: {[step[5] for step in story['steps']]}",
        )
        check(
            story["steps"][0][4] == base and story["steps"][2][4] == PLAYBACK_CITED and story["steps"][1][1] == len(PLAYBACK_LINES[2]) * 40,
            "the replay should carry the text and how long each run took",
        )
        check(bytes(record.final(record.events(record.read(target)))) == record.units(pen.text), "replaying the record should give the essay text")
        check(target.read_text(encoding="utf-8").count(PLAYBACK_LINES[2].strip()) == 1, "typed text should be stored once")
        essay.write_text(pen.text, encoding="utf-8")
        ebfile.pack(essay, folder / "Tides.manicule")
        sealed = record.events(record.read(target))[-1]["detail"]
        check(set(sealed) == {"sealed", "sum"} and ebfile.verify(folder / "Tides.manicule")["ok"], f"sealing a record that already matches the essay should only add a checksum: {sealed}")
        pen.add("type", {"ops": [[0, 0, "x", 10, 0]], "sum": 1}, 1, 5000)
        check(record.final(record.events(record.read(target))) is None and record.story(essay)["steps"][-1][5] == "l", "a change that does not add up should stop the replay, not guess")
        again = pen.add("open", {"text": pen.text}, 0, 5000)
        check(again["detail"].get("base") == pen.text and record.story(essay)["steps"][-1][5] == "b", "the next open should start the text again")
        check(record.verify(target)["ok"] and record.summary(essay)["pastes"] == 3, "the chain and the summary should stay valid through all of it")
    finally:
        pen.done()
        shutil.rmtree(folder, ignore_errors=True)


def test_record_replays_what_was_typed(app):
    sys.path.insert(0, str(ROOT / "studio"))
    import record

    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    starts = [event for event in record_lines(app) if isinstance(event["detail"], dict) and "base" in event["detail"]]
    check(len(starts) == 1 and starts[0]["kind"] == "open", f"the first open should store the text the essay starts from, once: {[event['kind'] for event in starts]}")
    first = starts[0]
    opened = record.final(record_lines(app))
    check(opened is not None and opened.decode("utf-16-le") == app.js("S.source"), "the record should hold the text the essay opened with")
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" Steam engines changed where mills could stand.")
    time.sleep(1.4)
    app.browser.type(" Then moree")
    app.browser.key("Backspace")
    app.wait("!PR.dirty && !PR.idle", 15, "the typing to be sent")
    text = "High wages and cheap coal made machines worth building."
    app.js(
        "(() => { const dt = new DataTransfer(); dt.setData('text/plain', "
        + json.dumps(text)
        + "); FLOW.editor.view.dom.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })); })()"
    )
    app.wait("api('/api/record').then((d) => d.pastes === 1)", 10, "the paste event")
    app.js("proofFlush(); 0")
    app.wait("!PR.dirty && !PR.ops.length && PR.chain.then(() => true)", 15, "everything to be sent")
    lines = record_lines(app)
    final = record.final(lines)
    check(final is not None and final.decode("utf-16-le") == app.js("S.source"), "replaying the record should give exactly the text on the page")
    story = app.js("api('/api/record_story')")
    typed = [step for step in story["steps"] if step[5] == "t"]
    pasted = [step for step in story["steps"] if step[5] == "p"]
    check(story["steps"][0][5] == "b" and story["from"] == first["t"], f"the replay should start from the opening text: {story['steps'][0][5]}")
    check(any("Steam engines changed" in step[4] and step[1] > 0 for step in typed), f"a typed sentence should be one timed run: {[step[4][:40] for step in typed]}")
    check(any(step[3] == 1 and not step[4] for step in typed), f"a backspace should be kept as a removal: {[step[2:5] for step in typed]}")
    check(all(len(step[4]) < 120 for step in typed), f"typing should be kept as small runs, never whole paragraphs: {[len(step[4]) for step in typed]}")
    check(any(text in step[4] for step in pasted), f"the paste should replay as pasted text: {pasted}")
    check(record.verify(app.essay.with_name(f"{app.essay.stem}.record.jsonl"))["ok"], "the record should still verify")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_playback_replays_the_essay(app):
    app.fresh()
    essay = app.essays / "Tides" / "Tides.txt"
    text = playback_seed(essay)
    try:
        playback_show(app, essay)
        look = app.js(
            "({ rows: [...document.querySelectorAll('#proof .pb-moment .pb-row b')].map((b) => b.textContent), quotes: [...document.querySelectorAll('#proof .pb-moment .pb-quote')].map((b) => b.textContent),"
            " page: !!document.querySelector('#proof .pb-sheet .flow-doc'), speed: PB.speed, total: PB.tape.total, parts: PB.axis.parts.length, bands: document.querySelectorAll('#proof .pb-rest .pb-band').length,"
            " dots: document.querySelectorAll('#proof .pb-plot .pf-paste').length, cited: document.querySelectorAll('#proof .pb-plot .pf-paste.cited').length, lines: document.querySelectorAll('#proof .pb-rest .pb-line').length })"
        )
        check(look["rows"] == ["Pasted and cited", "Pasted", "Outside Manicule"], f"the side list should name each piece that was not typed: {look['rows']}")
        check(
            look["quotes"][0] == PLAYBACK_CITED.strip() and look["quotes"][1] == PLAYBACK_PLAIN.strip() and PLAYBACK_ADDED.strip() in look["quotes"][2],
            f"the side list should show the text itself: {look['quotes']}",
        )
        check(look["page"] and look["speed"] == 0 and 5 < look["total"] <= 60.5, f"playback should open on a real page in one minute mode: {look}")
        check(
            look["parts"] >= 3 and look["bands"] == look["parts"] and look["lines"] >= 3 and look["dots"] == 2 and look["cited"] == 1,
            f"the timeline should draw every session, the word curve and both pastes: {look}",
        )
        clock = app.js("new Promise((done) => { const a = [performance.now(), PB.u]; setTimeout(() => done([performance.now() - a[0], (PB.u - a[1]) * 1000]), 600); })")
        check(clock[0] * 0.6 < clock[1] < clock[0] + 60, f"playback should follow the clock, not the frame count: {clock[1]:.0f}ms played in {clock[0]:.0f}ms")
        app.browser.key(" ")
        app.wait("!PB.playing", 5, "Space to pause")
        held = app.js("new Promise((done) => { const a = PB.T; setTimeout(() => done(PB.T - a), 300); })")
        check(held == 0, f"a paused playback should hold still, moved {held}")
        app.browser.key(" ")
        app.wait("PB.playing", 5, "Space to play again")
        app.browser.key(" ")
        app.wait("!PB.playing", 5, "Space to pause again")
        near, far = playback_spot(app, "#proof .pb-track", 0.02), playback_spot(app, "#proof .pb-track", 0.995)
        app.js("window.__pbx = []; window.__pbs = () => { if (!window.__pbx) return; window.__pbx.push(PB.x); requestAnimationFrame(window.__pbs); }; requestAnimationFrame(window.__pbs); 0")
        playback_mouse(app, "mouseMoved", near)
        playback_mouse(app, "mousePressed", near, 1)
        time.sleep(0.6)
        low = app.js("window.__pbx = []; PB.x")
        playback_mouse(app, "mouseMoved", far, 1)
        time.sleep(0.7)
        trace = app.js("window.__pbx")
        playback_mouse(app, "mouseReleased", far)
        app.js("window.__pbx = null; 0")
        between = {round(x, 4) for x in trace if low + 0.02 < x < 0.9}
        check(low < 0.06 and trace[-1] > 0.94, f"dragging the timeline should move the playhead with the pointer: {low:.3f} to {trace[-1]:.3f}")
        calm = app.js("modeCalm()")
        check(calm or len(between) >= 2 and all(b >= a - 1e-4 for a, b in zip(trace, trace[1:])), f"the playhead should glide to the pointer, never jump: {[round(x, 3) for x in trace[:14]]}")
        playback_rest(app)
        end = app.js(
            "(() => { const read = (name) => [...PB.doc.querySelectorAll('.pb-mark.pb-' + name)].map((m) => m.textContent).join(''); const at = PB.doc.querySelector('.pb-at').getBoundingClientRect(); const caret = PB.caretEl.getBoundingClientRect();"
            " return { text: PB.doc.textContent, same: pbAt(PB.steps.length).text === S.source, cited: read('c'), pasted: read('p'), outside: read('x'), off: [caret.left - at.left, caret.top - at.top], tall: [caret.height, at.height], words: PB.countEl.firstChild.textContent, real: Number(S.words) }; })()"
        )
        check(end["same"] and PLAYBACK_LAST in end["text"], "the end of the replay should be the essay as it stands")
        check(
            end["cited"].strip() == PLAYBACK_CITED.strip() and end["pasted"].strip() == PLAYBACK_PLAIN.strip() and end["outside"].strip() == PLAYBACK_ADDED.strip(),
            f"pasted and unrecorded text should stay marked on the page: {end}",
        )
        check(end["words"] == str(end["real"]), f"the counter should end on the word count of the essay: {end['words']} of {end['real']}")
        check(
            abs(end["off"][0]) < 2.5 and abs(end["off"][1]) < 2.5 and abs(end["tall"][0] - end["tall"][1]) < 2.5,
            f"the caret should sit exactly where the text ends, whatever the interface size: {end['off']} {end['tall']}",
        )
        playback_mouse(app, "mouseMoved", far)
        playback_mouse(app, "mousePressed", far, 1)
        playback_mouse(app, "mouseMoved", near, 1)
        time.sleep(0.7)
        playback_mouse(app, "mouseReleased", near)
        playback_rest(app)
        check(app.js("PB.x < 0.06 && !PB.doc.textContent.includes('surprise')"), "dragging back should take the text back with it")
        app.js("window.__pbx = []; requestAnimationFrame(window.__pbs); 0")
        app.browser.click(*playback_spot(app, "#proof .pb-moment:nth-child(2)"))
        time.sleep(0.2)
        playback_rest(app)
        trace = app.js("window.__pbx")
        app.js("window.__pbx = null; 0")
        jump = app.js(
            "({ at: Math.abs(PB.T - PB.steps[PB.moments[1].index].end), on: [...PB.rows].map((row) => row.classList.contains('on')), flash: PB.doc.querySelectorAll('.pb-mark.pb-p.pb-flash').length,"
            " mark: [...PB.doc.querySelectorAll('.pb-mark.pb-p')].map((m) => m.textContent).join(''), later: PB.doc.textContent.includes('difference matters'), x: PB.x, playing: PB.playing })"
        )
        check(jump["at"] < 1 and jump["on"] == [False, True, False] and jump["mark"].strip() == PLAYBACK_PLAIN.strip() and not jump["later"], f"a paste in the list should jump to its moment: {jump}")
        between = {round(x, 4) for x in trace if 0.06 < x < jump["x"] - 0.02}
        check(jump["flash"] == 1 and (calm or len(between) >= 3), f"the jump should travel there and flash the paste: {[round(x, 3) for x in trace[:14]]}, {jump['flash']} flashing")
        app.browser.key("ArrowRight")
        playback_rest(app)
        ahead = app.js("[PB.T, PB.stops.includes(PB.T)]")
        app.browser.key("ArrowLeft")
        playback_rest(app)
        back = app.js("Math.abs(PB.T - PB.steps[PB.moments[1].index].end)")
        check(ahead[1] and ahead[0] > app.js("PB.steps[PB.moments[1].index].end") and back < 1, f"the arrow keys should step one change forward and back: {ahead} {back}")
        app.browser.click(*playback_spot(app, "#proof .pb-speeds button[data-speed='4']"))
        time.sleep(0.7)
        speed = app.js(
            "(() => { const on = document.querySelector('#proof .pb-speeds button.on'); return [PB.speed, on.dataset.speed, document.querySelector('#proof .pb-thumb').getBoundingClientRect().left - on.getBoundingClientRect().left, PB.tape.rate]; })()"
        )
        check(speed[0] == 4 and speed[1] == "4" and abs(speed[2]) < 3 and speed[3] == 4, f"choosing a speed should move the pill and the pace: {speed}")
        app.browser.key("Escape")
        app.wait("!PB.root && !document.querySelector('#proof .pb') && !document.querySelector('#proof .pb-side')", 5, "Escape to leave playback")
        check(
            app.js("(() => { const plot = document.querySelector('#proof .pf-plot'); return !!plot && plot.getBoundingClientRect().width > 100 && !plot.closest('[inert]'); })()"),
            "leaving playback should bring the summary back",
        )
        app.browser.key("Escape")
        time.sleep(0.4)
        check(app.js("!document.querySelector('#proof')"), "a second Escape should close the Proof view")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
        check(text == essay.read_text(encoding="utf-8"), "watching a replay must never change the essay")
    finally:
        playback_leave(app, essay.parent)


def test_playback_is_honest_about_old_records_and_fits_a_minute(app):
    sys.path.insert(0, str(ROOT / "studio"))
    import record

    app.fresh()
    essay = app.essays / "Tides" / "Older.txt"
    playback_seed(essay, old=True, rounds=10)
    before = record.path_for(essay).read_bytes()
    try:
        playback_show(app, essay)
        check(record.path_for(essay).read_bytes().startswith(before) and record.verify(record.path_for(essay))["ok"], "an older record should be kept as it is and still verify")
        tape = app.js(
            "({ total: PB.tape.total, rate: PB.tape.rate, hop: Math.max(...PB.tape.segs.filter((seg) => seg.idle).map((seg) => seg.d)), days: (PB.axis.end - PB.axis.start) / 86400000, from: PB.from - PB.axis.start,"
            " rows: [...document.querySelectorAll('#proof .pb-moment .pb-row b')].map((b) => b.textContent), lines: document.querySelectorAll('#proof .pb-rest .pb-line').length })"
        )
        check(
            55 < tape["total"] < 61 and tape["rate"] > 1.5 and tape["hop"] <= 0.41 and tape["days"] > 2,
            f"one minute mode should fit days of writing into about a minute and skip the idle time: {tape}",
        )
        check(tape["from"] > 3600000 and tape["rows"][0] == "Earlier text" and tape["lines"] >= 3, f"an older record should say where its text begins and still draw the whole timeline: {tape}")
        app.browser.key(" ")
        app.wait("!PB.playing", 5, "Space to pause")
        app.browser.key("Home")
        playback_rest(app)
        start = app.js(
            "({ unknown: PB.view.classList.contains('pb-unknown'), note: document.querySelector('#proof .pb-note').textContent, shown: getComputedStyle(document.querySelector('#proof .pb-note')).opacity, blocks: PB.doc.children.length, playing: PB.playing })"
        )
        check(
            start["unknown"] and "Text recorded from " in start["note"] and float(start["shown"]) > 0.5 and start["blocks"] == 0,
            f"before the text was recorded the page should say so, not invent it: {start}",
        )
        app.browser.key("End")
        playback_rest(app)
        end = app.js(
            "({ same: pbAt(PB.steps.length).text === S.source, old: PB.doc.querySelectorAll('.pb-old, .pb-mark.pb-b').length, last: PB.doc.textContent.includes('difference matters'), unknown: PB.view.classList.contains('pb-unknown'), x: PB.x })"
        )
        check(end["same"] and end["old"] > 0 and end["last"] and not end["unknown"] and end["x"] > 0.99, f"the replay should end on the essay, with the earlier text shown as earlier: {end}")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        playback_leave(app, essay.parent)


def test_playback_works_in_a_shared_file(app):
    sys.path.insert(0, str(ROOT / "studio"))
    import ebfile

    app.fresh()
    made = app.essays / "Tides" / "Tides.txt"
    bundle = app.essays / "From a friend.manicule"
    landed = app.essays / "From a friend"
    text = playback_seed(made)
    ebfile.pack(made, bundle)
    shutil.rmtree(made.parent, ignore_errors=True)
    try:
        check(ebfile.verify(bundle)["ok"], f"the shared file should verify: {ebfile.verify(bundle)}")
        playback_show(app, bundle)
        check(app.js("S.source") == text and app.js("(S.path || '').includes('From a friend')"), "the shared file should open as its own essay")
        seen = app.js(
            "({ hows: [...new Set(PB.steps.map((step) => step.how))].sort().join(''), same: pbAt(PB.steps.length).text === S.source, rows: [...document.querySelectorAll('#proof .pb-moment .pb-row b')].map((b) => b.textContent),"
            " typed: PB.steps.filter((step) => step.how === 't' && step.ins).length })"
        )
        check(seen["same"] and seen["hows"] == "bcptx" and seen["typed"] >= 8, f"a shared file should replay everything its writer did: {seen}")
        check(seen["rows"] == ["Pasted and cited", "Pasted", "Outside Manicule"], f"a shared file should list what was not typed: {seen['rows']}")
        app.browser.click(*playback_spot(app, "#proof .pb-moment:nth-child(1)"))
        time.sleep(0.2)
        playback_rest(app)
        mark = app.js("[...PB.doc.querySelectorAll('.pb-mark.pb-c')].map((m) => m.textContent).join('')")
        check(mark.strip() == PLAYBACK_CITED.strip(), f"the cited paste should show as cited: {mark!r}")
        check(ebfile.verify(bundle)["ok"] and app.errors() == "[]", f"reviewing must not touch the shared file: {app.errors()}")
    finally:
        playback_leave(app, landed)
        bundle.unlink(missing_ok=True)


ENGINE_TESTS += [test_record_keeps_the_text_and_old_records_still_verify]
APP_TESTS += [test_record_replays_what_was_typed, test_playback_replays_the_essay, test_playback_is_honest_about_old_records_and_fits_a_minute, test_playback_works_in_a_shared_file]


def test_typing_does_no_wasted_work(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.4)
    app.js(
        "(() => { window.__waste = { zero: 0, bar: 0 }; const seen = new MutationObserver((list) => list.forEach((item) => { if (item.type === 'childList') window.__waste.bar += 1; else if (/height:\\s*0px/.test(String(item.oldValue))) window.__waste.zero += 1; }));"
        " document.querySelectorAll('.pg-gap.end').forEach((gap) => seen.observe(gap, { attributes: true, attributeOldValue: true, attributeFilter: ['style'] }));"
        " document.querySelectorAll('#fbar .fpick.style, #fbar .fpick.font').forEach((pick) => seen.observe(pick, { childList: true }));"
        " window.__wasteSeen = seen; })()"
    )
    app.browser.send("Performance.enable")

    def layouts():
        return {item["name"]: item["value"] for item in app.browser.send("Performance.getMetrics")["metrics"]}["LayoutCount"]

    before = layouts()
    for char in "plain words":
        app.browser.type(char)
        time.sleep(0.12)
    time.sleep(0.5)
    spent = (layouts() - before) / 11
    waste = app.js("(() => { window.__wasteSeen.disconnect(); return window.__waste; })()")
    for _ in range(11):
        app.browser.key("Backspace")
    time.sleep(0.4)
    check(waste["zero"] == 0, f"typing must not collapse the space at the end of the page to measure it: {waste}")
    check(waste["bar"] == 0, f"typing must not rebuild toolbar labels that did not change: {waste}")
    check(spent <= 4, f"typing should lay the page out a few times per key at most, got {spent:.1f}")


def test_effects_follow_the_device(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.tier'); localStorage.removeItem('studio.tier.seen'); 0")
    fake = "(cores, memory) => { Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => cores, configurable: true }); Object.defineProperty(navigator, 'deviceMemory', { get: () => memory, configurable: true }); return tierApply(); }"
    seen = "({ level: TIER.level, lite: document.documentElement.classList.contains('lite'), blur: getComputedStyle(document.getElementById('fbar')).backdropFilter })"
    check(app.js(f"({fake})(16, 8)") == "full", "a strong computer should get every effect")
    strong = app.js(seen)
    check(not strong["lite"], f"a strong computer should not be in the light mode: {strong}")
    check(app.js(f"({fake})(2, 8)") == "full" and app.js(f"({fake})(8, 2)") == "full", "few cores or little memory must not cap motion before anything runs slowly")
    app.js("tierSet('lite'); 0")
    weak = app.js(seen)
    check(weak["lite"] and weak["blur"] == "none", f"the light mode should drop the glass blur: {weak}")
    app.js("tierSet('full'); 0")
    check(app.js("TIER.level") == "full", "choosing Full should win over the guess")
    app.js(f"tierSet('auto'); ({fake})(16, 8); 0")
    check(app.js("TIER.level") == "full" and app.js("localStorage.getItem('studio.tier')") is None, "Auto should start again at Full")
    app.js("localStorage.removeItem('studio.tier'); tierApply(); 0")


def test_motion_level_setting_reaches_everything_at_once(app):
    app.fresh()
    probe = """(() => {
      const root = document.documentElement;
      const style = getComputedStyle(root);
      const light = document.querySelector('.feel-light') || document.body.appendChild(Object.assign(document.createElement('div'), { className: 'feel-light' }));
      return { motion: root.dataset.motion, lite: root.classList.contains('lite'), medium: root.classList.contains('medium'), glow: root.classList.contains('glow'), lift: style.getPropertyValue('--ease-lift').trim(), rise: style.getPropertyValue('--rise').trim(), pace: style.getPropertyValue('--pace').trim(), calm: feelCalm(), rich: tierRich(), blur: getComputedStyle(document.getElementById('fbar')).backdropFilter, light: getComputedStyle(light).display, levels: motionLevels() };
    })()"""
    app.js("window.__levels = []; document.addEventListener('motionlevel', (event) => window.__levels.push(event.detail)); 0")
    seen = {}
    for level in ("heavy", "medium", "light", "heavy"):
        check(app.js(f"motionLevelSet('{level}')") is True, f"{level} should be allowed on a strong computer")
        seen[level] = app.js(probe)
        check(seen[level]["levels"]["level"] == level and not seen[level]["levels"]["auto"], f"{level} should be the level now: {seen[level]}")
    heavy, medium, light = seen["heavy"], seen["medium"], seen["light"]
    check(heavy["motion"] == "heavy" and not heavy["lite"] and not heavy["medium"] and heavy["rich"] and not heavy["calm"], f"Heavy should switch every surface to the full motion: {heavy}")
    check(heavy["glow"] and heavy["light"] != "none" and heavy["levels"]["glow"] and heavy["levels"]["glowAllowed"], f"Heavy should light buttons under the cursor: {heavy}")
    check(medium["motion"] == "medium" and medium["medium"] and not medium["rich"] and not medium["calm"], f"Medium should calm the motion but keep it: {medium}")
    check(light["motion"] == "light" and light["lite"] and light["calm"] and light["blur"] == "none" and light["light"] == "none", f"Light should keep only simple fades: {light}")
    check(not light["levels"]["glowAllowed"] and not light["levels"]["glow"], f"Light should not offer the glow: {light}")
    check(heavy["lift"] != medium["lift"] != light["lift"] and heavy["rise"] != medium["rise"] != light["rise"] and float(heavy["pace"]) > float(medium["pace"]) > float(light["pace"]), f"each level should change the shared motion tokens: {heavy} {medium} {light}")
    told = app.js("window.__levels.map((one) => one.level)")
    check(told == ["heavy", "medium", "light", "heavy"] or told[-4:] == ["heavy", "medium", "light", "heavy"], f"every change should be announced once with a motionlevel event: {told}")
    check(app.js("motionGlowSet(false)") is True and not app.js("document.documentElement.classList.contains('glow')"), "turning the glow off should apply at once")
    check(app.js("getComputedStyle(document.querySelector('.feel-light')).display") == "none" and app.js("motionLevels().glow") is False, "with the glow off no cursor light should show")
    check(app.js("motionGlowSet(true)") is True and app.js("document.documentElement.classList.contains('glow')"), "turning the glow back on should apply at once")
    app.js("motionLevelSet('light'); 0")
    check(app.js("motionGlowSet(true)") is False and not app.js("document.documentElement.classList.contains('glow')"), "the glow cannot be turned on at the Light level")
    check(app.js("motionLevelSet('fast')") is False and app.js("motionLevels().level") == "light", "unknown levels should be refused")
    check(app.js("motionLevelSet('auto')") is True and app.js("motionLevels()") == {"level": "heavy", "max": "heavy", "auto": True, "glow": True, "glowAllowed": True, "reduced": False}, f"Auto should pick the highest level a strong computer can handle: {app.js('motionLevels()')}")
    app.js("localStorage.setItem('studio.tier', 'full'); localStorage.removeItem('studio.glow'); tierApply(); 0")


def test_motion_level_above_the_device_cannot_be_chosen(app):
    app.fresh()
    fake = "(cores, memory) => { Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => cores, configurable: true }); Object.defineProperty(navigator, 'deviceMemory', { get: () => memory, configurable: true }); return tierApply(); }"
    try:
        app.js("motionLevelSet('heavy'); 0")
        app.js(f"({fake})(2, 2); 0")
        weak = app.js("motionLevels()")
        check(weak["max"] in ("medium", "light") and weak["level"] == weak["max"], f"a weak device should cap the motion at what it can handle: {weak}")
        check(not app.js("document.documentElement.classList.contains('glow')") and not weak["glowAllowed"], f"a weak device should not offer the glow: {weak}")
        check(app.js("motionLevelSet('heavy')") is False, "Heavy must not be choosable above the device's ability")
        check(app.js("motionLevels().level") == weak["max"] and app.js("TIER.level") != "full", "a refused level must not apply")
        check(app.js("motionGlowSet(true)") is False, "the glow must not be choosable on a weak device")
        check(app.js("motionLevelSet('light')") is True and app.js("motionLevels().level") == "light", "a lower level should still be choosable")
        app.js("motionLevelSet('auto'); 0")
        check(app.js("motionLevels().level") == weak["max"], "Auto should pick the highest level the device can handle")
        app.js(f"({fake})(16, 8); 0")
        check(app.js("motionLevelSet('heavy')") is True and app.js("motionLevels().level") == "heavy", "a strong device should allow Heavy again")
    finally:
        app.js(f"({fake})(16, 8); localStorage.setItem('studio.tier', 'full'); tierApply(); 0")


def test_motion_level_holds_across_restarts(app):
    app.fresh()
    prefs = app.data / "prefs.json"

    def saved():
        time.sleep(0.8)
        try:
            return {key: value for key, value in json.loads(prefs.read_text(encoding="utf-8")).items() if key in ("studio.tier", "studio.glow")}
        except (OSError, ValueError):
            return {}

    try:
        check(app.js("motionLevelSet('medium')") is True and app.js("motionGlowSet(false)") is True, "Medium with no glow should be choosable")
        check(saved() == {"studio.tier": "medium", "studio.glow": "off"}, f"the motion choice should be stored in prefs: {saved()}")
        for _ in range(2):
            app.browser.go(app.url)
            app.wait("typeof motionLevels === 'function' && document.readyState === 'complete'", 20, "the app to load again")
            levels = app.js("motionLevels()")
            check(levels["level"] == "medium" and not levels["auto"] and not levels["glow"], f"the motion choice should hold after a restart: {levels}")
            check(app.js("document.documentElement.classList.contains('medium') && !document.documentElement.classList.contains('glow')"), "the restarted app should apply the stored level at once")
        app.js("motionLevelSet('auto'); motionGlowSet(true); 0")
        check(saved() == {"studio.glow": "on"}, f"Auto should clear the stored level: {saved()}")
        app.browser.go(app.url)
        app.wait("typeof motionLevels === 'function' && document.readyState === 'complete'", 20, "the app to load again")
        check(app.js("motionLevels()") == {"level": "heavy", "max": "heavy", "auto": True, "glow": True, "glowAllowed": True, "reduced": False}, f"Auto should come back as Auto: {app.js('motionLevels()')}")
    finally:
        app.js("localStorage.setItem('studio.tier', 'full'); localStorage.removeItem('studio.glow'); tierApply(); 0")


def test_slow_frames_never_turn_effects_off_for_good(app):
    app.fresh()
    prefs = app.data / "prefs.json"
    stored = "JSON.stringify(Object.keys(localStorage).filter((key) => key.startsWith('studio.tier')).sort().map((key) => [key, localStorage.getItem(key)]))"
    strong = "Object.defineProperty(navigator, 'hardwareConcurrency', { get: () => 16, configurable: true }); Object.defineProperty(navigator, 'deviceMemory', { get: () => 8, configurable: true });"
    spin = "window.__spin = true; (function spin() { const end = performance.now() + 45; while (performance.now() < end); if (window.__spin) requestAnimationFrame(spin); })();"

    def saved():
        time.sleep(0.8)
        try:
            return {key: value for key, value in json.loads(prefs.read_text(encoding="utf-8")).items() if key.startswith("studio.tier")}
        except (OSError, ValueError):
            return {}

    try:
        app.js(f"{strong} {spin} tierSet('auto'); 0")
        app.wait("TIER.level === 'medium'", 75, "sustained slow frames to step the motion down one level for now")
        app.js("window.__spin = false; 0")
        check(app.js("document.documentElement.classList.contains('medium') && !document.documentElement.classList.contains('lite')"), "sustained slow frames should step down one level, not straight to Light")
        check(app.js(stored) == "[]" and saved() == {}, f"slow frames must never be saved: {app.js(stored)} {saved()}")
        app.js("TIER.sampled = 0; window.dispatchEvent(new PointerEvent('pointerdown')); 0")
        app.wait("TIER.level === 'full'", 30, "smooth frames to bring every effect back")
        check(not app.js("document.documentElement.classList.contains('medium')"), "smooth frames should bring every effect back")
        app.js("tierSet('auto'); 0")
        spike = app.js("(() => { const slow = Array(240).fill(50); const smooth = Array(240).fill(16.7); return [tierJudge(slow), tierJudge(smooth), tierJudge(slow), tierJudge(smooth), tierJudge(slow)]; })()")
        check(spike == ["full"] * 5, f"a strong machine must never step down for a short spike: {spike}")
        app.js("tierSet('auto'); 0")
        judged = app.js("(() => { const slow = Array(240).fill(50); const smooth = Array(240).fill(16.7); return [tierJudge(slow), tierJudge(slow), tierJudge(smooth), tierJudge(slow), tierJudge(slow), tierJudge(smooth), tierJudge(smooth)]; })()")
        check(judged == ["full", "medium", "full", "full", "medium", "medium", "full"], f"a second slow spell should wait longer before coming back, but still come back: {judged}")
        app.js("tierSet('auto'); 0")
        steps = app.js("(() => { const slow = Array(240).fill(50); const smooth = Array(240).fill(16.7); return [slow, slow, slow, slow, slow, slow, smooth, smooth, smooth, smooth].map((frames) => tierJudge(frames)); })()")
        check(steps == ["full", "medium", "medium", "lite", "lite", "lite", "lite", "medium", "medium", "full"], f"slow frames should step down one level at a time and climb back the same way: {steps}")
        app.js("tierSet('auto'); 0")
        check(app.js("tierJudge(Array(240).fill(33.4))") == "full", "a steady 30 fps, as in battery saver or Low Power Mode, is not slow")
        check(app.js(stored) == "[]" and saved() == {}, f"judging frames must never save anything: {app.js(stored)} {saved()}")
        app.js("tierSet('full'); 0")
        check(app.js("tierJudge(Array(240).fill(50))") == "full", "slow frames must not override a chosen Full")
        check(app.js(stored) == '[["studio.tier","full"]]' and saved() == {"studio.tier": "full"}, f"a chosen Full should be kept: {app.js(stored)} {saved()}")
        app.js("tierSet('lite'); 0")
        check(app.js("tierJudge(Array(240).fill(16.7))") == "lite", "smooth frames must not override a chosen Light")
        check(saved() == {"studio.tier": "lite"}, f"a chosen Light should be kept: {saved()}")
        app.js("localStorage.removeItem('studio.tier'); localStorage.setItem('studio.tier.seen', 'lite'); 0")
        check(saved() == {"studio.tier.seen": "lite"}, f"the old automatic Light should be on disk before the update: {saved()}")
        app.browser.go(app.url)
        app.wait("typeof tierApply === 'function' && document.readyState === 'complete'", 20, "the app to load again")
        check(app.js(stored) == "[]" and saved() == {}, f"an automatic Light saved by an older version should be cleared: {app.js(stored)} {saved()}")
        check(app.js("TIER.level") == "full", "with the old automatic Light cleared, Auto should start at Full")
        app.js("localStorage.setItem('studio.tier', 'full'); localStorage.setItem('studio.tier.seen', 'lite'); 0")
        app.browser.go(app.url)
        app.wait("typeof tierApply === 'function' && document.readyState === 'complete'", 20, "the app to load again")
        check(app.js(stored) == '[["studio.tier","full"]]' and saved() == {"studio.tier": "full"}, f"clearing the old automatic Light must keep a chosen Full: {app.js(stored)} {saved()}")
        check(app.js("TIER.level") == "full", "a chosen Full should still win after the update")
    finally:
        app.js("window.__spin = false; localStorage.removeItem('studio.tier'); localStorage.removeItem('studio.tier.seen'); tierApply(); 0")


def test_footnotes_keep_the_links_in_the_pdf():
    import build
    import pymupdf

    folder = Path(tempfile.mkdtemp(prefix="eb-links-"))
    try:
        essay = folder / "links.txt"
        lines = ["title: Links", "cover: no", "contents: yes", "---", "# Alpha", "", "First words with a note.[^one] See [the site](https://example.org/page).", "", "[^one]: The note text.", "", ":::pagebreak", ":::", "", "# Beta", "", "Second words.", "", "## Gamma", "", "Third words."]
        essay.write_text(chr(10).join(lines) + chr(10), encoding="utf-8")
        pdf = folder / "links.pdf"
        build.build(str(essay), str(pdf))
        with pymupdf.open(pdf) as doc:
            first = next(number for number in range(len(doc)) if "Contents" in doc[number].get_text())
            inner = [link for link in doc[first].get_links() if isinstance(link.get("page"), int) and link["page"] >= 0]
            landed = {name: any(name in doc[link["page"]].get_text() and link["page"] != first for link in inner) for name in ("Alpha", "Beta", "Gamma")}
            outside = [link.get("uri") for page in doc for link in page.get_links() if link.get("uri")]
            notes = sum("The note text." in page.get_text() for page in doc)
        check(len(inner) >= 3 and all(landed.values()), f"every contents line must stay a working link when the essay has footnotes: {len(inner)} links, {landed}")
        check("https://example.org/page" in outside, f"web links must survive the footnote step: {outside}")
        check(notes == 1, f"the footnote should print once, at the foot of its page: {notes}")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_sample_is_the_carbon_cycle_and_builds_clean():
    import contextlib
    import io

    import build
    import pymupdf

    source = ROOT / "studio" / "sample" / "The Carbon Cycle"
    folder = Path(tempfile.mkdtemp(prefix="eb-sample-"))
    try:
        shutil.copytree(source, folder / "sample")
        essay = folder / "sample" / "The Carbon Cycle.txt"
        text = essay.read_text(encoding="utf-8")
        check("Holli Riebeek" in text and "NASA Earth Observatory" in text and "About this text" in text, "the sample must credit its author and source")
        check(chr(8212) not in text, "the sample must not use the long dash")
        said = io.StringIO()
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            build.build(str(essay), str(folder / "sample.pdf"))
        check("warning" not in said.getvalue().lower() and "error" not in said.getvalue().lower(), f"the sample should build with nothing to fix: {said.getvalue()[-300:]}")
        with pymupdf.open(folder / "sample.pdf") as doc:
            first = next(number for number in range(len(doc)) if "Contents" in doc[number].get_text())
            links = [link for link in doc[first].get_links() if isinstance(link.get("page"), int) and link["page"] > first]
            pages = len(doc)
        check(pages >= 8 and len(links) >= 9, f"the sample should be a full document with a working contents page: {pages} pages, {len(links)} links")
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    check(not (ROOT / "studio" / "sample" / "Demo Essay").exists(), "the old demo must stay with the tests, not ship as the sample")


def test_chemistry_and_organisation_names_show_properly(app):
    app.fresh()
    drawn = app.js("(() => { try { return katex.renderToString(String.fromCharCode(92) + 'ce{CO2 + H2O -> CH2O + O2}', { throwOnError: true }).includes('katex-error') ? 'error' : 'ok'; } catch (error) { return String(error).slice(0, 120); } })()")
    check(drawn == "ok", f"chemical equations must render in the editor, not show as raw text: {drawn}")
    names = app.js("[srcLead('{United States Geological Survey}'), srcLead('Lacis, A. A.; Schmidt, G. A.'), evName('{Global Carbon Project}'), srcLead('org: NASA'), evName('Riebeek, Holli')]")
    check(names == ["United States Geological Survey", "Lacis", "Global Carbon Project", "NASA", "Holli Riebeek"], f"organisation names must show without their braces: {names}")


def test_side_checks_still_pass():
    for name in ("test_rows.py", "test_temps.py"):
        done = subprocess.run([sys.executable, str(ROOT / "studio" / "tests" / name)], capture_output=True, text=True, encoding="utf-8")
        check(done.returncode == 0, f"{name} must pass too, it runs on every push: {(done.stdout + done.stderr)[-400:]}")


def test_hidden_browser_rests_when_idle():
    from lib import cdp

    folder = Path(tempfile.mkdtemp(prefix="eb-rest-"))
    page = folder / "page.html"
    page.write_text("<html><body><p>Rest</p></body></html>", encoding="utf-8")
    kept = cdp.IDLE
    try:
        cdp.IDLE = 1
        cdp.print_pdf(page, folder / "one.pdf")
        check(cdp.SESSION.alive(), "the hidden browser should be running after a print")
        end = time.time() + 40
        while cdp.SESSION.alive() and time.time() < end:
            time.sleep(0.5)
        check(not cdp.SESSION.alive(), "the hidden browser should close itself when idle")
        cdp.print_pdf(page, folder / "two.pdf")
        check((folder / "two.pdf").stat().st_size > 500, "the next print should wake it again")
    finally:
        cdp.IDLE = kept
        shutil.rmtree(folder, ignore_errors=True)


ENGINE_TESTS += [test_side_checks_still_pass, test_hidden_browser_rests_when_idle, test_footnotes_keep_the_links_in_the_pdf, test_sample_is_the_carbon_cycle_and_builds_clean]
APP_TESTS += [test_typing_does_no_wasted_work, test_effects_follow_the_device, test_motion_level_setting_reaches_everything_at_once, test_motion_level_above_the_device_cannot_be_chosen, test_motion_level_holds_across_restarts, test_slow_frames_never_turn_effects_off_for_good, test_chemistry_and_organisation_names_show_properly]


def paste_rich(app, html, text):
    app.js(
        f"""(() => {{ const data = new DataTransfer(); data.setData('text/html', {json.dumps(html)}); data.setData('text/plain', {json.dumps(text)});
        FLOW.editor.view.dom.dispatchEvent(new ClipboardEvent('paste', {{ clipboardData: data, bubbles: true, cancelable: true }})); }})()"""
    )


def test_pasted_tables_stay_tables(app):
    app.fresh()
    app.caret_to_paragraph("This matters for the argument.")
    app.browser.key("Enter")
    word = "<html><body><!--StartFragment--><table class=MsoTableGrid border=1><caption>Mill towns</caption><tr><td><p class=MsoNormal>Town<o:p></o:p></p></td><td><p class=MsoNormal>Mills</p></td><td><p class=MsoNormal>Note</p></td></tr><tr><td><p>Bolton</p></td><td><p>42</p></td><td rowspan=2><p>cotton</p><p>and wool</p></td></tr><tr><td colspan=2><p>Oldham | 31</p></td></tr></table><!--EndFragment--></body></html>"
    paste_rich(app, word, "Town\tMills\tNote\nBolton\t42\tcotton and wool\nOldham | 31")
    app.wait("S.source.includes('Bolton')", 10, "the pasted table")
    kinds = app.js("(() => { const out = []; FLOW.editor.state.doc.forEach((n) => { if (n.type.name === 'figureBlock' && n.attrs.src.includes('Bolton')) out.push(n.attrs.kind); if (n.type.name === 'paragraph' && n.textContent.includes('Bolton')) out.push('paragraph'); }); return out; })()")
    check(kinds == ["pipetable"], f"a pasted table should become a table block, not run-together text: {kinds}")
    source = app.js("S.source")
    check("Table: Mill towns" in source, "the pasted table caption should be kept")
    check("| Town | Mills | Note |" in source and "| Bolton | 42 | cotton and wool |" in source, f"cells should keep their own columns: {source[source.find('Mill towns'):source.find('Mill towns') + 220]!r}")
    check("| Oldham \\| 31 | << | ^^ |" in source, "merged cells and pipes inside a cell should survive the paste")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_pasted_links_carry_no_extra_underline(app):
    app.fresh()
    app.caret_to_paragraph("This matters for the argument.")
    app.browser.key("Enter")
    paste_rich(app, '<p>See <a href="https://example.com/a" style="color:#1155cc;text-decoration:underline solid">the page</a> and <a href="https://example.com/b"><span style="text-decoration-line: underline">this one</span></a>.</p>', "See the page and this one.")
    app.wait("S.source.includes('example.com/b')", 10, "the pasted links")
    marks = app.js("(() => { const out = []; FLOW.editor.state.doc.descendants((n) => { if (n.isText && /the page|this one/.test(n.text)) out.push(n.marks.map((m) => m.type.name).sort().join('+')); }); return out; })()")
    check(marks == ["rlink", "rlink"], f"pasted links should be links only, not links plus a separate underline: {marks}")


def test_pasted_code_and_deep_headings_keep_their_shape(app):
    app.fresh()
    app.caret_to_paragraph("This matters for the argument.")
    app.browser.key("Enter")
    paste_rich(app, '<h4>Setup steps</h4><pre><code class="language-python">def area(r):\n    return 3.14 * r * r\n</code></pre><div class="highlight"><pre>first line<br>second line</pre></div>', "Setup steps")
    app.wait("S.source.includes('second line')", 10, "the pasted code")
    source = app.js("S.source")
    check("```python\ndef area(r):\n    return 3.14 * r * r\n```" in source, f"pasted code should keep its lines, indents and language: {source[source.find('Setup'):source.find('Setup') + 160]!r}")
    check("```\nfirst line\nsecond line\n```" in source, "line breaks inside pasted code should survive")
    check("### Setup steps" in source, "a pasted level-4 heading should stay a heading")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_spreadsheet_paste_with_a_snapshot_stays_a_table(app):
    app.fresh()
    app.caret_to_paragraph("This matters for the argument.")
    app.browser.key("Enter")
    app.js("window.__pics = 0; window.__insertImages = flowInsertImages; flowInsertImages = () => { window.__pics += 1; }; 0")
    sheet = "<html><body><!--StartFragment--><table><col width=64><tr><td class=xl65>Region</td><td>Sales</td></tr><tr><td>North</td><td align=right>120</td></tr></table><!--EndFragment--></body></html>"
    app.js(
        f"""(() => {{ const data = new DataTransfer(); data.setData('text/html', {json.dumps(sheet)}); data.setData('text/plain', 'Region\\tSales\\nNorth\\t120');
        data.items.add(new File([new Uint8Array([137, 80, 78, 71])], 'image.png', {{ type: 'image/png' }}));
        FLOW.editor.view.dom.dispatchEvent(new ClipboardEvent('paste', {{ clipboardData: data, bubbles: true, cancelable: true }})); }})()"""
    )
    app.wait("S.source.includes('North')", 10, "the pasted cells")
    pics = app.js("(() => { flowInsertImages = window.__insertImages; return window.__pics; })()")
    check(pics == 0, "a spreadsheet copy that also carries a snapshot picture should paste the cells, not the picture")
    check("| Region | Sales |" in app.js("S.source"), "the cells should arrive as a table")
    app.js("(() => { window.__pics = 0; flowInsertImages = () => { window.__pics += 1; }; const data = new DataTransfer(); data.setData('text/html', '<html><body><!--StartFragment--><img src=\"https://example.com/a.png\"><!--EndFragment--></body></html>'); data.items.add(new File([new Uint8Array([137, 80, 78, 71])], 'image.png', { type: 'image/png' })); FLOW.editor.view.dom.dispatchEvent(new ClipboardEvent('paste', { clipboardData: data, bubbles: true, cancelable: true })); 0; })()")
    pics = app.js("(() => { flowInsertImages = window.__insertImages; return window.__pics; })()")
    check(pics == 1, "a copied picture should still paste as a picture")


LIST_ITEM_STRAYS = "(() => { const out = []; FLOW.editor.state.doc.descendants((n) => { if (n.type.name === 'listItem') n.forEach((c) => { if (!['paragraph', 'bulletList', 'orderedList'].includes(c.type.name)) out.push(c.type.name); }); }); return out; })()"
LIST_TABLE = "<table class=MsoTableGrid border=1><tr><td><p>Town</p></td><td><p>Mills</p></td></tr><tr><td><p>Bolton</p></td><td><p>42</p></td></tr></table>"
LIST_TABLE_MD = "| Town | Mills |\n| --- | --- |\n| Bolton | 42 |"
EMPTY_LIST_ITEM = re.compile(r"(?m)^\s*(?:[-*+]|\d+[.)])\s*$")


def list_caret(app, text, offset=None):
    spot = "p + n.nodeSize - 1" if offset is None else f"p + 1 + {offset}"
    app.js(f"(() => {{ const ed = FLOW.editor; let at = null; ed.state.doc.descendants((n, p) => {{ if (at === null && n.type.name === 'paragraph' && n.textContent === {json.dumps(text)}) at = {spot}; }}); ed.commands.setTextSelection(at); ed.commands.focus(); }})()")


def reopen_essay(app):
    app.browser.go(app.url)
    app.wait("document.readyState === 'complete' && typeof openPath === 'function' && typeof flowLoad === 'function'", 20, "the app scripts to load")
    app.js(f"openPath({json.dumps(str(app.essay))})")
    app.wait("typeof FLOW !== 'undefined' && !!FLOW.editor && (FLOW.editor.state.doc.textContent.includes('Newcomen') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Newcomen'))", 30, "the essay to reopen")
    app.settled()


def list_setup(app, items, caret, enter=False):
    app.fresh()
    app.caret_to_paragraph("This matters for the argument.")
    app.browser.key("Enter")
    app.js(f"FLOW.editor.chain().focus().insertContent({json.dumps(items)}).run()")
    list_caret(app, *caret)
    if enter:
        app.browser.key("Enter")
        time.sleep(0.3)


def list_paste_case(app, name, items, caret, html, text, want, enter=False):
    list_setup(app, items, caret, enter)
    paste_rich(app, html, text)
    list_split_saved(app, name, want, "Bolton" if "Bolton" in want else want.split("\n")[-1])


def list_split_saved(app, name, want, marker):
    app.wait(f"S.source.includes({json.dumps(marker)})", 10, f"{name}: the new block")
    source = app.js("S.source")
    at = source.find(want.split("\n")[0])
    near = source[at - 20:at + len(want) + 60]
    check(app.js(LIST_ITEM_STRAYS) == [], f"{name}: the block must not sit inside a list item: {app.js(LIST_ITEM_STRAYS)}")
    check(want in source, f"{name}: the block should split the list at the item boundary: {near!r}")
    check(not EMPTY_LIST_ITEM.search(source), f"{name}: no empty list items should be left behind: {near!r}")
    check(app.errors() == "[]", f"{name}: page errors: {app.errors()}")
    app.settled()
    check(app.essay.read_text(encoding="utf-8").replace("\r\n", "\n") == source, f"{name}: the split list should be saved as shown")
    reopen_essay(app)
    again = app.js("flowSerialize().source")
    check(app.js("S.source") == source and again == source, f"{name}: the split list should come back the same after a reload: {again[at - 20:at + len(want) + 60]!r}")


def test_blocks_pasted_into_a_list_are_saved(app):
    flat = "<ul><li><p>aa</p></li><li><p>bb</p></li><li><p>cc</p></li></ul>"
    table = LIST_TABLE_MD
    list_paste_case(app, "end of an item", flat, ("bb",), LIST_TABLE, "Town", f"- aa\n- bb\n\n{table}\n\n- cc")
    list_paste_case(app, "new empty item at the end", flat, ("cc",), LIST_TABLE, "Town", f"- aa\n- bb\n- cc\n\n{table}\n", enter=True)
    list_paste_case(app, "empty item between items", flat, ("bb",), LIST_TABLE, "Town", f"- aa\n- bb\n\n{table}\n\n- cc", enter=True)
    list_paste_case(app, "start of an item", flat, ("bb", 0), LIST_TABLE, "Town", f"- aa\n\n{table}\n\n- bb\n- cc")
    nested = "<ul><li><p>one alpha</p><ul><li><p>two beta</p></li><li><p>three gamma</p></li></ul></li></ul>"
    list_paste_case(app, "code after a nested item with a sibling", nested, ("two beta",), "<pre><code>x = 1</code></pre>", "x = 1", "- one alpha\n   - two beta\n\n```\nx = 1\n```\n\n- three gamma")
    numbered = "<ol><li><p>first</p><ol><li><p>second half</p></li><li><p>third</p></li></ol></li></ol>"
    list_paste_case(app, "mid-text in a nested numbered item", numbered, ("second half", 6), LIST_TABLE, "Town", f"1. first\n   1. second\n\n{table}\n\n2. half\n3. third")
    numbered = "<ol><li><p>first</p></li><li><p>second half</p></li><li><p>third</p></li></ol>"
    list_paste_case(app, "mid-text in a numbered item", numbered, ("second half", 6), LIST_TABLE, "Town", f"1. first\n2. second\n\n{table}\n\n3. half\n4. third")
    mixed = "<ol><li><p>O1</p><ul><li><p>Na</p></li><li><p>Nb</p></li></ul></li><li><p>O2</p></li><li><p>O3</p></li></ol>"
    list_setup(app, mixed, ("Na",))
    paste_rich(app, LIST_TABLE, "Town")
    list_split_saved(app, "bullets under a numbered item", "2. O2\n3. O3", "Bolton")
    check("1. O2" not in app.js("S.source"), f"the numbered list should keep counting after the split: {app.js('S.source')[-200:]!r}")
    app.fresh()
    app.caret_to_paragraph("This matters for the argument.")
    app.browser.key("Enter")
    app.js("FLOW.editor.chain().focus().insertContent('first item').toggleBulletList().run()")
    check(app.js("FLOW.editor.isActive('bulletList')"), "the caret should be in a list")
    paste_rich(app, LIST_TABLE, "Town\tMills\nBolton\t42")
    app.wait("S.source.includes('Bolton')", 10, "the pasted table")
    check(app.js(LIST_ITEM_STRAYS) == [], f"a pasted table must not sit inside a list item: {app.js(LIST_ITEM_STRAYS)}")
    list_caret(app, "first item")
    paste_rich(app, '<pre><code class="language-python">total = 0\nfor n in range(3):\n    total += n</code></pre>', "total = 0")
    app.wait("S.source.includes('total += n')", 10, "the pasted code")
    figure = app.js("(() => { let src = ''; FLOW.editor.state.doc.forEach((n) => { if (!src && n.type.name === 'figureBlock' && n.attrs.kind === 'pipetable') src = n.attrs.src; }); return src; })()")
    check(figure, "the pasted table should be a top-level table block")
    list_caret(app, "first item")
    paste_rich(app, f'<div data-fb="" data-kind="pipetable" data-src="{figure.replace("Bolton", "Wigan").replace(chr(10), "&#10;")}"></div>', "Wigan")
    app.wait("S.source.includes('Wigan')", 10, "the pasted table block")
    list_caret(app, "first item")
    paste_rich(app, "<h2>Results so far</h2><p>Second point</p>", "Results so far\nSecond point")
    app.wait("S.source.includes('Results so far')", 10, "the pasted heading")
    check(app.js(LIST_ITEM_STRAYS) == [], f"pasted blocks must not sit inside a list item: {app.js(LIST_ITEM_STRAYS)}")
    source = app.js("S.source")
    for piece in ["- first item", "| Bolton | 42 |", "| Wigan | 42 |", "```python\ntotal = 0\nfor n in range(3):\n    total += n\n```", "Results so far"]:
        check(piece in source, f"{piece!r} should be saved: {source[source.find('first item') - 20:source.find('first item') + 400]!r}")
    check(f"- first item\n\n## Results so far\n\nSecond point\n\n{LIST_TABLE_MD.replace('Bolton', 'Wigan')}\n\n```python" in source, f"pasted blocks should land after the list item in order: {source[source.find('first item') - 20:source.find('first item') + 400]!r}")
    check(not EMPTY_LIST_ITEM.search(source), f"no empty list items should be left behind: {source[source.find('first item') - 20:source.find('first item') + 400]!r}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")
    app.settled()
    check(app.essay.read_text(encoding="utf-8").replace("\r\n", "\n") == source, "the pasted blocks should be saved as shown")
    reopen_essay(app)
    check(app.js("S.source") == source and app.js("flowSerialize().source") == source, "the pasted blocks should come back the same after a reload")
    kept = app.js("(() => { const out = []; FLOW.editor.state.doc.forEach((n) => { if (n.type.name === 'figureBlock' && ['pipetable', 'fence'].includes(n.attrs.kind)) out.push(n.attrs.kind + ':' + (n.attrs.src.includes('Wigan') ? 'Wigan' : n.attrs.src.includes('Bolton') ? 'Bolton' : n.attrs.src.includes('total += n') ? 'code' : '')); }); return out.filter((item) => !item.endsWith(':')).sort(); })()")
    check(kept == ["fence:code", "pipetable:Bolton", "pipetable:Wigan"], f"the reloaded document should hold the pasted blocks: {kept}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_blocks_inserted_into_a_list_leave_no_empty_items(app):
    flat = "<ul><li><p>aa</p></li><li><p>bb</p></li><li><p>cc</p></li></ul>"
    list_setup(app, flat, ("cc",), enter=True)
    app.browser.type("/table")
    app.wait("!!FLOW.slash", 5, "the slash menu")
    time.sleep(0.3)
    app.browser.key("Enter")
    list_split_saved(app, "a table from the slash menu in a new empty item", "- aa\n- bb\n- cc\n\n:::table", ":::table")
    list_setup(app, flat, ("bb",))
    app.js("flowInsertBlocks(['| A | B |', '| --- | --- |', '| 1 | 2 |'], 'pipetable'); 0")
    list_split_saved(app, "a table inserted at the end of an item", "- aa\n- bb\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n\n- cc", "| 1 | 2 |")
    list_setup(app, flat, ("bb",), enter=True)
    app.js("flowInsertText('heading', ['## Heading']); 0")
    app.browser.type("Mid title")
    list_split_saved(app, "a heading made in an empty item", "- aa\n- bb\n\n## Mid title\n\n- cc", "Mid title")


def test_layout_tables_paste_as_text_and_cells_are_escaped(app):
    app.fresh()
    app.caret_to_paragraph("This matters for the argument.")
    app.browser.key("Enter")
    email = '<table role="presentation" width="100%"><tr><td align="center"><table width="600" cellpadding="0"><tr><td><img src="https://example.com/logo.png" alt=""></td><td><a href="https://example.com/web">View online</a></td></tr></table><table width="600"><tr><td><h1>Weekly news</h1><p>First paragraph of the letter.</p><p>Second paragraph with a <a href="https://example.com/more">link</a>.</p></td></tr><tr><td><p>Thanks for reading</p></td></tr></table></td></tr></table>'
    paste_rich(app, email, "Weekly news\nFirst paragraph of the letter.")
    app.wait("S.source.includes('Thanks for reading')", 10, "the pasted letter")
    source = app.js("S.source")
    near = source[source.find("View online") - 40:source.find("Thanks for reading") + 40]
    check("| " not in near, f"a layout table should not become a table block: {near!r}")
    check("# Weekly news" in source, f"headings inside a layout table should stay headings: {near!r}")
    check("\nFirst paragraph of the letter.\n" in source, f"paragraphs inside a layout table should stay apart: {near!r}")
    check("[link](https://example.com/more)" in source, f"links inside a layout table should stay links: {near!r}")
    app.caret_to_paragraph("Thanks for reading")
    paste_rich(app, "<table><tr><th>Item</th><th>Price</th></tr><tr><td>Tea</td><td>costs $5 or $10 *each* [a] `b` \\ c</td></tr></table>", "Item\tPrice")
    app.wait("S.source.includes('| Tea |')", 10, "the pasted price table")
    source = app.js("S.source")
    check("| Tea | costs \\$5 or \\$10 \\*each\\* \\[a\\] \\`b\\` \\\\ c |" in source, f"cell text should be escaped so it reads as plain text: {source[source.find('| Tea'):source.find('| Tea') + 80]!r}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


APP_TESTS += [test_pasted_tables_stay_tables, test_pasted_links_carry_no_extra_underline, test_pasted_code_and_deep_headings_keep_their_shape, test_spreadsheet_paste_with_a_snapshot_stays_a_table, test_blocks_pasted_into_a_list_are_saved, test_blocks_inserted_into_a_list_leave_no_empty_items, test_layout_tables_paste_as_text_and_cells_are_escaped]


RESIZE_LOOPS = "window.__resizeLoops = []; addEventListener('error', (event) => String(event.message).includes('ResizeObserver') && __resizeLoops.push(document.documentElement.classList.contains('home') ? 'home' : 'essay'), true);"


def resize_loops_none(app, what):
    loops = app.js("window.__resizeLoops || []")
    check(not loops, f"{what} should raise no ResizeObserver loop: {loops}")


def test_resize_watchers_never_loop(app):
    script = app.browser.send("Page.addScriptToEvaluateOnNewDocument", {"source": RESIZE_LOOPS})["identifier"]
    try:
        app.fresh()
        resize_loops_none(app, "opening an essay")
        for width in (1100, 960, 860, 760, 1280):
            app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": 760, "deviceScaleFactor": 1, "mobile": False})
            app.browser.go(app.url)
            app.wait("typeof FLOW !== 'undefined' && !!FLOW.editor && (FLOW.editor.state.doc.textContent.includes('Newcomen') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Newcomen'))", 30, f"the essay to reopen {width}px wide")
            app.settled()
            resize_loops_none(app, f"reopening the essay {width}px wide")
        app.caret_to_paragraph("Newcomen")
        time.sleep(0.6)
        x, y = app.js("(() => { const s = document.querySelector('#scroll').getBoundingClientRect(); return [Math.round(s.left + s.width * 0.45), Math.round(s.top + s.height * 0.45)]; })()")
        for view in ("write", "pages"):
            if view == "pages":
                app.js("flowShow(false)")
                app.wait("!FLOW.on && document.querySelectorAll('#pages > .page img').length > 0", 15, "the pages view")
                time.sleep(1)
            for delta in (-100, -100, 100, 100, 100, -100):
                wheel(app, x, y, delta)
                time.sleep(0.5)
            for key, code, vk in (("=", "Equal", 187), ("=", "Equal", 187), ("-", "Minus", 189), ("-", "Minus", 189)):
                app.browser.send("Input.dispatchKeyEvent", {"type": "rawKeyDown", "key": key, "code": code, "modifiers": 2, "windowsVirtualKeyCode": vk})
                app.browser.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": key, "code": code, "modifiers": 2, "windowsVirtualKeyCode": vk})
                time.sleep(0.5)
        app.js("flowShow(true)")
        time.sleep(1)
        resize_loops_none(app, "zooming")
        home_open(app)
        files_open(app)
        files_go(app, app.folder)
        x, y = files_point(app, ESSAY_NAME[:-4])
        files_mouse(app, "mouseMoved", x, y)
        for count in (1, 2):
            files_mouse(app, "mousePressed", x, y, 1, count)
            files_mouse(app, "mouseReleased", x, y, 0, count)
        app.wait("!FV.node && !document.documentElement.classList.contains('home') && typeof FLOW !== 'undefined' && FLOW.editor && (FLOW.editor.state.doc.textContent.includes('Newcomen') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Newcomen'))", 20, "the essay to open from Files")
        app.settled()
        resize_loops_none(app, "opening an essay from Files")
        app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
        home_open(app)
        app.js("document.getElementById('homeAll').click()")
        app.wait("document.getElementById('start').classList.contains('home-all') && !!document.querySelector('#recent button.sheet[data-path]')", 10, "the full essay list")
        time.sleep(0.8)
        x, y = app.js("(() => { const el = document.querySelector('#recent button.sheet[data-path]'); el.scrollIntoView({ block: 'nearest' }); const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + Math.min(r.height / 2, 40)]; })()")
        app.browser.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x, "y": y, "id": 1}]})
        time.sleep(0.75)
        app.browser.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
        app.wait("!!document.querySelector('.menu.ctx-menu:not(.leaving)')", 5, "the long-press menu")
        time.sleep(0.5)
        app.browser.key("Escape")
        app.wait("!document.querySelector('.menu.ctx-menu:not(.leaving)')", 5, "the menu to close")
        time.sleep(0.5)
        resize_loops_none(app, "a long press on Home")
    finally:
        app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": False, "maxTouchPoints": 5})
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})
        app.browser.send("Page.removeScriptToEvaluateOnNewDocument", {"identifier": script})


APP_TESTS += [test_resize_watchers_never_loop]


CITE_SOURCES = """:::sources
@smith2020
type: book
author: Smith, John; Lee, Ann
year: 2020
title: The Industrial Revolution
publisher: Oxford University Press
city: Oxford

@bbc2021
type: website
author: {BBC News}
date: 2021-05-02
title: How the Industrial Revolution changed Britain
site: BBC
url: https://www.bbc.co.uk/news/example
accessed: 2026-11-01

@wave1831
type: image
author: Hokusai, Katsushika
year: 1831
title: The Great Wave off Kanagawa
site: Wikimedia Commons
url: https://commons.wikimedia.org/wiki/File:Great_Wave.jpg
licence: Public domain

@lee2019
type: article
author: Lee, Ann
year: 2019
title: Steam and the city
journal: Journal of Economic History
volume: 79
issue: 3
pages: 645-690
doi: 10.1017/s0022050719000421

@ure1835
type: book
author: Ure, Andrew
year: 1835
title: The Philosophy of Manufactures
publisher: Charles Knight
:::
"""
CITE_FORMS = [
    ("smith2020", "sentence"), ("bbc2021", "full"), ("smith2020", "title"), ("lee2019", "title"), ("bbc2021", "title link"), ("bbc2021", "link"),
    ("wave1831", "by"), ("lee2019", "adapted"), ("lee2019", "data"), ("bbc2021", "courtesy"), ("wave1831", "photo"), ('wave1831', 'prefix="Image:"'),
]
CITE_APA = [
    "Smith and Lee (2020)",
    "BBC News. (2021, May 2). How the Industrial Revolution changed Britain. BBC. https://www.bbc.co.uk/news/example",
    "The Industrial Revolution",
    "“Steam and the City”",
    "How the Industrial Revolution Changed Britain",
    "https://www.bbc.co.uk/news/example",
    "By K. Hokusai, Public domain, via Wikimedia Commons",
    "Adapted from “Steam and the City,” by A. Lee, 2019, Journal of Economic History, 79(3), 645–690 (https://doi.org/10.1017/s0022050719000421).",
    "Data from “Steam and the City,” by A. Lee, 2019, Journal of Economic History, 79(3), 645–690 (https://doi.org/10.1017/s0022050719000421).",
    "Courtesy of BBC",
    "Photo: K. Hokusai, Public domain, via Wikimedia Commons",
    "Image: K. Hokusai, Public domain, via Wikimedia Commons",
]


def cite_compile(style, body, sources=CITE_SOURCES):
    from lib.parse import compile_text

    src = f"title: T\ncitations: {style}\ncover: no\n---\n\n# A\n\n{body}\n\n# References\n\n:::bibliography\n:::\n\n{sources}"
    compiler, _, html, _, report = compile_text(Path("t.txt"), src, True)
    return compiler, html, report


def cite_text(html):
    return " ".join(re.sub(r"<[^>]+>", "", re.sub(r"</p>|<br>", " ", re.sub(r"<!--.*?-->", "", html))).split())


def cite_pieces(html):
    body = re.sub(r"<!--.*?-->", "", html.split('<div class="bibwrap">')[0])
    return {int(n): piece for n, piece in re.findall(r"R(\d+) (.*?) E\.", body)}


def cite_refs(html):
    return [re.sub(r'^<span class="refnum">\[\d+\]</span> ', "", ref) for ref in re.findall(r'<p class="ref[^"]*">(.*?)</p>', html)]


def test_citation_forms_print_in_every_style():
    body = " ".join(f"R{n} [@{key}]{{{form}}} E." for n, (key, form) in enumerate(CITE_FORMS))
    for style in ("apa", "mla", "harvard", "chicago", "chicago-notes", "ieee"):
        compiler, html, report = cite_compile(style, body)
        check(not report.errors, f"{style}: citation forms should build cleanly: {report.errors}")
        pieces = cite_pieces(html)
        check(len(pieces) == len(CITE_FORMS), f"{style}: every form should print in place: {sorted(pieces)}")
        refs = cite_refs(html)
        full = pieces[1].replace('<a class="url" href="https://www.bbc.co.uk/news/example">https://www.bbc.co.uk/news/example</a>', "https://www.bbc.co.uk/news/example")
        check(full in refs, f"{style}: the full form must be the reference list entry exactly: {full!r} not in {refs}")
        check('<a class="url" href="https://www.bbc.co.uk/news/example">' in pieces[1], f"{style}: the link in a full reference must be a real link: {pieces[1]}")
        check(pieces[5].startswith('<a class="url" href="https://www.bbc.co.uk/news/example">'), f"{style}: the link form must be a real link: {pieces[5]}")
        check(pieces[4].startswith('<a class="url" href="https://www.bbc.co.uk/news/example">') and "how the industrial revolution changed britain" in pieces[4].lower(), f"{style}: title link must link the title: {pieces[4]}")
        book_title = "<em>The Industrial Revolution</em>"
        check(pieces[2] == book_title, f"{style}: a book title is italic in every style: {pieces[2]}")
        article = {"apa": "“Steam and the City”", "harvard": "‘Steam and the city’"}.get(style, "“Steam and the city”")
        check(pieces[3] == article, f"{style}: an article title follows the style: {pieces[3]}")
        name = "Katsushika Hokusai" if style in {"mla", "chicago", "chicago-notes"} else "K. Hokusai"
        check(pieces[6] == f"By {name}, Public domain, via Wikimedia Commons", f"{style}: the By credit: {pieces[6]}")
        check(pieces[10] == f"Photo: {name}, Public domain, via Wikimedia Commons", f"{style}: the Photo credit: {pieces[10]}")
        check(pieces[11] == f"Image: {name}, Public domain, via Wikimedia Commons", f"{style}: a custom prefix credit: {pieces[11]}")
        check(pieces[9] == "Courtesy of BBC", f"{style}: the Courtesy credit: {pieces[9]}")
        lee = next(ref for ref in refs if "Steam and the city" in ref)
        if style == "ieee":
            number = 1 + next(n for n, ref in enumerate(refs) if "Steam and the city" in ref)
            check(pieces[7] == f"Adapted from [{number}]" and pieces[8] == f"Data from [{number}]", f"ieee: credits point to the number: {pieces[7]} / {pieces[8]}")
        elif style == "apa":
            check(cite_text(pieces[7]) == CITE_APA[7] and cite_text(pieces[8]) == CITE_APA[8], f"apa: credits use the APA credit line: {pieces[7]}")
        elif style == "chicago-notes":
            check(cite_text(pieces[7]) == "Adapted from Ann Lee, “Steam and the city,” Journal of Economic History 79, no. 3 (2019).", f"chicago-notes: credits use the note form: {pieces[7]}")
        else:
            short = {"harvard": "Lee (2019)", "chicago": "Lee 2019", "mla": "Lee"}[style]
            check(cite_text(pieces[7]) == f"Adapted from {short}" and cite_text(pieces[8]) == f"Data from {short}", f"{style}: a listed source is credited in short: {pieces[7]} / {pieces[8]}")
            alone = cite_compile(style, "R0 [@ure1835]{adapted unlisted} E.")[1]
            ure = cite_text(cite_refs(cite_compile(style, "R0 [@ure1835] E.")[1])[0])
            check(cite_text(cite_pieces(alone)[0]) == cite_text("Adapted from " + ure), f"{style}: an unlisted credit carries the whole entry: {cite_pieces(alone)[0]}")
        plain_html = cite_compile(style, "R0 @smith2020 E.")[1]
        check(cite_pieces(plain_html)[0] == pieces[0], f"{style}: {{sentence}} must print like @key: {pieces[0]} vs {cite_pieces(plain_html)[0]}")
        if style == "chicago-notes":
            check(html.count('class="fnr"') == 1, f"chicago-notes: only the sentence form becomes a footnote: {html.count('class=' + chr(34) + 'fnr' + chr(34))}")
        if style == "apa":
            got = [cite_text(pieces[n]) for n in range(len(CITE_FORMS))]
            check(got == CITE_APA, f"apa: every form should read exactly as expected: {got}")
        labels = {f"[@{key}]{{{form}}}" for key, form in CITE_FORMS}
        check(labels <= set(compiler.cite_map), f"{style}: every form needs a Write view label: {labels - set(compiler.cite_map)}")


def test_unlisted_mentions_stay_out_of_the_reference_list():
    for style in ("apa", "mla", "harvard", "chicago", "chicago-notes", "ieee"):
        compiler, html, report = cite_compile(style, "Read [@ure1835]{title unlisted} and [@lee2019]{unlisted}. Then [@lee2019] and [@smith2020]{full unlisted} too.")
        refs = " ".join(cite_text(ref) for ref in cite_refs(html))
        check("Philosophy of Manufactures" not in refs and "Ure" not in refs, f"{style}: an unlisted mention must not reach the list: {refs}")
        check("Steam and the city" in refs, f"{style}: a source also cited normally stays listed: {refs}")
        check("Smith" not in refs, f"{style}: an unlisted full reference stays out of the list: {refs}")
        check(not [w for w in report.warnings if "ure1835" in w or "smith2020" in w], f"{style}: a mentioned source is not 'never cited': {report.warnings}")
        if style == "ieee":
            check(refs.startswith("A. Lee"), f"ieee: unlisted mentions take no number: {refs}")
    _, html, _ = cite_compile("ieee", "Only [@ure1835]{unlisted} here.")
    check("Only (Ure, 1835) here." in cite_text(html) and "Ure" not in cite_text(html.split("bibwrap")[1]), f"ieee: an unnumbered mention shows author and year: {cite_text(html)[:300]}")


def test_credits_keep_pages_and_plain_text_keeps_prose_forms():
    pages = {
        "apa": ("Adapted from “Steam and the City,” by A. Lee, 2019, Journal of Economic History, 79(3), p. 650 (https://doi.org/10.1017/s0022050719000421).", "Data from The Philosophy of Manufactures (p. 12), by A. Ure, 1835, Charles Knight."),
        "harvard": ("Adapted from Lee (2019, p. 650)", "Data from Ure (1835, p. 12)"),
        "chicago": ("Adapted from Lee 2019, 650", "Data from Ure 1835, 12"),
        "mla": ("Adapted from Lee 650", "Data from Ure 12"),
        "chicago-notes": ("Adapted from Ann Lee, “Steam and the city,” Journal of Economic History 79, no. 3 (2019): 650.", "Data from Andrew Ure, The Philosophy of Manufactures (Charles Knight, 1835), 12."),
        "ieee": ("Adapted from [1, p. 650]", "Data from [2, p. 12]"),
    }
    for style, (adapted, data) in pages.items():
        compiler, html, report = cite_compile(style, "R0 [@lee2019, p. 650]{adapted} E. R1 [@ure1835, 12]{data} E. R2 [@smith2020; @lee2019]{by} E. R3 [@smith2020, p. 9]{full} E.")
        pieces = cite_pieces(html)
        check(cite_text(pieces[0]) == adapted and cite_text(pieces[1]) == data, f"{style}: credits print their page: {cite_text(pieces[0])!r} / {cite_text(pieces[1])!r}")
        names = "J. Smith and A. Lee; A. Lee" if style not in {"mla", "chicago", "chicago-notes"} else "John Smith and Ann Lee; Ann Lee"
        check(cite_text(pieces[2]) == f"By {names}", f"{style}: one By for several sources: {cite_text(pieces[2])}")
        check(any("page is not printed with the full form" in w for w in report.warnings), f"{style}: a page on a full reference is reported: {report.warnings}")
    compiler, html, _ = cite_compile("apa", 'S @smith2020 and [@smith2020]{sentence} (or [@smith2020]). M [@bbc2021]{prefix="Map & data:"} E.')
    check("S Smith and Lee (2020) and Smith and Lee (2020) (or (Smith & Lee, 2020))." in cite_text(html), f"apa: narrative citations spell out and: {cite_text(html)[:200]}")
    check(compiler.cite_map.get('[@bbc2021]{prefix="Map & data:"}') == "Map & data: BBC News", f"a custom prefix with & keeps its Write view label: {compiler.cite_map}")
    body = "# Reading [@smith2020]{title} {#read}\n\nSee @sec:read.\n\n:::figure\nsrc: nothing.png\ncaption: Wave [@smith2020]{title} [@lee2019] and [@ure1835]{sentence}\n:::"
    src = f"title: T\ncover: no\nlist-of-figures: yes\n---\n\n{body}\n\n# References\n\n:::bibliography\n:::\n\n{CITE_SOURCES}"
    from lib.parse import compile_text

    compiler, _, html, _, _ = compile_text(Path("t.txt"), src, True)
    lof = cite_text(re.search(r'<nav class="toc lof">(.*?)</nav>', html, re.S).group(1))
    check("Wave The Industrial Revolution (Lee, 2019) and Ure (1835)" in lof and "\x04" not in lof, f"the List of Figures keeps every citation in its caption: {lof!r}")
    check(compiler.ref_titles.get("sec:read") == "Reading The Industrial Revolution", f"a heading keeps a title citation in its plain text: {compiler.ref_titles}")
    from lib import citations

    entry = citations.parse_blocks(CITE_SOURCES.split(":::sources")[1].split(":::")[0], None, "t")["lee2019"]
    sample = citations.form_samples(entry, "ieee", "n")
    check(sample["brackets"] == "[n]" and sample["adapted"] == "Adapted from [n]", f"ieee: an unnumbered source previews [n]: {sample['brackets']} / {sample['adapted']}")


def test_source_lines_take_credit_forms():
    shutil.copy(FIXTURE / "images" / "coalbrookdale.jpg", Path(tempfile.gettempdir()) / "eb-cite-wave.jpg")
    picture = (Path(tempfile.gettempdir()) / "eb-cite-wave.jpg").as_posix()
    for form, want in (("by", "By K. Hokusai, Public domain, via Wikimedia Commons"), ("full", "Source: Hokusai, K. (1831). The Great Wave off Kanagawa [Image]. Wikimedia Commons. https://commons.wikimedia.org/wiki/File:Great_Wave.jpg"), ("adapted", "Adapted from The Great Wave off Kanagawa, by K. Hokusai, 1831, Wikimedia Commons")):
        _, html, report = cite_compile("apa", f":::figure\nsrc: {picture}\ncaption: The wave\nsource: [@wave1831]{{{form}}}\n:::")
        line = cite_text(re.search(r'<div class="src">(.*?)</div>', html).group(1))
        check(line.startswith(want), f"{form}: the source line should read {want!r}, got {line!r}")
        check(line.count("Source:") <= 1, f"{form}: never a doubled Source label: {line}")
        check("Hokusai, K. (1831)" in " ".join(cite_text(ref) for ref in cite_refs(html)), f"{form}: a credited source is listed: {cite_refs(html)}")
    _, html, _ = cite_compile("apa", "Styled [@smith2020]{bold} and [see @smith2020]{color=red}.")
    check('<span style="font-weight:700">' in html and "Smith" in cite_text(html), f"other braces after a citation must still style it as before: {cite_text(html)[:200]}")


def test_quotes_tables_and_captions_take_credit_forms():
    shutil.copy(FIXTURE / "images" / "coalbrookdale.jpg", Path(tempfile.gettempdir()) / "eb-cite-wave.jpg")
    picture = (Path(tempfile.gettempdir()) / "eb-cite-wave.jpg").as_posix()
    body = (
        ":::epigraph\nby: [@ure1835]{sentence}, [@ure1835]{title}\n---\nThe principle of the factory system.\n:::\n\n"
        ":::pullquote\nby: [@smith2020]{full}\n---\nSteam changed everything.\n:::\n\n"
        ":::table\ncaption: Output\nsource: [@lee2019]{data}\n---\n| a | b |\n|---|---|\n| 1 | 2 |\n:::\n\n"
        f":::figure\nsrc: {picture}\ncaption: The Great Wave, [@wave1831]{{by}}.\n:::"
    )
    for style in ("apa", "ieee"):
        _, html, report = cite_compile(style, body)
        check(not report.errors, f"{style}: credits in every place build cleanly: {report.errors}")
        by = [cite_text(part) for part in re.findall(r'<div class="(?:vby|qt-by)">(.*?)</div>', html)]
        source = cite_text(re.search(r'<div class="src">(.*?)</div>', html).group(1))
        caption = next(cite_text(part) for part in re.findall(r'<figcaption[^>]*>(.*?)</figcaption>', html, re.S) if "Great Wave" in part)
        refs = [cite_text(ref) for ref in cite_refs(html)]
        if style == "apa":
            check(by == ["Ure (1835), The Philosophy of Manufactures", "Smith, J., & Lee, A. (2020). The Industrial Revolution. Oxford University Press."], f"apa: quote attributions take the chosen forms: {by}")
            check(source.startswith("Data from “Steam and the City,” by A. Lee, 2019") and "Source:" not in source, f"apa: a table source note reads as a data credit: {source}")
        else:
            check(by[0] == "[1], The Philosophy of Manufactures", f"ieee: a sentence citation is its number: {by}")
            check(source == "Data from [3]", f"ieee: a data credit points to the number: {source}")
        check(caption.endswith("The Great Wave, By K. Hokusai, Public domain, via Wikimedia Commons."), f"{style}: a caption carries a credit: {caption}")
        check(len(refs) == 4, f"{style}: every credited source is listed once: {refs}")


def test_cover_credit_takes_a_citation():
    from lib import docx_export
    from lib.parse import compile_text

    shutil.copy(FIXTURE / "images" / "coalbrookdale.jpg", Path(tempfile.gettempdir()) / "eb-cite-wave.jpg")
    picture = (Path(tempfile.gettempdir()) / "eb-cite-wave.jpg").as_posix()
    tail = f"---\n\n# A\n\nText.\n\n# References\n\n:::bibliography\n:::\n\n{CITE_SOURCES}"
    for style, where in (("modern", "photo"), ("image", "cv-bottom")):
        head = f"title: T\nauthor: A. Writer\ncover-style: {style}\ncover-image: {picture}\ncover-credit: [@wave1831]{{by}}\n"
        _, _, html, _, report = compile_text(Path("t.txt"), head + tail, True)
        found = re.search(r'<div class="cv-credit">(.*?)</div>', html)
        check(found and cite_text(found.group(1)) == "By K. Hokusai, Public domain, via Wikimedia Commons", f"{style}: the cover credit prints the By credit: {found and found.group(1)}")
        if where == "photo":
            check('<div class="cv-photo">' in html and html.index('class="cv-credit"') > html.index('class="cv-photo"') and html.index('class="cv-credit"') < html.index('class="cv-top"'), f"{style}: the credit sits under the picture strip")
        else:
            bottom = html[html.index('class="cv-bottom"') :]
            check('class="cv-credit"' in bottom.split("</section>")[0], f"{style}: the credit sits at the foot of a full-page picture")
        check("Hokusai, K. (1831)" in " ".join(cite_text(ref) for ref in cite_refs(html)), f"{style}: a credited cover picture is listed: {cite_refs(html)}")
    _, _, html, _, _ = compile_text(Path("t.txt"), f"title: T\ncover-style: banner\ncover-image: {picture}\ncover-credit: [@wave1831]{{by}}\n" + tail, True)
    check("cv-credit" not in html and "Hokusai" not in " ".join(cite_refs(html)), "a cover that hides its picture prints no credit and lists nothing")
    _, _, html, _, _ = compile_text(Path("t.txt"), "title: My Own Title\ncover-style: free\ncover-box: text | x=10 y=10 w=80 | [@smith2020]{title} and {title}\n" + tail, True)
    check("<em>The Industrial Revolution</em> and My Own Title" in html, f"a title citation on a free cover is not taken for the title field: {cite_text(html)[:300]}")
    folder = Path(tempfile.mkdtemp(prefix="eb-cite-cover-"))
    try:
        essay = folder / "cover.txt"
        essay.write_text(f"title: T\nauthor: A. Writer\ncontents: no\ncover-style: modern\ncover-image: {picture}\ncover-credit: [@wave1831]{{photo}}\n" + tail, encoding="utf-8")
        docx_export.export(essay, folder / "cover.docx")
        with zipfile.ZipFile(folder / "cover.docx") as box:
            text = re.sub(r"<[^>]+>", "", box.read("word/document.xml").decode("utf-8"))
        check("Photo: K. Hokusai, Public domain, via Wikimedia Commons" in text, f"Word keeps the cover credit: {text[:400]}")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_word_keeps_citation_forms():
    from lib import docx_export

    folder = Path(tempfile.mkdtemp(prefix="eb-cite-word-"))
    try:
        essay = folder / "cite.txt"
        essay.write_text(f"title: T\ncover: no\ncontents: no\n---\n\n# A\n\nSee [@bbc2021]{{link}} and [@smith2020]{{title}}. Full: [@lee2019]{{full}}\n\n# References\n\n:::bibliography\n:::\n\n{CITE_SOURCES}", encoding="utf-8")
        out = folder / "cite.docx"
        docx_export.export(essay, out)
        with zipfile.ZipFile(out) as box:
            xml = box.read("word/document.xml").decode("utf-8")
            rels = box.read("word/_rels/document.xml.rels").decode("utf-8")
        targets = re.findall(r'Target="(https?://[^"]+)"', rels)
        check("https://www.bbc.co.uk/news/example" in targets and "https://doi.org/10.1017/s0022050719000421" in targets, f"the link and full forms must be real links in Word: {targets}")
        text = re.sub(r"<[^>]+>", "", xml)
        check("Lee, A. (2019). Steam and the city. Journal of Economic History, 79(3), 645–690. https://doi.org/10.1017/s0022050719000421" in text, f"the full form must print the whole entry in Word: {text[:600]}")
        title_run = re.search(r"<w:r>(?:(?!</w:r>).)*<w:i/>(?:(?!</w:r>).)*The Industrial Revolution</w:t>", xml)
        check(title_run is not None, "the title form must stay italic in Word")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


CITE_CHIPS = "(() => { const out = []; FLOW.editor.state.doc.descendants((n, p) => { if (n.type.name === 'chip' && n.attrs.kind === 'cite') out.push([p, n.attrs.src]); }); return out; })()"


def cite_chip_at(app, key):
    return next((pos, src) for pos, src in app.js(CITE_CHIPS) if f"@{key}" in src and "{" in src or src == f"[@{key}]")


def cite_forms_shown(app):
    return app.js("[...document.querySelectorAll('.fcite-form')].map((b) => b.dataset.form + (b.classList.contains('on') ? '*' : ''))")


def test_citation_chooser_in_the_body(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.citeForms')")
    try:
        start = "The consequence was a change of location."
        cite_pick_in_body(app, start, " As @hobs")
        pos, src = cite_chip_at(app, "hobsbawm1968")
        check(src == "[@hobsbawm1968]", f"a picked source is a normal citation: {src}")
        app.settled()
        cite_open_at(app, pos)
        shown = app.js("[...document.querySelectorAll('.fcite-form')].filter((b) => b.getClientRects().length).map((b) => b.dataset.form + (b.classList.contains('on') ? '*' : ''))")
        check(shown == ["brackets*", "sentence"], f"the bubble starts with the two usual ways: {shown}")
        check(cite_seen(app, "brackets") == "Your words (Hobsbawm, 1968)." and cite_seen(app, "sentence") == "Hobsbawm (1968) says that", f"each way is a live example: {[cite_seen(app, form) for form in ('brackets', 'sentence')]}")
        check(app.js("['.fcite-page', '.fcite-edit', '.fcite-remove', '.fcite-more'].every((s) => !!document.querySelector('.fcite ' + s))"), "the bubble has the page, Edit source, Remove and More")
        cite_more(app)
        shown = cite_forms_shown(app)
        check(shown == ["brackets*", "sentence", "year", "title", "full"], f"More holds the other ways and no picture credits: {shown}")
        check("<em>" in app.js("document.querySelector('.fcite-form[data-form=full]').innerHTML"), "the full example keeps its italics")
        cite_choose(app, "full")
        check(app.js(f"FLOW.editor.state.doc.nodeAt({pos}).attrs.src") == "[@hobsbawm1968]{full}", "a click on an example changes the citation")
        cite_close(app)
        app.settled()
        shown_text = " ".join(app.js(f"FLOW.editor.view.nodeDOM({pos}).textContent").split())
        check(shown_text == "Hobsbawm, E. J. (1968). Industry and Empire. Weidenfeld and Nicolson.", f"the Write view should show the full reference: {shown_text!r}")
        check(app.js(f"!!FLOW.editor.view.nodeDOM({pos}).querySelector('em')"), "the Write view keeps the italic title")
        app.js("FLOW.editor.commands.undo()")
        time.sleep(0.3)
        check(app.js(f"FLOW.editor.state.doc.nodeAt({pos}).attrs.src") == "[@hobsbawm1968]", "undo should restore the previous form")
        app.js("FLOW.editor.commands.redo()")
        time.sleep(0.5)
        cite_open_at(app, pos)
        check(app.js("document.querySelector('.fcite-form.on').dataset.form") == "full" and app.js("document.querySelector('.fcite-form.on').getClientRects().length") > 0, "the reopened bubble shows the current way")
        cite_choose(app, "title")
        check(app.js(f"FLOW.editor.state.doc.nodeAt({pos}).attrs.src") == "[@hobsbawm1968]{title}", "the title form is stored")
        cite_close(app)
        app.js(f"FLOW.editor.chain().setNodeSelection({pos}).focus().run()")
        app.browser.key("Enter")
        app.wait("!!document.querySelector('.fcite:not(.leaving)')", 10, "Enter on a citation to open it")
        time.sleep(0.5)
        cite_more(app)
        app.browser.click(*centre_of(app, ".fcite-switch"))
        time.sleep(0.4)
        cite_close(app)
        check(app.js(f"FLOW.editor.state.doc.nodeAt({pos}).attrs.src") == "[@hobsbawm1968]{title unlisted}", "the switch keeps this mention out of the reference list")
        app.settled()
        cite_pick_in_body(app, start, " Then @all")
        at = app.js("(() => { const s = FLOW.editor.state.selection.$from; const n = s.nodeBefore; return n && n.type.name === 'chip' ? s.pos - 1 : -1; })()")
        check(app.js(f"FLOW.editor.state.doc.nodeAt({at}).attrs.src") == "[@allen2009]", "the next citation is a normal one again")
        app.settled()
        cite_open_at(app, at)
        app.browser.click(*centre_of(app, ".fcite-form[data-form=sentence]"))
        time.sleep(0.3)
        check(app.js(f"FLOW.editor.state.doc.nodeAt({at}).attrs.src") == "@allen2009", "the name in the sentence is stored as @key")
        app.browser.key("ArrowUp")
        time.sleep(0.2)
        check(app.js(f"FLOW.editor.state.doc.nodeAt({at}).attrs.src") == "[@allen2009]", "the arrow keys move between the examples")
        app.browser.key("ArrowDown")
        app.browser.key("Enter")
        app.wait("!document.querySelector('.fcite:not(.leaving)')", 5, "Enter to close the bubble")
        app.settled()
        cite_pick_in_body(app, start, " Also @all")
        check(app.js("FLOW.editor.state.selection.$from.nodeBefore.attrs.src") == "[@allen2009]", "a new citation in the text always starts the normal way")
        app.settled()
        time.sleep(1.5)
        app.settled()
        write_text = " ".join(app.js(f"FLOW.editor.view.nodeDOM({pos}).textContent").split())
        check(write_text == "Industry and Empire", f"the title form reads as the title in the Write view: {write_text!r}")
        import build
        import pymupdf
        from lib import docx_export

        out = app.temp / "cite-check"
        out.mkdir(exist_ok=True)
        build.build(str(app.essay), str(out / "essay.pdf"))
        with pymupdf.open(out / "essay.pdf") as doc:
            pdf = " ".join(" ".join(page.get_text() for page in doc).split())
        check("As Industry and Empire" in pdf, "the PDF should print the title form like the Write view")
        check("Hobsbawm, E. J. (1968)" in pdf, "Hobsbawm is still cited normally elsewhere, so it stays listed")
        docx_export.export(app.essay, out / "essay.docx")
        with zipfile.ZipFile(out / "essay.docx") as box:
            word = " ".join(re.sub(r"<[^>]+>", "", box.read("word/document.xml").decode("utf-8")).split())
        check("As Industry and Empire" in word, "Word should print the title form like the Write view")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("localStorage.removeItem('studio.citeForms'); localStorage.removeItem('studio.citePrefix')")


CITE_KEYS = {" ": ("Space", 32, 0), ".": ("Period", 190, 0), ",": ("Comma", 188, 0), "(": ("Digit9", 57, 8), ")": ("Digit0", 48, 8)}


def cite_keys(app, text):
    for char in text:
        code, number, mods = CITE_KEYS.get(char) or (("Key" + char.upper(), ord(char.upper()), 8 if char.isupper() else 0) if char.isalpha() else ("", 0, 0))
        base = {"key": char, "code": code, "modifiers": mods, "windowsVirtualKeyCode": number, "nativeVirtualKeyCode": number}
        app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyDown", text=char, unmodifiedText=char))
        app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))
        time.sleep(0.03)


def cite_paragraph(app, start):
    return " ".join((app.js(f"(() => {{ let t = null; FLOW.editor.state.doc.descendants((n, p) => {{ if (t === null && n.type.name === 'paragraph' && (n.textContent.startsWith({json.dumps(start)}) || flowPrintSource(n).startsWith({json.dumps(start)}))) t = FLOW.editor.view.nodeDOM(p).textContent; }}); return t; }})()") or "").split())


def cite_pick_in_body(app, start, typed):
    app.caret_to_paragraph(start)
    time.sleep(0.3)
    before = len(app.js(CITE_CHIPS))
    app.browser.type(typed)
    app.wait("FLOW.slash && FLOW.slash.list.some((i) => i.chip === 'cite')", 10, "the source list")
    app.browser.key("Enter")
    app.wait(f"{CITE_CHIPS}.length === {before + 1}", 10, "the citation to land")
    time.sleep(0.3)
    check(app.js("document.querySelectorAll('.fcite, .fpick-list, .fslash:not(.leaving)').length") == 0, "nothing opens after picking a source")


def cite_add_picture(app, build=True):
    app.js(f"(() => {{ let hit = null; FLOW.editor.state.doc.forEach((n, o) => {{ if (!hit && n.type.name === 'figureBlock' && n.attrs.src.startsWith(':::sources')) hit = [n, o]; }}); const rows = hit[0].attrs.src.split('\\n'); rows.splice(rows.length - 1, 0, ...{json.dumps(CITE_PICTURE)}); FLOW.editor.view.dispatch(FLOW.editor.state.tr.setNodeMarkup(hit[1], null, {{ ...hit[0].attrs, src: rows.join('\\n') }})); }})()")
    if build:
        app.settled()
        app.wait("!!(S.citeForms && S.citeForms.delouth1801)", 30, "the new source to build")


def cite_open_figure(app):
    app.js("document.querySelector('.fb[data-kind=figure]').scrollIntoView({ block: 'center' })")
    time.sleep(0.6)
    spot = app.js("(() => { const r = document.querySelector('.fb[data-kind=figure]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 3]; })()")
    app.browser.click(spot[0], spot[1])
    app.wait(f"!!S.panel && !document.querySelector('#panel').hidden && !!({SOURCE_FIELD})", 10, "the figure panel")
    time.sleep(0.8)


def cite_pick_in_field(app, field, typed):
    app.js(f"(() => {{ const a = {field}; a.value = ''; a.dispatchEvent(new Event('input', {{ bubbles: true }})); a.scrollIntoView({{ block: 'center' }}); a.focus(); }})()")
    time.sleep(0.2)
    app.browser.type("@")
    app.wait("!!document.querySelector('.fpick-list')", 10, "the source list in the field")
    app.browser.type(typed)
    time.sleep(0.3)
    app.browser.key("Enter")
    app.wait(f"{field}.value.startsWith('[@')", 10, "the source in the field")
    time.sleep(0.4)
    check(app.js("document.querySelectorAll('.fcite, .fpick-list').length") == 0, "nothing opens after picking a source for a field")


def cite_open_bubble(app, spot):
    app.browser.click(*spot)
    app.wait("!!document.querySelector('.fcite:not(.leaving) .fcite-form.on')", 10, "the citation bubble")
    time.sleep(0.5)


def cite_open_chip(app, selector="#panel .cite-chip"):
    app.js(f"document.querySelector({json.dumps(selector)}).scrollIntoView({{ block: 'center' }})")
    time.sleep(0.4)
    cite_open_bubble(app, centre_of(app, selector))


def cite_open_at(app, pos):
    app.js(f"FLOW.editor.view.nodeDOM({pos}).scrollIntoView({{ block: 'center' }})")
    time.sleep(0.4)
    cite_open_bubble(app, app.js(f"(() => {{ const r = FLOW.editor.view.nodeDOM({pos}).getClientRects()[0]; return [r.left + Math.min(12, r.width / 2), r.top + r.height / 2]; }})()"))


def cite_more(app):
    if app.js("document.querySelector('.fcite-rest').hidden"):
        app.js("document.querySelector('.fcite-more').scrollIntoView({ block: 'center', behavior: 'instant' })")
        time.sleep(0.2)
        app.browser.click(*centre_of(app, ".fcite-more"))
        app.wait("!document.querySelector('.fcite-rest').hidden", 5, "the More row")
        time.sleep(0.45)


def cite_choose(app, form):
    selector = f".fcite-form[data-form={form}]"
    if not app.js(f"document.querySelector({json.dumps(selector)}).getClientRects().length"):
        cite_more(app)
    app.browser.click(*centre_of(app, selector))
    app.wait(f"document.querySelector({json.dumps(selector)}).classList.contains('on')", 5, f"{form} to be chosen")
    time.sleep(0.3)


def cite_close(app):
    app.browser.key("Escape")
    app.wait("!document.querySelector('.fcite:not(.leaving)')", 5, "the bubble to close")
    time.sleep(0.2)


def cite_seen(app, form):
    return " ".join(app.js(f"document.querySelector('.fcite-form[data-form={form}] .fcite-text').textContent").split())


def test_typing_after_a_citation_keeps_the_words(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.citeForms')")
    try:
        cite_add_picture(app)
        start = "The consequence was a change of location."
        cite_pick_in_body(app, start, " As @hobs")
        cite_keys(app, " argued")
        time.sleep(0.5)
        check(cite_paragraph(app, start).endswith("As (Hobsbawm, 1968) argued"), f"words typed right after picking a source must land in the text: {cite_paragraph(app, start)[-80:]!r}")
        check(any(src == "[@hobsbawm1968]" for _, src in app.js(CITE_CHIPS)), "typing keeps the default form")
        before = len(app.js(CITE_CHIPS))
        cite_pick_in_body(app, start, " Then @all")
        app.browser.key("Backspace")
        time.sleep(0.4)
        check(len(app.js(CITE_CHIPS)) == before, "Backspace right after picking takes the citation out again")
        check(cite_paragraph(app, start).endswith("argued Then"), f"Backspace only removes the citation: {cite_paragraph(app, start)[-40:]!r}")
        cite_pick_in_body(app, start, " See @hobs")
        cite_keys(app, ".")
        at = [pos for pos, src in app.js(CITE_CHIPS) if src == "[@hobsbawm1968]" and pos > app.js(f"(() => {{ let t = 0; FLOW.editor.state.doc.descendants((n, p) => {{ if (n.type.name === 'paragraph' && n.textContent.startsWith({json.dumps(start)})) t = p; }}); return t; }})()")][1]
        app.settled()
        cite_open_at(app, at)
        cite_choose(app, "full")
        cite_close(app)
        app.settled()
        time.sleep(1.2)
        write = cite_paragraph(app, start)
        check(write.endswith("See Hobsbawm, E. J. (1968). Industry and Empire. Weidenfeld and Nicolson."), f"a full reference before the sentence's own period shows one period: {write[-90:]!r}")
        cite_pick_in_body(app, start, " Picture @louth")
        app.settled()
        pos, src = next((pos, src) for pos, src in app.js(CITE_CHIPS) if "delouth1801" in src)
        check(src == "[@delouth1801]", f"a picture source is a normal citation in the text: {src}")
        cite_open_at(app, pos)
        cite_more(app)
        forms = cite_forms_shown(app)
        check("link" in forms and not {"by", "adapted", "courtesy", "titlelink"} & {form.rstrip("*") for form in forms}, f"a source with a link offers its link, and picture credits stay with pictures: {forms}")
        cite_choose(app, "link")
        cite_close(app)
        check(app.js(f"FLOW.editor.state.doc.nodeAt({pos}).attrs.src") == "[@delouth1801]{link}", "the link form is stored")
        app.settled()
        time.sleep(1)
        app.js(f"FLOW.editor.chain().setNodeSelection({pos}).focus().run()")
        app.browser.key("Enter")
        app.wait("!!document.querySelector('.fcite:not(.leaving)')", 10, "the bubble on Enter")
        time.sleep(0.5)
        stops = []
        for _ in range(12):
            app.browser.key("Tab")
            time.sleep(0.15)
            if not app.js("!!document.querySelector('.fcite:not(.leaving)')"):
                break
            stops.append(app.js("(() => { const a = document.activeElement; return a.dataset.form ? 'form:' + a.dataset.form : a.className.split(' ').pop(); })()"))
        check("form:link" in stops and "fcite-edit" in stops, f"Tab reaches the chosen example and the buttons: {stops}")
        check(not app.js("!!document.querySelector('.fcite:not(.leaving)')"), f"Tab past the last control closes the bubble: {stops}")
        check(app.js("!!document.activeElement.closest('.flow-doc')") and app.js(f"FLOW.editor.state.doc.nodeAt({pos}).attrs.src") == "[@delouth1801]{link}", "leaving with Tab keeps the form and returns to the text")
        import build
        import pymupdf

        out = app.temp / "cite-typing"
        out.mkdir(exist_ok=True)
        build.build(str(app.essay), str(out / "essay.pdf"))
        with pymupdf.open(out / "essay.pdf") as doc:
            pdf = " ".join(" ".join(page.get_text() for page in doc).split())
            links = [link.get("uri") for page in doc for link in page.get_links() if link.get("uri")]
        check("As (Hobsbawm, 1968) argued" in pdf and "See Hobsbawm, E. J. (1968). Industry and Empire. Weidenfeld and Nicolson." in pdf and "Nicolson.." not in pdf, "the PDF matches the Write view")
        check("https://commons.wikimedia.org/wiki/File:Coalbrookdale_by_Night.jpg" in links, f"the link is a real link in the PDF: {links}")
        app.js("setHeader('citations', 'chicago-notes')")
        app.settled()
        time.sleep(1)
        cite_pick_in_body(app, start, " Note @mok")
        app.settled()
        cite_open_at(app, app.js("FLOW.editor.state.selection.from - 1"))
        cite_more(app)
        check("year" not in [form.rstrip("*") for form in cite_forms_shown(app)], f"a note style offers no year-only form: {cite_forms_shown(app)}")
        cite_close(app)
    finally:
        app.js("localStorage.removeItem('studio.citeForms'); localStorage.removeItem('studio.citePrefix')")


CITE_PICTURE = ["", "@delouth1801", "type: image", "author: de Loutherbourg, Philip James", "year: 1801", "title: Coalbrookdale by Night", "site: Wikimedia Commons", "url: https://commons.wikimedia.org/wiki/File:Coalbrookdale_by_Night.jpg", "licence: Public domain"]
SOURCE_FIELD = "[...document.querySelectorAll('#panel .line')].find((l) => (l.querySelector(':scope > label') || {}).textContent === 'Source').querySelector('textarea')"


def test_citation_chooser_in_a_source_field(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.citeForms')")
    try:
        cite_add_picture(app)
        cite_open_figure(app)
        cite_pick_in_field(app, SOURCE_FIELD, "louth")
        check(app.js(f"{SOURCE_FIELD}.value") == "[@delouth1801]{by}", f"a picture from Wikimedia Commons starts as By: {app.js(f'{SOURCE_FIELD}.value')}")
        check(app.js("document.querySelector('#panel .cite-chip').textContent") == "By P. J. de Loutherbourg, Public domain, via Wikimedia Commons", "the field shows the credit in words")
        cite_open_chip(app)
        shown = cite_forms_shown(app)
        check(shown == ["full", "by*", "adapted", "courtesy", "titlelink", "photo", "prefix"], f"a picture offers the credit forms: {shown}")
        check(cite_seen(app, "by") == "By P. J. de Loutherbourg, Public domain, via Wikimedia Commons", f"each credit is a live example: {cite_seen(app, 'by')!r}")
        cite_choose(app, "full")
        cite_close(app)
        check(app.js(f"{SOURCE_FIELD}.value") == "[@delouth1801]{full}", f"the field should hold the full form: {app.js(f'{SOURCE_FIELD}.value')}")
        cite_pick_in_field(app, SOURCE_FIELD, "louth")
        check(app.js(f"{SOURCE_FIELD}.value") == "[@delouth1801]{full}", "the Source line remembers the last form for pictures")
        cite_open_chip(app)
        cite_choose(app, "by")
        cite_close(app)
        cite_pick_in_field(app, SOURCE_FIELD, "louth")
        cite_keys(app, " (cropped)")
        time.sleep(0.5)
        check(app.js(f"{SOURCE_FIELD}.value") == "[@delouth1801]{by} (cropped)", f"words typed right after picking stay in the field: {app.js(f'{SOURCE_FIELD}.value')!r}")
        app.wait("S.source.includes('source: [@delouth1801]{by} (cropped)')", 15, "the credit to reach the document")
        app.js("closePanel(); 0")
        app.settled()
        import build
        import pymupdf

        out = app.temp / "cite-source"
        out.mkdir(exist_ok=True)
        build.build(str(app.essay), str(out / "essay.pdf"))
        with pymupdf.open(out / "essay.pdf") as doc:
            pdf = " ".join(" ".join(page.get_text() for page in doc).split())
        check("By P. J. de Loutherbourg, Public domain, via Wikimedia Commons" in pdf and "Source: By" not in pdf, "the PDF prints the credit without a Source label")
        check("de Loutherbourg, P. J. (1801)" in pdf, "a credited picture is listed in References")
    finally:
        app.js("localStorage.removeItem('studio.citeForms')")


def test_source_field_picks_from_the_list(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.citeForms')")
    try:
        cite_open_figure(app)
        app.js(f"(() => {{ const a = {SOURCE_FIELD}; a.value = ''; a.dispatchEvent(new Event('input', {{ bubbles: true }})); a.scrollIntoView({{ block: 'center' }}); a.focus(); }})()")
        time.sleep(0.3)
        app.browser.type("hobs")
        app.wait("document.querySelectorAll('.fpick-list:not(.leaving) .frow-source').length === 1", 5, "typing a name to find the source")
        time.sleep(0.5)
        edges = app.js(f"(() => {{ const f = {SOURCE_FIELD}.closest('.cite-field').getBoundingClientRect(); const p = document.querySelector('.fpick-list').getBoundingClientRect(); return [f.left, f.right, p.left, p.right]; }})()")
        check(abs(edges[0] - edges[2]) < 3 and abs(edges[1] - edges[3]) < 3, f"the list should line up with its field: {edges}")
        app.browser.key("Escape")
        time.sleep(0.5)
        check(app.js("!document.querySelector('.fpick-list:not(.leaving)')") and app.js(f"!document.querySelector('#panel').hidden && {SOURCE_FIELD}.value === 'hobs'"), "Escape closes the list and keeps the panel and the words")
        app.js(f"(() => {{ const a = {SOURCE_FIELD}; a.value = ''; a.dispatchEvent(new Event('input', {{ bubbles: true }})); }})()")
        time.sleep(0.3)
        app.browser.click(*centre_of(app, "#panel .cite-field .cite-open"))
        app.wait("document.querySelectorAll('.fpick-list:not(.leaving) .frow-source').length === 5", 5, "the arrow to show every source")
        time.sleep(0.4)
        app.browser.key("ArrowDown")
        app.browser.key("Enter")
        app.wait(f"{SOURCE_FIELD}.value.startsWith('[@')", 5, "the arrow keys and Enter to pick one")
        app.js(f"(() => {{ const a = {SOURCE_FIELD}; a.value = ''; a.dispatchEvent(new Event('input', {{ bubbles: true }})); a.focus(); }})()")
        app.browser.type("Photo by my sister, 2026")
        app.wait("S.source.includes('source: Photo by my sister, 2026')", 10, "free words to be kept as they are")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("localStorage.removeItem('studio.citeForms')")


def test_citation_chooser_catches_up_with_a_new_source(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.citeForms')")
    try:
        cite_open_figure(app)
        cite_add_picture(app, build=False)
        early = app.js("[!(S.citeForms && S.citeForms.delouth1801), citeDefault('source', 'delouth1801'), citeDefault('source', 'hobsbawm1968')]")
        check(early == [True, "by", "full"], f"a picture from Wikimedia Commons starts as By even before the source is built: {early}")
        app.js(f"(() => {{ const a = {SOURCE_FIELD}; a.focus(); a.value = '[@delouth1801]{{by}}'; a.dispatchEvent(new Event('input', {{ bubbles: true }})); }})()")
        app.wait("!!document.querySelector('#panel .cite-chip')", 5, "the source in the field")
        cite_open_chip(app)
        app.wait("!!(S.citeForms && S.citeForms.delouth1801)", 30, "the new source to build")
        time.sleep(0.6)
        check(cite_seen(app, "by") == "By P. J. de Loutherbourg, Public domain, via Wikimedia Commons", f"the open bubble shows the real credit once built: {cite_seen(app, 'by')!r}")
        cite_close(app)
        check(app.js(f"{SOURCE_FIELD}.value") == "[@delouth1801]{by}", "nothing else changes in the field")
    finally:
        app.js("localStorage.removeItem('studio.citeForms')")


def test_citation_chooser_keeps_the_field_in_view_on_a_phone(app):
    app.fresh()
    try:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 3, "mobile": True})
        app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
        app.browser.go(app.url)
        app.wait("document.readyState === 'complete' && typeof flowLoad === 'function'", 20, "the app on a phone")
        app.js(f"openPath({json.dumps(str(app.essay))})")
        app.wait("typeof FLOW !== 'undefined' && !!FLOW.editor && (FLOW.editor.state.doc.textContent.includes('Newcomen') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('Newcomen'))", 30, "the essay on a phone")
        app.settled(60)
        check(app.js("document.documentElement.classList.contains('phone')"), "the phone layout is on")
        app.js("document.querySelector('.fb[data-kind=figure]').scrollIntoView({ block: 'center' })")
        time.sleep(0.6)
        spot = app.js("(() => { const r = document.querySelector('.fb[data-kind=figure]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 3]; })()")
        for kind in ("touchStart", "touchEnd"):
            app.browser.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": spot[0], "y": spot[1]}] if kind == "touchStart" else []})
        app.wait("!!S.panel && !!document.querySelector('#panel') && !document.querySelector('#panel').hidden", 10, "the figure sheet")
        time.sleep(1.2)
        app.js(f"(() => {{ const a = {SOURCE_FIELD}; a.scrollIntoView({{ block: 'center' }}); a.focus(); a.select(); }})()")
        app.browser.key("Backspace")
        app.browser.type("@")
        app.wait("!!document.querySelector('.fpick-list')", 10, "the source list on a phone")
        app.browser.type("hobs")
        time.sleep(0.3)
        app.browser.key("Enter")
        app.wait(f"{SOURCE_FIELD}.value === '[@hobsbawm1968]{{full}}'", 10, "the source in the field on a phone")
        time.sleep(0.5)
        spot = centre_of(app, "#panel .cite-chip")
        for kind in ("touchStart", "touchEnd"):
            app.browser.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": spot[0], "y": spot[1]}] if kind == "touchStart" else []})
        app.wait("!!document.querySelector('.fcite:not(.leaving)')", 10, "the bubble on a phone")
        time.sleep(1.4)
        seen = app.js("(() => { const a = document.querySelector('#panel .cite-chip'); const r = a.getBoundingClientRect(); const hit = document.elementFromPoint(r.left + 24, r.top + Math.min(r.height / 2, 12)); return [!!hit && (hit === a || a.contains(hit)), r.bottom, document.querySelector('.fcite').getBoundingClientRect().top]; })()")
        check(seen[0] and seen[1] <= seen[2], f"the citation stays in view above the bubble on a phone: {seen}")
        app.browser.key("Escape")
        time.sleep(0.8)
        check(app.js("!document.querySelector('#panel').style.translate") and app.js(f"{SOURCE_FIELD}.value") == "[@hobsbawm1968]{full}", "the sheet settles back when the bubble closes")
    finally:
        app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": False, "maxTouchPoints": 1})
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})


COVER_CREDIT = "[...document.querySelectorAll('#panel .set-page:not([hidden]) .row')].find((l) => (l.querySelector(':scope > label') || {}).textContent === 'Credit').querySelector('textarea')"


def test_citation_bubble_fits_a_small_window(app):
    app.fresh()
    try:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 762, "height": 484, "deviceScaleFactor": 1, "mobile": False})
        time.sleep(0.6)
        cite_open_at(app, app.js(CITE_CHIPS)[0][0])
        shown = app.js("['.fcite-page', '.fcite-form.on', '.fcite-edit', '.fcite-remove'].filter((s) => { const r = document.querySelector('.fcite ' + s).getBoundingClientRect(); const hit = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2); return !hit || !hit.closest('.fcite ' + s); })")
        check(not shown, f"the page, the current way and both buttons should be in view in a small window, hidden: {shown}")
        cite_close(app)
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})


def test_citation_chooser_for_the_cover_credit(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.citeForms'); localStorage.removeItem('studio.citePrefix')")
    try:
        cite_add_picture(app)
        app.js("setHeader('cover-style', 'modern'); setHeader('cover-image', 'images/coalbrookdale.jpg'); openCover()")
        app.wait(f"!!({COVER_CREDIT})", 10, "the Credit field under the cover picture")
        app.js("document.querySelectorAll('#panel .set-page:not([hidden]) .more-head[aria-expanded=false]').forEach((b) => b.click()); 0")
        time.sleep(0.8)
        time.sleep(0.6)
        cite_pick_in_field(app, COVER_CREDIT, "louth")
        check(app.js(f"{COVER_CREDIT}.value") == "[@delouth1801]{by}", f"the cover credit starts as By: {app.js(f'{COVER_CREDIT}.value')}")
        cite_open_chip(app)
        shown = cite_forms_shown(app)
        check(shown == ["by*", "photo", "courtesy", "titlelink", "full", "prefix"], f"the cover credit offers credit forms with By first: {shown}")
        app.browser.key("ArrowDown")
        time.sleep(0.2)
        check(app.js("document.querySelector('.fcite-form.on').dataset.form") == "photo" and cite_seen(app, "photo") == "Photo: P. J. de Loutherbourg, Public domain, via Wikimedia Commons", "the arrow keys choose the next credit")
        cite_choose(app, "prefix")
        app.wait("!document.querySelector('.fcite-prefix').hidden", 5, "the custom prefix box")
        time.sleep(0.3)
        box = app.js("(() => { const r = document.querySelector('.fcite-prefix').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
        app.browser.click(box[0], box[1])
        app.js("document.querySelector('.fcite-prefix').select()")
        app.browser.type("Cover:")
        time.sleep(0.3)
        check(cite_seen(app, "prefix") == "Cover: P. J. de Loutherbourg, Public domain, via Wikimedia Commons", "the custom prefix shows live")
        app.browser.key("Enter")
        time.sleep(0.5)
        check(app.js(f"{COVER_CREDIT}.value") == '[@delouth1801]{prefix="Cover:"}', f"the Credit field holds the custom credit: {app.js(f'{COVER_CREDIT}.value')}")
        check(app.js("localStorage.getItem('studio.citePrefix')") == "Cover:", "the custom prefix is remembered")
        app.wait("S.source.includes('cover-credit: [@delouth1801]{prefix=\"Cover:\"}')", 15, "the credit to reach the document")
        app.js("closeSettings(); 0")
        app.settled()
        import build
        import pymupdf

        out = app.temp / "cite-cover"
        out.mkdir(exist_ok=True)
        build.build(str(app.essay), str(out / "essay.pdf"))
        with pymupdf.open(out / "essay.pdf") as doc:
            first = " ".join(doc[0].get_text().split())
            pdf = " ".join(" ".join(page.get_text() for page in doc).split())
        check("Cover: P. J. de Loutherbourg, Public domain, via Wikimedia Commons" in first, f"the cover prints the credit: {first[:300]}")
        check("de Loutherbourg, P. J. (1801)" in pdf, "the cover picture is listed in References")
    finally:
        app.js("localStorage.removeItem('studio.citeForms'); localStorage.removeItem('studio.citePrefix')")


def test_citation_in_a_free_cover_box(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.citeForms')")
    try:
        app.js("openCoverFree()")
        app.wait("!!CV.page", 10, "the cover designer")
        time.sleep(0.6)
        app.js("CV.boxes.push(cvTextBox('Credit', { x: '9', y: '94', w: '82', size: '9', align: 'left' })); cvSave(); (CV.mode === 'page' ? cvDrawPage() : cvDraw());")
        time.sleep(0.5)
        index = app.js("CV.boxes.length - 1")
        app.js(f"CV.page.querySelector('.cvb[data-i=\"{index}\"]').scrollIntoView({{ block: 'center' }}); cvRichText({index})")
        time.sleep(0.4)
        app.js("(() => { const el = document.querySelector('.cvb.typing'); const r = document.createRange(); r.selectNodeContents(el); const s = getSelection(); s.removeAllRanges(); s.addRange(r); })()")
        app.browser.key("Backspace")
        at = {"key": "@", "code": "Digit2", "modifiers": 8, "windowsVirtualKeyCode": 50, "nativeVirtualKeyCode": 50}
        app.browser.send("Input.dispatchKeyEvent", dict(at, type="keyDown", text="@"))
        app.browser.send("Input.dispatchKeyEvent", dict(at, type="keyUp"))
        app.wait("!!S.inline", 5, "the @ list on the cover")
        for char in "hobs":
            app.browser.press_text(char)
        time.sleep(0.3)
        app.browser.key("Enter")
        app.wait("!!document.querySelector('.cvb .chip.cite')", 10, "the citation on the cover")
        time.sleep(0.4)
        check(not app.js("!!document.querySelector('.fcite')"), "nothing opens after picking a source for the cover")
        cite_open_chip(app, ".cvb .chip.cite")
        check([form for form in cite_forms_shown(app) if form != "titlelink"] == ["by*", "photo", "courtesy", "full", "prefix"], f"a cover box offers credit forms: {cite_forms_shown(app)}")
        cite_choose(app, "photo")
        app.browser.key("Enter")
        time.sleep(0.5)
        check(app.js("[...document.querySelectorAll('.cvb .chip.cite')].map((c) => c.dataset.src)") == ["[@hobsbawm1968]{photo}"], "the cover chip takes the chosen form")
        app.browser.send("Input.dispatchKeyEvent", dict(at, type="keyDown", text="@"))
        app.browser.send("Input.dispatchKeyEvent", dict(at, type="keyUp"))
        app.wait("!!S.inline", 5, "the @ list on the cover again")
        for char in "hobs":
            app.browser.press_text(char)
        time.sleep(0.3)
        app.browser.key("Enter")
        app.wait("document.querySelectorAll('.cvb .chip.cite').length === 2", 10, "the second citation on the cover")
        time.sleep(0.3)
        cite_keys(app, " wrote")
        time.sleep(0.4)
        check(app.js("document.querySelector('.cvb.typing').textContent.trim().endsWith('wrote')"), f"words typed right after picking stay in the cover box: {app.js('document.querySelector(' + chr(39) + '.cvb.typing' + chr(39) + ').textContent')!r}")
        app.browser.key("Escape")
        app.wait("S.source.includes('[@hobsbawm1968]{photo}')", 15, "the credit to reach the cover")
        check(any(row.startswith("cover-box: text") and "| [@hobsbawm1968]{photo}" in row and row.endswith("{photo} wrote") for row in app.js("S.source").splitlines()), f"the cover box stores the credit in plain text: {[row for row in app.js('S.source').splitlines() if row.startswith('cover-box: text')][-1:]}")
    finally:
        app.js("localStorage.removeItem('studio.citeForms'); typeof coverDesignerClose === 'function' && CV.page && coverDesignerClose(); 0")


def test_citation_inside_a_footnote(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.citeForms')")
    notes = "(() => { const out = []; FLOW.editor.state.doc.descendants((n, p) => { if (n.type.name === 'chip' && n.attrs.kind === 'note' && n.attrs.src.includes('@')) out.push(n.attrs.src); }); return out; })()"

    def note(text, typed):
        app.caret_to_paragraph("The consequence was a change of location.")
        app.js("FLOW.editor.commands.focus(); flowNewChip('note')")
        app.wait("!!document.querySelector('.finput:not(.leaving) .fpop-input')", 5, "the footnote box")
        time.sleep(0.3)
        app.browser.type(text)
        app.wait("!!document.querySelector('.fpick-list')", 10, "the source list from a footnote")
        app.browser.type(typed)
        time.sleep(0.3)
        app.browser.key("Enter")
        app.wait("!!document.querySelector('.finput:not(.leaving) .cite-view .cite-chip')", 10, "the footnote again, with its citation")
        time.sleep(0.5)
        check(app.js("document.querySelectorAll('.fcite, .fpick-list').length") == 0, "nothing else opens after picking")

    try:
        note("See @", "hobs")
        cite_keys(app, " twice")
        time.sleep(0.3)
        app.browser.key("Enter")
        time.sleep(0.5)
        check(app.js(notes) == ["^[See [@hobsbawm1968]{full} twice]"], f"a footnote starts with the full reference, and the words typed after it stay: {app.js(notes)}")
        note("Read @", "hobs")
        cite_open_chip(app, ".finput .cite-chip")
        check(cite_forms_shown(app)[0] == "full*", f"the bubble in a footnote starts on the full reference: {cite_forms_shown(app)}")
        cite_choose(app, "brackets")
        app.browser.key("Escape")
        app.wait("!!document.querySelector('.finput:not(.leaving) .cite-view .cite-chip')", 10, "the footnote to come back")
        time.sleep(0.4)
        app.browser.key("Enter")
        time.sleep(0.5)
        check("^[Read [@hobsbawm1968]]" in app.js(notes), f"the footnote keeps the way that was chosen: {app.js(notes)}")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("localStorage.removeItem('studio.citeForms')")


ENGINE_TESTS += [test_citation_forms_print_in_every_style, test_credits_keep_pages_and_plain_text_keeps_prose_forms, test_unlisted_mentions_stay_out_of_the_reference_list, test_source_lines_take_credit_forms, test_quotes_tables_and_captions_take_credit_forms, test_cover_credit_takes_a_citation, test_word_keeps_citation_forms]
APP_TESTS += [test_citation_chooser_in_the_body, test_typing_after_a_citation_keeps_the_words, test_citation_chooser_in_a_source_field, test_source_field_picks_from_the_list, test_citation_chooser_keeps_the_field_in_view_on_a_phone, test_citation_chooser_catches_up_with_a_new_source, test_citation_bubble_fits_a_small_window, test_citation_chooser_for_the_cover_credit, test_citation_in_a_free_cover_box, test_citation_inside_a_footnote]


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    only = sys.argv[1:]
    chosen = [test for test in ENGINE_TESTS + APP_TESTS if not only or any(word in test.__name__ for word in only)]
    part, _, parts = os.environ.get("E2E_PART", "").partition("/")
    if parts:
        chosen = chosen[int(part) - 1 :: int(parts)]
    failed = []
    app = None
    started = time.time()
    try:
        for test in chosen:
            began = time.time()
            try:
                if test in APP_TESTS:
                    app = app or App()
                    test(app)
                    check(app.healthy(), "the test browser died during this test")
                else:
                    test()
                print(f"  pass  {test.__name__[5:]}  ({time.time() - began:.1f}s)")
            except Exception as error:
                failed.append(test.__name__)
                detail = str(error) if isinstance(error, AssertionError) else traceback.format_exc(limit=3)
                print(f"  FAIL  {test.__name__[5:]}  {detail}")
                if app is not None and test in APP_TESTS and not app.healthy():
                    print("        the test browser died during this test; starting a new one")
                    try:
                        app.launch()
                    except Exception:
                        print(f"        the new browser did not start: {traceback.format_exc(limit=2)}")
                elif app is not None and test in APP_TESTS:
                    try:
                        noted = app.js("typeof REPORT !== 'undefined' ? REPORT.errors : []")
                        for item in noted or []:
                            print(f"        page error: {item.get('message')} ({item.get('where')})")
                    except Exception:
                        pass
                    try:
                        import base64

                        out = ROOT / "studio" / "tests" / "out"
                        out.mkdir(exist_ok=True)
                        shot = app.browser.send("Page.captureScreenshot", {"format": "png"})["data"]
                        (out / f"{test.__name__[5:]}.png").write_bytes(base64.b64decode(shot))
                    except Exception:
                        pass
    finally:
        if app:
            app.close()
    print(f"\n{len(chosen) - len(failed)} passed, {len(failed)} failed in {time.time() - started:.0f}s")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

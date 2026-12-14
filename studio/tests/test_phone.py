import io
import sys
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageChops
from playwright.sync_api import Error, sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import ESSAY_NAME, FIXTURE, VERSION, check
from test_touch_targets import REACH, SMALL, Desk, Pad

PHONES = [("iPhone 15", "webkit"), ("iPhone SE", "webkit"), ("iPhone 15 Pro Max", "webkit"), ("Pixel 7", "chromium"), ("Galaxy S9+", "chromium")]

WIDE = """(() => {
  const W = innerWidth;
  const out = [];
  const clipped = (el, r) => {
    for (let node = el.parentElement; node && node !== document.body; node = node.parentElement) {
      const style = getComputedStyle(node);
      if (/(auto|scroll|hidden|clip)/.test(style.overflowX)) {
        const box = node.getBoundingClientRect();
        if (box.left >= -1 && box.right <= W + 1) return true;
      }
    }
    return false;
  };
  for (const el of document.body.querySelectorAll('*')) {
    if (el.closest('[hidden], script, style, svg')) continue;
    const r = el.getBoundingClientRect();
    if (!r.width || !r.height || (r.left >= -1 && r.right <= W + 1)) continue;
    const style = getComputedStyle(el);
    if (style.visibility === 'hidden' || Number(style.opacity) === 0 || style.position === 'fixed' && r.right < 0) continue;
    if (clipped(el, r)) continue;
    out.push(`${el.tagName.toLowerCase()}${el.id ? '#' + el.id : ''}.${String(el.className.baseVal ?? el.className).split(' ')[0]} ${Math.round(r.left)}..${Math.round(r.right)}`);
  }
  const root = document.scrollingElement;
  if (root.scrollWidth > W + 1) out.push(`page scrolls sideways: ${root.scrollWidth} > ${W}`);
  const scroll = document.getElementById('scroll');
  if (scroll && scroll.getClientRects().length && S.zoom === 'fit' && scroll.scrollWidth > scroll.clientWidth + 1) out.push(`document scrolls sideways: ${scroll.scrollWidth} > ${scroll.clientWidth}`);
  return out.slice(0, 8);
})()"""

SHEET = """(css) => {
  const node = [...document.querySelectorAll(css)].find((el) => !el.hidden && !el.classList.contains('leaving') && el.getClientRects().length);
  if (!node) return null;
  const r = node.getBoundingClientRect();
  return { top: r.top, bottom: r.bottom, left: r.left, right: r.right, h: innerHeight, w: innerWidth, scrim: document.getElementById('phoneScrim').classList.contains('on') };
}"""

SWIPE = """([css, distance]) => {
  const node = [...document.querySelectorAll(css)].find((el) => !el.hidden && !el.classList.contains('leaving') && el.getClientRects().length);
  const r = node.getBoundingClientRect();
  const x = r.left + r.width / 2;
  const y = r.top + 10;
  const fire = (type, dy) => {
    const event = new Event(type, { bubbles: true, cancelable: true });
    const spot = { clientX: x, clientY: y + dy, identifier: 1, target: node };
    Object.defineProperty(event, 'touches', { value: type === 'touchend' ? [] : [spot] });
    Object.defineProperty(event, 'changedTouches', { value: [spot] });
    node.dispatchEvent(event);
  };
  fire('touchstart', 0);
  const steps = 8;
  for (let i = 1; i <= steps; i += 1) fire('touchmove', (distance * i) / steps);
  fire('touchend', distance);
}"""

READ = """(() => {
  const p = [...document.querySelectorAll('.flow-doc > p')].find((n) => n.textContent.length > 80);
  const r = p.getBoundingClientRect();
  const scroll = document.getElementById('scroll');
  const paged = [...document.querySelectorAll('#flow .flow-front, #flow .flow-marks, #flow .pg-gap')].some((el) => el.getClientRects().length);
  return { font: parseFloat(getComputedStyle(p).fontSize), left: r.left, right: r.right, w: innerWidth, zoom: flowZoom(), sideways: scroll.scrollWidth - scroll.clientWidth, paged };
})()"""

TEXT = "() => parseFloat(getComputedStyle([...document.querySelectorAll('.flow-doc > p')].find((n) => n.textContent.length > 80)).fontSize)"

BAR = """(() => {
  const bar = document.getElementById('fbar');
  const r = bar.getBoundingClientRect();
  const shown = (id) => { const el = document.getElementById(id); return Boolean(el && el.getClientRects().length && getComputedStyle(el).display !== 'none'); };
  return { bottom: r.bottom, left: r.left, right: r.right, h: innerHeight, w: innerWidth, kb: UI.kb, shown: getComputedStyle(bar).display !== 'none' && r.height > 0, scrolls: bar.scrollWidth > bar.clientWidth, row: shown('dock') || shown('statusPill') };
})()"""


class Phone(Pad):
    def __init__(self, desk, play, browser, device):
        self.desk = desk
        self.device = device
        self.context = browser.new_context(**dict(play.devices[device], has_touch=True))
        self.page = self.context.new_page()
        self.short = []
        self.wide = []

    def measure(self, state):
        self.page.wait_for_function("() => !document.getAnimations().some((anim) => anim.playState === 'running' && Number.isFinite(anim.effect.getComputedTiming().endTime))", timeout=8000)
        found = self.js(SMALL, REACH)
        if found:
            time.sleep(1)
            found = self.js(SMALL, REACH)
        self.short += [f"{self.device} / {state}: {item}" for item in found]
        self.wide += [f"{self.device} / {state}: {item}" for item in self.js(WIDE)]

    def blur(self):
        self.js("() => { const el = document.activeElement; if (el && el.blur) el.blur(); }")
        time.sleep(0.6)

    def settle(self, css, gone=False, calm=True):
        self.page.wait_for_function(
            "([css, gone, calm]) => { const all = [...document.querySelectorAll(css)].filter((el) => !el.hidden && el.getClientRects().length); if (gone) return !all.length && !(calm && document.getElementById('phoneScrim').classList.contains('on')); const node = all.find((el) => !el.classList.contains('leaving')); return Boolean(node) && !node.getAnimations().some((anim) => anim.playState === 'running' && Number.isFinite(anim.effect.getComputedTiming().endTime)); }",
            arg=[css, gone, calm],
            timeout=6000,
        )
        time.sleep(0.5)

    def sheet_at_bottom(self, css, state):
        box = self.js(SHEET, css)
        check(box, f"{self.device}: {state} did not open")
        check(abs(box["bottom"] - box["h"]) <= 2 and box["left"] <= 1 and box["right"] >= box["w"] - 1, f"{self.device}: {state} is not a bottom sheet: {box}")
        return box


def caret_end(pad):
    pad.js(
        "() => { const doc = FLOW.editor.state.doc; let at = 0; doc.descendants((node, pos) => { if (node.type.name === 'paragraph' && node.textContent.length > 40 && !at) at = pos + node.nodeSize - 1; }); FLOW.editor.chain().focus(null, { scrollIntoView: true }).setTextSelection(at).run(); }"
    )
    time.sleep(0.8)


def pinch(pad):
    pad.js("() => document.querySelector('#scroll').scrollTo(0, 0)")
    time.sleep(1)
    start = pad.js(f"() => [({TEXT})(), innerWidth / 2, innerHeight / 2]")
    cdp = pad.context.new_cdp_session(pad.page)
    x, y = start[1], start[2]
    cdp.send("Input.dispatchTouchEvent", {"type": "touchStart", "touchPoints": [{"x": x - 30, "y": y, "id": 1}, {"x": x + 30, "y": y, "id": 2}]})
    for step in range(1, 11):
        cdp.send("Input.dispatchTouchEvent", {"type": "touchMove", "touchPoints": [{"x": x - 30 - step * 6, "y": y, "id": 1}, {"x": x + 30 + step * 6, "y": y, "id": 2}]})
        time.sleep(0.03)
    cdp.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})
    time.sleep(1.2)
    after = pad.js(f"() => [({TEXT})(), visualViewport.scale, flowZoom(), localStorage.getItem('studio.phone-text')]")
    check(after[0] > start[0] * 1.2 and abs(after[1] - 1) < 0.01 and after[2] == 1 and after[3], f"{pad.device}: pinching Write did not grow the text: {start[0]} -> {after}")
    pad.js("() => { localStorage.removeItem('studio.phone-text'); PHONE.text = 0; document.documentElement.style.setProperty('--phone-text', `${phoneTextSize()}px`); }")
    time.sleep(0.6)


def run_phone(desk, play, browser, device):
    pad = Phone(desk, play, browser, device)
    try:
        pad.start()
        check(pad.js("() => document.documentElement.classList.contains('phone')"), f"{device}: the phone layout did not switch on")
        pad.blur()
        title = pad.js("() => { const r = document.querySelector('#bar').getBoundingClientRect(); const t = document.querySelector('#title').getBoundingClientRect(); return { bar: r.height, title: t.width, right: t.right, w: innerWidth }; }")
        check(title["bar"] <= 64 and title["title"] > 120 and title["right"] <= title["w"], f"{device}: the top bar is not compact: {title}")
        row = pad.js(BAR)
        check(row["row"] and not row["shown"], f"{device}: the Write, Preview and status row should show while reading: {row}")
        pad.measure("reading")
        read = pad.js(READ)
        check(16 <= read["font"] <= 20 and read["zoom"] == 1, f"{device}: Write is not a readable reflow: {read}")
        check(read["left"] >= 12 and read["right"] <= read["w"] - 12 and read["sideways"] <= 1 and not read["paged"], f"{device}: the Write column does not fit the screen: {read}")

        pad.js("() => document.querySelector('#dock .view-opt[data-view=preview]').click()")
        pad.page.wait_for_function("() => !FLOW.on && document.querySelector('#pages .page')", timeout=15000)
        time.sleep(1.5)
        view = pad.js("() => { const r = document.querySelector('#pages .page').getBoundingClientRect(); return { left: r.left, right: r.right, w: innerWidth, flow: document.documentElement.classList.contains('flow-mode') }; }")
        check(not view["flow"] and view["left"] >= -1 and view["right"] <= view["w"] + 1 and view["right"] - view["left"] > view["w"] * 0.8, f"{device}: Preview does not show the whole page: {view}")
        pad.measure("preview")
        pad.js("() => document.querySelector('#dock .view-opt[data-view=write]').click()")
        pad.page.wait_for_function("() => FLOW.on", timeout=15000)
        time.sleep(1.5)
        pad.blur()
        check(pad.js(READ)["zoom"] == 1, f"{device}: Write did not come back as a reflow")

        pad.tap_on("#phoneMore")
        pad.settle("#phoneSheet")
        box = pad.sheet_at_bottom("#phoneSheet", "the more sheet")
        check(box["scrim"], f"{device}: the more sheet has no scrim")
        pad.measure("more sheet")
        pad.tap(box["w"] / 2, 30)
        pad.settle("#phoneSheet", gone=True)
        pad.tap_on("#phoneMore")
        pad.settle("#phoneSheet")
        pad.js(SWIPE, ["#phoneSheet", 20])
        time.sleep(0.6)
        check(pad.js(SHEET, "#phoneSheet"), f"{device}: a short pull closed the more sheet")
        pad.js(SWIPE, ["#phoneSheet", 260])
        pad.settle("#phoneSheet", gone=True)

        for label, css in [("Check", "#checkSheet"), ("Document tabs", "#outline"), ("Export as", "body > .menu"), ("Design", "body > .fmenu"), ("Help", "#helpSheet > .keys-card")]:
            pad.tap_on("#phoneMore")
            pad.settle("#phoneSheet")
            spot = pad.js(
                "(label) => { const row = [...document.querySelectorAll('#phoneSheet .ps-row')].find((el) => el.textContent.trim() === label); row.scrollIntoView({ block: 'nearest' }); const r = row.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, innerHeight]; }",
                label,
            )
            time.sleep(0.4)
            check(spot[1] < spot[2], f"{device}: {label} is out of reach in the more sheet")
            pad.tap(spot[0], spot[1])
            try:
                pad.settle(css)
            except Error:
                check(False, f"{device}: {label} did not open from the more sheet")
            pad.sheet_at_bottom(css, label)
            pad.measure(label)
            pad.js(SWIPE, [css, 300])
            pad.settle(css, gone=True)

        pad.js("() => openSettings('page')")
        pad.settle("#panel")
        pad.sheet_at_bottom("#panel", "Settings")
        pad.measure("settings")
        pad.js(SWIPE, ["#panel", 300])
        pad.settle("#panel", gone=True)

        caret_end(pad)
        typing = pad.js(BAR)
        check(typing["shown"] and abs(typing["bottom"] - typing["h"]) <= 2 and not typing["row"], f"{device}: the format bar is not at the bottom while typing: {typing}")
        check(typing["left"] <= 1 and typing["right"] >= typing["w"] - 1, f"{device}: the format bar does not span the screen: {typing}")
        pad.measure("typing")
        pad.page.keyboard.type(" Phone words")
        time.sleep(0.8)
        check(pad.js("() => FLOW.editor.getText().includes('Phone words')"), f"{device}: typing did not reach the document")

        pad.js("() => { document.documentElement.style.setProperty('--kb', '300px'); document.documentElement.classList.add('kb-up'); UI.kb = 300; }")
        time.sleep(0.8)
        up = pad.js(BAR)
        check(up["shown"] and abs(up["bottom"] - (up["h"] - 300)) <= 2 and not up["row"], f"{device}: the format bar does not sit on the keyboard: {up}")
        pad.measure("keyboard up")
        pad.js("() => { document.documentElement.style.removeProperty('--kb'); document.documentElement.classList.remove('kb-up'); UI.kb = 0; }")
        time.sleep(0.6)

        caret_end(pad)
        pad.tap_on("#fbar .phone-block")
        pad.settle("body > .fmenu")
        pad.sheet_at_bottom("body > .fmenu", "the block menu")
        rows = pad.js("() => [...document.querySelectorAll('body > .fmenu .frow')].map((el) => el.textContent.trim())")
        check("Move up" in rows and "Delete" in rows and "Heading" in rows, f"{device}: the block menu is missing actions: {rows}")
        pad.measure("block menu")
        pad.js(SWIPE, ["body > .fmenu", 300])
        pad.settle("body > .fmenu", gone=True)

        caret_end(pad)
        pad.js("() => flowNoteAdd()")
        pad.settle("#flow .note-card.on")
        pad.sheet_at_bottom("#flow .note-card.on", "the comment")
        check(not pad.js(BAR)["row"], f"{device}: the Write row shows over the comment")
        pad.measure("comment")
        pad.js(SWIPE, ["#flow .note-card.on", 300])
        pad.page.wait_for_function("() => !FLOW.noteOn && !document.querySelector('#flow .note-card.on')", timeout=6000)
        time.sleep(0.6)

        caret_end(pad)
        before = pad.js("() => FLOW.editor.state.doc.childCount")
        add = pad.js("() => { const r = document.querySelector('#fbar .fpick.addmenu').getBoundingClientRect(); return { left: r.left, right: r.right, w: innerWidth }; }")
        check(add["left"] >= 0 and add["right"] <= add["w"], f"{device}: Insert is not in view on the format bar: {add}")
        pad.tap_on("#fbar .fpick.addmenu")
        pad.settle("#palette")
        pad.sheet_at_bottom("#palette", "Insert")
        pad.measure("insert")
        spot = pad.js(
            "() => { const card = [...document.querySelectorAll('#palette .iv-card')].find((el) => el.title === 'Table' && el.getClientRects().length && !el.closest('[hidden]')); card.scrollIntoView({ block: 'center' }); const r = card.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }"
        )
        time.sleep(0.6)
        pad.tap(*spot, wait=1.5)
        after = pad.js("() => FLOW.editor.state.doc.childCount")
        check(after > before, f"{device}: inserting a block did not add it ({before} -> {after}, palette open: {bool(pad.js(SHEET, '#palette'))})")
        pad.settle("#palette", gone=True, calm=False)
        if pad.js(SHEET, "#panel"):
            pad.js(SWIPE, ["#panel", 300])
            pad.settle("#panel", gone=True)

        pad.blur()
        if "Pixel" in device or "Galaxy" in device:
            pinch(pad)
        pad.js("() => document.querySelector('#homeBtn').click()")
        time.sleep(2.5)
        pad.js("() => { S.showAll = true; showStart(S.startState); }")
        time.sleep(1.5)
        pad.measure("home")
        return pad.short, pad.wide
    finally:
        pad.context.close()


def test_phone_layout_fits_and_works(desk):
    short, wide = [], []
    with sync_playwright() as play:
        engines = {"webkit": play.webkit.launch(), "chromium": play.chromium.launch(channel="msedge")}
        try:
            for device, engine in PHONES:
                started = time.time()
                found = run_phone(desk, play, engines[engine], device)
                short += found[0]
                wide += found[1]
                print(f"        {device}  ({time.time() - started:.1f}s)", flush=True)
        finally:
            for browser in engines.values():
                browser.close()
    check(not wide, f"{len(wide)} elements past the screen edge:\n        " + "\n        ".join(wide))
    check(not short, f"{len(short)} controls under 44x44:\n        " + "\n        ".join(short))


def strip_phone(route):
    response = route.fetch()
    body = response.text().replace('<link rel="stylesheet" href="phone.css">', "").replace('<script src="phone.js"></script>', "")
    route.fulfill(response=response, body=body)


def stable(page, **options):
    last = None
    for _ in range(8):
        shot = page.screenshot(animations="disabled", caret="hide", **options)
        if shot == last:
            break
        last = shot
        time.sleep(0.7)
    return Image.open(io.BytesIO(shot)).convert("RGB")


def snap(desk, play, browser, spec, bare):
    context = browser.new_context(**spec)
    if bare:
        context.route(desk.url, strip_phone)
    page = context.new_page()
    try:
        pad = Pad.__new__(Pad)
        pad.desk, pad.device, pad.context, pad.page, pad.short = desk, "same", context, page, []
        pad.start()
        page.evaluate("() => { const el = document.activeElement; if (el && el.blur) el.blur(); document.querySelector('#scroll').scrollTo(0, 0); }")
        time.sleep(1.5)
        phone = page.evaluate("() => Boolean(document.querySelector('link[href=\\'phone.css\\']'))")
        check(phone != bare, "the before shot still loads the phone files")
        page.add_style_tag(content="#statusPill { visibility: hidden !important; }")
        shots = [stable(page)]
        page.evaluate("() => document.querySelector('#homeBtn').click()")
        time.sleep(2.5)
        shots.append(stable(page))
        return shots
    finally:
        context.close()


def outside(a, b, noise):
    raw = ImageChops.difference(a, b).convert("L")
    if noise:
        left, top, right, bottom = noise
        raw.paste(0, (max(0, left - 8), max(0, top - 8), right + 8, bottom + 8))
    sharp = raw.point(lambda value: 255 if value > 40 else 0)
    if sharp.histogram()[255] > 24:
        return sharp.getbbox()
    tint = raw.point(lambda value: 255 if value > 6 else 0)
    return tint.getbbox() if tint.histogram()[255] > a.width * a.height // 200 else None


def test_desktop_and_tablet_are_pixel_unchanged(shared):
    desk = Desk()
    try:
        changed = pixel_changes(desk)
    finally:
        desk.close()
    check(not changed, "\n        " + "\n        ".join(changed))


def pixel_changes(desk):
    changed = []
    with sync_playwright() as play:
        for name, engine, spec in [
            ("desktop 1280", "chromium", {"viewport": {"width": 1280, "height": 800}}),
            ("iPad Pro 11", "webkit", dict(play.devices["iPad Pro 11"], has_touch=True)),
        ]:
            browser = play.chromium.launch(channel="msedge") if engine == "chromium" else play.webkit.launch()
            try:
                before = snap(desk, play, browser, spec, True)
                again = snap(desk, play, browser, spec, True)
                after = snap(desk, play, browser, spec, False)
            finally:
                browser.close()
            for state, a, b, c in zip(("editor", "home"), before, again, after):
                noise = ImageChops.difference(a, b).getbbox()
                box = outside(a, c, noise)
                print(f"        {name} {state}: changed {box}, live regions {noise}", flush=True)
                if box:
                    keep = Path(tempfile.gettempdir()) / f"manicule-phone-{name.replace(' ', '-')}-{state}"
                    a.save(f"{keep}-before.png")
                    c.save(f"{keep}-after.png")
                    changed.append(f"{name} {state}: pixels differ in {box} (live regions {noise}), saved {keep}-before.png and -after.png")
    return changed


def main():
    desk = Desk()
    failed = 0
    try:
        for test in (test_phone_layout_fits_and_works, test_desktop_and_tablet_are_pixel_unchanged):
            started = time.time()
            try:
                test(desk)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except AssertionError as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        desk.close()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

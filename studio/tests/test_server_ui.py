import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check

LOSE = """(() => {
  if (!window.__fetch) window.__fetch = window.fetch;
  window.fetch = (url, options) => (String(url).includes(%s) ? Promise.reject(new TypeError('Failed to fetch')) : window.__fetch(url, options));
  return 0;
})()"""
FIND = "(() => { if (window.__fetch) { window.fetch = window.__fetch; window.__fetch = null; } return 0; })()"


def test_tooltips_skip_echoes_and_leave_on_pointerdown(app):
    app.fresh()
    app.js(
        "(() => { const make = (text, tip) => { const b = document.createElement('button'); b.className = 'tip-probe pill small'; b.textContent = text; b.title = tip; Object.assign(b.style, { position: 'fixed', left: '300px', top: `${text === 'Same' ? 300 : 360}px`, zIndex: 99999 }); document.body.append(b); return b; }; make('Same', 'Same'); make('Other', 'Something else'); return 0; })()"
    )
    try:
        app.js("document.querySelector('.tip-probe').dispatchEvent(new MouseEvent('mouseover', { bubbles: true })); 0")
        time.sleep(0.7)
        check(app.js("document.getElementById('tip').hidden || document.getElementById('tip').classList.contains('leaving')"), "a tooltip that only repeats the visible label should not show")
        app.js("document.querySelectorAll('.tip-probe')[1].dispatchEvent(new MouseEvent('mouseover', { bubbles: true })); 0")
        app.wait("!document.getElementById('tip').hidden && !document.getElementById('tip').classList.contains('leaving')", 3, "a real tooltip")
        app.js("document.body.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true })); 0")
        check(
            app.js("document.getElementById('tip').hidden || document.getElementById('tip').classList.contains('leaving')"),
            "a pointerdown should send the tooltip away even when mousedown never fires",
        )
    finally:
        app.js("document.querySelectorAll('.tip-probe').forEach((node) => node.remove()); 0")


TIP = "(() => { const t = document.getElementById('tip'); return t && !t.hidden && !t.classList.contains('leaving') ? t.textContent : ''; })()"
SPOT = "(() => { const node = document.getElementById('export'); const r = node.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, node.innerText.trim(), node.dataset.tip || node.title]; })()"


def size(app, width, height=760):
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})


def hover(app, x, y):
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})


def test_tooltips_name_buttons_whose_label_is_hidden(app):
    app.fresh()
    seen = {}
    try:
        for width in (1280, 820):
            size(app, width)
            time.sleep(0.8)
            x, y, label, tip = app.js(SPOT)
            hover(app, 3, 757)
            time.sleep(1.7)
            hover(app, x, y)
            time.sleep(1.1)
            seen[width] = {"label": label, "tip": tip, "shown": app.js(TIP), "name": app.js("document.getElementById('export').getAttribute('aria-label')")}
    finally:
        size(app, 1280)
        hover(app, 3, 757)
    check(seen[820]["label"] == "", f"the Export label should be hidden in a narrow window: {seen}")
    check(seen[820]["tip"] == "Export (Ctrl+E)" and seen[820]["shown"].replace(" ", "").startswith("Export"), f"an icon-only button must keep its tooltip: {seen}")
    check(seen[820]["name"] == "Export", f"an icon-only button must keep its spoken name: {seen}")
    check(seen[1280]["label"].lower() != seen[1280]["tip"].lower() or not seen[1280]["shown"], f"a visible label should not be repeated by a tooltip: {seen}")


def test_saving_survives_a_document_deleted_outside_the_app(app):
    app.fresh()
    app.essay.unlink()
    app.js("window.__synced = false; fvSynced().then(() => { window.__synced = true; }); 0")
    app.wait("window.__synced === true", 15, "the files to sync")
    app.js("(async () => { S.source += '\\n\\nWritten after the file was deleted.'; await saveNow(); return 0; })()")
    check(app.essay.is_file() and "Written after the file was deleted." in app.essay.read_text(encoding="utf-8"), "writing after the file was deleted outside the app must still reach the disk")
    check(app.js("savedSource === S.source && !S.saveFailed"), "a save that reached the disk should be marked as saved")


def test_open_does_not_claim_to_be_saving(app):
    app.fresh()
    seen = app.js(
        f"api('/api/open', {{ path: {json.dumps(str(app.essay))} }}).then((state) => {{ load(state); const pill = document.getElementById('statusPill'); return [document.getElementById('status').textContent, pill ? pill.textContent : '']; }})"
    )
    check(not any("Saving" in text for text in seen), f"opening a document should not say it is saving: {seen}")
    app.settled(60)


def test_failed_saves_name_the_cause_and_retry(app):
    app.fresh()
    try:
        app.js(LOSE % json.dumps("/api/save"))
        app.js("savedSource = null; S.saveFailed = false; saveNow()")
        said = app.js("document.getElementById('toast').textContent")
        check("Connection lost" in said, f"a lost connection should say so: {said!r}")
        check(app.js("Boolean(S.saveRetry) && S.saveFailed === true"), "a failed save should try again on its own")
        app.js("S.stalls = 2; redrawSoon(); clearTimeout(S.stallTimer); S.stalls = 0; 0")
        said = app.js("document.getElementById('toast').textContent")
        check("Your writing is saved" not in said, f"a stalled redraw must not promise a save that failed: {said!r}")
        app.js(FIND)
        app.wait("S.saveFailed === false && savedSource === S.source", 8, "the automatic retry to save")
    finally:
        app.js(FIND)


def test_home_stays_put_when_the_server_is_gone(app):
    app.fresh()
    try:
        app.js(LOSE % json.dumps("/api/close"))
        app.js("goHome()")
        check(app.js("Boolean(S.name) && S.pages.length > 0 && Boolean(S.source) && !document.documentElement.classList.contains('home')"), "a lost connection should not leave an empty desk")
        said = app.js("document.getElementById('toast').textContent")
        check(said == "Could not reach home. Try again.", f"going home without a server should say so: {said!r}")
    finally:
        app.js(FIND)


def test_help_view_insert_lands_like_the_palette(app):
    app.fresh()
    app.js(
        "window.__picked = null; window.__pick = insertPalettePick; insertPalettePick = (card, from) => { window.__picked = [card.template.id, Boolean(from && from.classList.contains('help-view-sample'))]; return window.__pick(card, from); }; 0"
    )
    try:
        app.js("openHelpView(TEMPLATES.find((t) => t.id === 'table'), 'What', 'How'); 0")
        app.wait("!!document.querySelector('.help-view .help-actions .pill.solid')", 3, "the help view")
        app.js("document.querySelector('.help-view .help-actions .pill.solid').click(); 0")
        check(app.js("JSON.stringify(window.__picked)") == '["table",true]', f"Insert in the help view should land through the Insert motion: {app.js('JSON.stringify(window.__picked)')}")
    finally:
        app.js("if (window.__pick) insertPalettePick = window.__pick; 0")


def test_page_zoom_leaves_room_for_the_write_toolbar(app):
    app.fresh()
    seen = app.js(
        "(() => { const page = S.pages[0]; return { write: document.documentElement.classList.contains('flow-mode'), fits: pageScale() * page.h <= document.getElementById('scroll').clientHeight - 140 + 0.5 }; })()"
    )
    check(not seen["write"] or seen["fits"], f"a whole page in Write should clear the floating toolbar: {seen}")


TESTS = [
    test_tooltips_skip_echoes_and_leave_on_pointerdown,
    test_tooltips_name_buttons_whose_label_is_hidden,
    test_saving_survives_a_document_deleted_outside_the_app,
    test_open_does_not_claim_to_be_saving,
    test_failed_saves_name_the_cause_and_retry,
    test_home_stays_put_when_the_server_is_gone,
    test_help_view_insert_lands_like_the_palette,
    test_page_zoom_leaves_room_for_the_write_toolbar,
]


def main():
    words = sys.argv[1:]
    app = App()
    failed = ran = 0
    try:
        for test in TESTS:
            if words and not any(word in test.__name__ for word in words):
                continue
            ran += 1
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{ran - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

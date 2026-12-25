import base64
import io
import json
import re
import sys
import time
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from e2e import App, check  # noqa: E402

STUDIO = HERE.parent
SHEETS = ("think.css", "proof.css", "playback.css", "history.css", "modes.css", "sectionpill.css")


def enter(app, mode):
    app.js(f"modeSet('{mode}'); 0")
    app.wait(f"modeNow() === '{mode}' && !MODE.pending", 20, f"the {mode} mode")
    time.sleep(0.6)


def open_history(app):
    app.js("openHistory(); 0")
    app.wait("!!HIST.root && !!document.querySelector('#history .hv-row')", 10, "version history")
    time.sleep(0.4)


def written(app):
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" Mills could now follow the coal.")
    app.wait("!PR.dirty && !PR.idle", 15, "the typing to be sent")


def test_mode_sheets_keep_yellow_for_the_primary_action(app):
    found = []
    for name in SHEETS:
        for number, line in enumerate((STUDIO / name).read_text(encoding="utf-8").splitlines(), 1):
            if "var(--cta)" in line:
                found.append(f"{name}:{number}: {line.strip()}")
    check(not found, f"yellow is only for the primary action, not marks inside a mode: {found}")


def test_escape_in_history_keeps_the_mode(app):
    app.fresh()
    try:
        for mode in ("proof", "think"):
            enter(app, mode)
            open_history(app)
            app.browser.key("Escape")
            time.sleep(0.6)
            state = app.js("({ now: modeNow(), history: !!HIST.root })")
            check(not state["history"], f"Escape should close version history over {mode}: {state}")
            check(state["now"] == mode, f"Escape in version history must not also leave {mode}: {state}")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("closeHistory(); modeSet('write'); 0")
        time.sleep(0.6)


def test_keys_in_history_never_reach_the_board(app):
    app.fresh()
    try:
        enter(app, "think")
        before = app.js("THINK.board.nodes.length")
        app.js("thinkPick(thinkPlacedNodes().filter((n) => n.kind !== 'thesis').map((n) => n.id).slice(0, 1)); 0")
        check(app.js("thinkPickedIds().length") == 1, "a card should be picked before the test")
        open_history(app)
        app.browser.key("Delete")
        app.browser.key("Backspace")
        time.sleep(0.4)
        check(app.js("THINK.board.nodes.length") == before, "Delete in version history must not delete cards on the board behind it")
        app.browser.key("Escape")
        time.sleep(0.5)
    finally:
        app.js("closeHistory(); modeSet('write'); 0")
        time.sleep(0.6)


def test_picking_a_mode_leaves_version_history(app):
    app.fresh()
    try:
        for mode in ("think", "write", "proof"):
            app.js("modeSet('write'); 0")
            time.sleep(0.8)
            open_history(app)
            spot = app.js(f"(() => {{ const r = document.querySelector('#modeSwitch [data-mode={mode}]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
            app.browser.click(*spot)
            app.wait(f"modeNow() === '{mode}' && !MODE.pending", 15, f"the {mode} mode")
            time.sleep(0.5)
            check(app.js("!HIST.root && !document.querySelector('#history:not(.leaving)')"), f"picking {mode} in the mode switch should close version history, not leave it covering the mode")
    finally:
        app.js("closeHistory(); modeSet('write'); 0")
        time.sleep(0.6)


def test_proof_opens_when_the_pointer_wobbles_over_it(app):
    app.fresh()
    try:
        wobble = "document.querySelector('#modeSwitch [data-mode=proof] svg').dispatchEvent(new PointerEvent('pointerover', { bubbles: true }))"
        app.js(f"{wobble}; modeSet('proof'); {wobble}; setTimeout(() => {{ {wobble}; }}, 5); 0")
        app.wait("modeNow() === 'proof' && !MODE.pending", 10, "Proof to open after a click while the pointer moved over the icon")
    finally:
        app.js("closeProof(); modeSet('write'); 0")
        time.sleep(0.6)


def test_bar_holds_still_between_modes(app):
    app.fresh()
    spots = {}
    try:
        for mode in ("write", "think", "proof", "write"):
            enter(app, mode)
            box = app.js("(() => { const m = document.getElementById('modeSwitch').getBoundingClientRect(); const t = document.querySelector('#bar .title-wrap').getBoundingClientRect(); return [Math.round(m.left), Math.round(t.width)]; })()")
            spots.setdefault(mode, []).append(box)
        lefts = {box[0] for boxes in spots.values() for box in boxes}
        widths = {box[1] for boxes in spots.values() for box in boxes}
        check(max(lefts) - min(lefts) <= 1, f"the mode switch should not slide sideways when the export label changes: {spots}")
        check(max(widths) - min(widths) <= 1, f"the title should keep its width across modes: {spots}")
    finally:
        app.js("modeSet('write'); 0")
        time.sleep(0.6)


def size(app, width, height):
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
    time.sleep(0.8)


def test_title_never_breaks_inside_a_word(app):
    app.fresh()
    fits = """(() => { const wrap = document.querySelector('#bar .title-wrap'); const view = wrap.querySelector('.title-view'); if (!wrap.classList.contains('two')) return true;
    const words = view.textContent.split(/\\s+/).filter(Boolean); const probe = document.createElement('span'); probe.style.cssText = 'position:absolute;white-space:nowrap;visibility:hidden'; view.append(probe);
    let widest = 0; words.forEach((word) => { probe.textContent = word; widest = Math.max(widest, probe.offsetWidth); }); probe.remove();
    const s = getComputedStyle(view); return widest <= view.clientWidth - parseFloat(s.paddingLeft) - parseFloat(s.paddingRight) + 1; })()"""
    try:
        for width in (1001, 940, 880, 820):
            size(app, width, 760)
            check(app.js(fits), f"at {width}px the title wraps to two lines only when every word fits on a line")
    finally:
        size(app, 1280, 760)


TAGS = {"Sample": "S.sample = true", "Copy from": "S.sample = false; S.name = 'Steam Power (23 December 2026 14.05).txt'", "Copy": "S.sample = false; S.name = 'Steam Power copy.txt'"}
CLASH = "(() => { const parts = [...document.querySelectorAll('#outlineBtn, #searchBtn, #homeBtn, .title-wrap, #fileTag, #modeSwitch, #bar .right > *')].filter((n) => n.getClientRects().length).map((n) => [n.id || n.className, n.getBoundingClientRect()]).filter(([, r]) => r.width > 1).sort((a, b) => a[1].left - b[1].left); return parts.slice(1).map(([name, r], i) => [parts[i][0], name, Math.round(r.left - parts[i][1].right)]).filter(([, , gap]) => gap < 0); })()"


def tag_light(app):
    x, y, width, height = app.js("(() => { const r = document.getElementById('fileTag').getBoundingClientRect(); return [r.left, r.top, r.width, r.height]; })()")
    data = app.browser.send("Page.captureScreenshot", {"format": "png", "clip": {"x": x + 6, "y": y + 3, "width": width - 12, "height": height - 6, "scale": 2}})["data"]
    image = Image.open(io.BytesIO(base64.b64decode(data))).convert("RGB")
    flat = image.tobytes()
    line = lambda part: part / 3294.6 if part <= 10 else ((part / 255 + 0.055) / 1.055) ** 2.4
    shades = sorted(0.2126 * line(r) + 0.7152 * line(g) + 0.0722 * line(b) for r, g, b in zip(flat[::3], flat[1::3], flat[2::3]))
    return (shades[-1] + 0.05) / (shades[0] + 0.05)


def test_the_tag_beside_the_title_has_room_and_is_readable(app):
    app.fresh()
    kept = app.js("[S.name, S.sample, document.documentElement.dataset.theme]")
    try:
        for width in (1707, 1400, 1280, 1194, 1100):
            app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": 834, "deviceScaleFactor": 1, "mobile": False})
            time.sleep(0.4)
            for word, state in TAGS.items():
                app.js(f"{state}; syncTitle(); 0")
                time.sleep(0.5)
                check(app.js("document.getElementById('fileTag').textContent").startswith(word) and app.js("document.getElementById('fileTag').getClientRects().length > 0"), f"{word} should show at {width}")
                check(app.js(CLASH) == [], f"{word} at {width}: parts of the bar run into each other: {app.js(CLASH)}")
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})
        app.js("S.sample = true; syncTitle(); 0")
        for theme in app.js("(typeof THEMES !== 'undefined' ? THEMES : []).map((item) => item.id || item.value || item[0])") or ["periwinkle", "dark", "classic", "contrast"]:
            app.js(f"themePick({json.dumps(theme)}); 0")
            time.sleep(0.9)
            seen = tag_light(app)
            check(seen >= 4.5, f"the tag can not be read in {theme}: {seen:.1f}")
    finally:
        app.js(f"themePick('periwinkle'); S.name = {json.dumps(kept[0])}; S.sample = {json.dumps(kept[1])}; syncTitle(); 0")
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})


def test_history_keeps_restore_in_reach_when_narrow(app):
    app.fresh()
    written(app)
    try:
        size(app, 760, 800)
        open_history(app)
        app.js("[...document.querySelectorAll('#history .hv-row')].pop().click(); 0")
        app.wait("!!document.querySelector('#history .hv-bar .pill.solid')", 10, "the Restore button")
        time.sleep(0.6)
        edges = app.js("(() => { const bar = document.querySelector('#history .hv-bar'); const go = bar.querySelector('.pill.solid').getBoundingClientRect(); return { restore: go.right, sheet: document.querySelector('#history .hv-sheet').getBoundingClientRect().left, title: bar.querySelector('.hv-title').getBoundingClientRect().width }; })()")
        check(edges["restore"] <= edges["sheet"], f"Restore must stay in view beside the version list in a narrow window: {edges}")
        check(edges["title"] > 80, f"the version title should keep room to be read: {edges}")
    finally:
        app.js("closeHistory(); 0")
        size(app, 1280, 760)


def test_section_pill_shows_no_tip_for_the_open_section(app):
    app.fresh()
    try:
        app.js("openSettings(); 0")
        app.wait("document.querySelectorAll('.set-nav .set-tab').length > 2", 10, "the settings sections")
        time.sleep(0.8)
        spot = app.js("(() => { const r = document.querySelectorAll('.set-nav .set-tab')[2].getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0], "y": spot[1]})
        time.sleep(0.1)
        app.browser.click(*spot)
        time.sleep(1.0)
        state = app.js("(() => { const tip = document.getElementById('tip'); const on = document.querySelector('.set-nav .set-tab.on'); return { tip: !tip.hidden && !tip.classList.contains('leaving'), named: !!(on.dataset.tip || on.title) }; })()")
        check(not state["tip"] and not state["named"], f"the open section already shows its name, so no tooltip should repeat it: {state}")
    finally:
        app.js("closeSettings(); 0")
        time.sleep(0.4)


def test_proof_ledger_is_calm_tiles_and_settles_quickly(app):
    app.fresh()
    written(app)
    app.js("closeProof(); modeSet('proof'); 0")
    app.wait("!!document.querySelector('#proof.pf-enter .pf-ledger') && !!document.querySelector('#proof .pf-share .pf-rec')", 15, "the Proof view")
    try:
        timing = app.js(
            "[...document.querySelectorAll('#proof :is(.pf-rec, .pf-row, .pf-fact)')].map((el) => { const s = getComputedStyle(el); return [el.className, parseFloat(s.animationDelay) * 1000 + parseFloat(s.animationDuration) * 1000]; })"
        )
        slow = [item for item in timing if item[1] > 700]
        check(timing and not slow, f"Proof rows should all be in place within 700ms of opening: {slow}")
        time.sleep(1.2)
        tiles = app.js(
            """(() => { const facts = [...document.querySelectorAll('#proof .pf-ledger .pf-fact')]; const first = facts[0].getBoundingClientRect().top;
            return { lines: facts.filter((f) => getComputedStyle(f).boxShadow !== 'none' || getComputedStyle(f).borderLeftWidth !== '0px').length,
            stacked: facts.every((f) => f.querySelector('b').getBoundingClientRect().bottom <= f.querySelector('small').getBoundingClientRect().top + 1),
            row: facts.filter((f) => Math.abs(f.getBoundingClientRect().top - first) < 1).length }; })()"""
        )
        check(not tiles["lines"] and tiles["stacked"] and tiles["row"] >= 2, f"the ledger should be calm tiles, each number above its label, on one aligned row with no dividers: {tiles}")
    finally:
        app.js("closeProof(); modeSet('write'); 0")
        time.sleep(0.6)


def test_proof_cards_share_one_top_line(app):
    app.fresh()
    try:
        enter(app, "proof")
        time.sleep(1.2)
        tops = app.js("[document.querySelector('#proof .pf-sheet').getBoundingClientRect().top, document.querySelector('#proof .pf-share').getBoundingClientRect().top]")
        check(abs(tops[0] - tops[1]) <= 1, f"the Proof card and the Share card should start on the same line: {tops}")
    finally:
        app.js("closeProof(); modeSet('write'); 0")
        time.sleep(0.6)


def test_playback_quotes_read_as_plain_text(app):
    app.fresh()
    written(app)
    app.js("closeProof(); modeSet('proof'); 0")
    app.wait("!!document.querySelector('#proof .pb-go')", 15, "the Playback button")
    try:
        app.js("document.querySelector('#proof .pb-go').click(); 0")
        app.wait("!!PB.root && !!document.querySelector('#proof .pb-quote')", 10, "Playback quotes")
        quotes = app.js("[...document.querySelectorAll('#proof .pb-quote')].map((q) => q.textContent)")
        raw = [text for text in quotes if re.search(r"(^|\s)#{1,6}\s|^:::|\*\*|\^\[", text)]
        check(not raw, f"Playback quotes should read as text, not markdown source: {raw}")
        app.js("pbClose(); 0")
        app.js("window.__pb = []; (() => { const tick = () => { const side = document.querySelector('#proof > .pf-share:not(.pb-side)'); const gone = document.querySelector('#proof > .pb-side'); if (side && gone) window.__pb.push([parseFloat(getComputedStyle(side).opacity), parseFloat(getComputedStyle(gone).opacity)]); if (gone) requestAnimationFrame(tick); }; tick(); })(); 0")
        time.sleep(0.7)
        overlap = [pair for pair in app.js("window.__pb") if pair[0] > 0.35 and pair[1] > 0.35]
        check(not overlap, f"the Share card should not fade in on top of the Playback list: {overlap}")
    finally:
        app.js("pbClose(); closeProof(); modeSet('write'); 0")
        time.sleep(0.6)


TESTS = [
    test_mode_sheets_keep_yellow_for_the_primary_action,
    test_escape_in_history_keeps_the_mode,
    test_keys_in_history_never_reach_the_board,
    test_picking_a_mode_leaves_version_history,
    test_proof_opens_when_the_pointer_wobbles_over_it,
    test_bar_holds_still_between_modes,
    test_title_never_breaks_inside_a_word,
    test_the_tag_beside_the_title_has_room_and_is_readable,
    test_history_keeps_restore_in_reach_when_narrow,
    test_section_pill_shows_no_tip_for_the_open_section,
    test_proof_ledger_is_calm_tiles_and_settles_quickly,
    test_proof_cards_share_one_top_line,
    test_playback_quotes_read_as_plain_text,
]


def main():
    only = sys.argv[1:]
    chosen = [test for test in TESTS if not only or any(word in test.__name__ for word in only)]
    app = App()
    failed = []
    try:
        for test in chosen:
            began = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - began:.1f}s)", flush=True)
            except AssertionError as error:
                failed.append(test.__name__)
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{len(chosen) - len(failed)} passed, {len(failed)} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

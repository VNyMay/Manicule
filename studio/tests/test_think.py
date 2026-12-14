import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, centre_of, check, open_think

STUDIO = Path(__file__).resolve().parent.parent

CLAIM = "THINK.board.nodes.find((n) => n.kind === 'claim').id"


def board_ids(app):
    return app.js("THINK.board.nodes.filter((n) => n.kind !== 'thesis' && !THINK.board.inbox.includes(n.id)).map((n) => n.id)")


def test_think_sheets_have_no_invalid_font_shorthand(app):
    bad = []
    for name in ("think.css", "evidence.css"):
        for number, line in enumerate((STUDIO / name).read_text(encoding="utf-8").splitlines(), 1):
            if re.search(r"^\s*font:\s*[^;]*\d[^;]*\binherit\s*;", line):
                bad.append(f"{name}:{number}: {line.strip()}")
    check(not bad, f"font shorthands that end in inherit are dropped by the browser: {bad}")


def test_think_uses_shared_buttons_and_one_ui_face(app):
    app.fresh()
    try:
        open_think(app)
        loose = app.js(
            """[...document.querySelectorAll('#think button')].filter((b) => !b.matches('.pill, .round, .list-row, .ev-link') && b.getClientRects().length).map((b) => b.className)"""
        )
        check(not loose, f"every Think button should take its look from the shared classes: {loose}")
        faces = app.js(
            """(() => { const probe = document.createElement('span'); probe.style.fontFamily = 'var(--f-ui)'; document.body.append(probe); const ui = getComputedStyle(probe).fontFamily; probe.remove();
            const pick = ['#think .tk-go', '#think .tk-count', '#think .tk-inbox-name', '#think .tk-item b', '#think .tk-tag', '#think .tk-claim .tk-text', '#think .tk-meta'];
            const off = pick.map((sel) => [sel, document.querySelector(sel)]).filter(([, el]) => el && getComputedStyle(el).fontFamily !== ui).map(([sel, el]) => `${sel}: ${getComputedStyle(el).fontFamily}`);
            const tip = getComputedStyle(document.querySelector('#think .tk-tool'), '::after').fontFamily;
            if (tip !== ui) off.push(`tool label: ${tip}`);
            return off; })()"""
        )
        check(not faces, f"Think text should use the one UI face: {faces}")
        hints = app.js("Object.values(THINK_HINTS)")
        check(all(len(text.split()) <= 3 and "question" not in text.lower() for text in hints), f"placeholders must be short names, not guidance: {hints}")
        caps = app.js("[...document.querySelectorAll('#think .tk-tag, #think .tk-sub-head')].filter((el) => getComputedStyle(el).textTransform === 'uppercase').length")
        check(caps == 0, "card labels should not be uppercase eyebrows")
        rail = app.js("(() => { const s = getComputedStyle(document.querySelector('#think .tk-rail')); return [s.backgroundColor, s.boxShadow]; })()")
        check(rail[0] in ("rgba(0, 0, 0, 0)", "transparent") and rail[1] == "none", f"the rail should be one object, not a box around a well: {rail}")
        squares = app.js("document.querySelectorAll('#think .tk-sq, #think .tk-zone, #think .tk-dots, #think input[type=file]').length")
        check(squares == 0, "no tinted icon squares, dashed drop zone, fake overflow dots or dead file input")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")


def test_think_wires_keep_their_elements_and_ease(app):
    app.fresh()
    try:
        open_think(app)
        claim = app.js(CLAIM)
        app.js(f"(() => {{ THINK.wires.querySelectorAll('path').forEach((p) => {{ p.__mark = 1; }}); THINK.hover = '{claim}'; thinkWires(); }})()")
        kept = app.js("[...THINK.wires.querySelectorAll('path.hot')].every((p) => p.__mark === 1)")
        check(kept, "hovering should restyle the existing threads, not rebuild them")
        moving = app.js("[...THINK.wires.querySelectorAll('path.hot')].some((p) => p.getAnimations().some((a) => a.transitionProperty === 'stroke-width'))")
        check(moving, "the hover brightening should transition, not snap")
        made = app.js(
            """(async () => { let count = 0; const real = document.createElementNS.bind(document); document.createElementNS = (ns, name) => { if (name === 'path') count += 1; return real(ns, name); };
            const card = document.querySelector('#think .tk-card[data-id="' + THINK.board.nodes.find((n) => n.kind === 'claim').id + '"]');
            const r = card.getBoundingClientRect();
            card.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, clientX: r.left + 40, clientY: r.top + 10, button: 0, buttons: 1 }));
            let queries = 0; const q = Element.prototype.querySelector; Element.prototype.querySelector = function (s) { if (String(s).includes('tk-card')) queries += 1; return q.call(this, s); };
            for (let i = 1; i < 30; i += 1) { document.body.dispatchEvent(new PointerEvent('pointermove', { bubbles: true, clientX: r.left + 40 + i * 4, clientY: r.top + 10 + i * 2, buttons: 1 })); await new Promise((d) => requestAnimationFrame(d)); }
            Element.prototype.querySelector = q;
            document.body.dispatchEvent(new PointerEvent('pointerup', { bubbles: true, clientX: r.left + 160, clientY: r.top + 70, button: 0 }));
            document.createElementNS = real; await new Promise((d) => setTimeout(d, 500)); return [count, queries]; })()"""
        )
        check(made[0] == 0, f"dragging should move existing threads, not create paths: {made[0]} created")
        check(made[1] < 5, f"a drag should not search the DOM for cards on every move: {made[1]} querySelector calls")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")


def test_think_drags_cancel_and_land(app):
    app.fresh()
    try:
        open_think(app)
        claim = app.js(CLAIM)
        app.js(
            f"""(() => {{ const el = document.querySelector('#think .tk-card[data-id="{claim}"]'); el.classList.add('tk-sel'); const h = el.querySelector('.tk-handle'); const r = h.getBoundingClientRect();
            h.dispatchEvent(new PointerEvent('pointerdown', {{ bubbles: true, clientX: r.left + 5, clientY: r.top + 5, button: 0, buttons: 1 }}));
            document.body.dispatchEvent(new PointerEvent('pointermove', {{ bubbles: true, clientX: r.left + 90, clientY: r.top - 80, buttons: 1 }})); }})()"""
        )
        check(app.js("THINK.drag && THINK.drag.kind === 'link' && !!THINK.wires.querySelector('path.live')"), "the link drag should draw a live thread")
        app.browser.key("Escape")
        time.sleep(0.2)
        check(app.js("!THINK.drag && !THINK.wires.querySelector('path.live') && !document.querySelector('#think .tk-linking')"), "Escape should cancel a link drag")
        thesis = app.js("THINK.board.nodes.find((n) => n.kind === 'thesis').id")
        note = app.js(
            f"""(() => {{ const c = THINK.board.nodes.find((n) => n.id === '{claim}'); const b = thinkBox(c.id); thinkCreate('note', {{ x: b.x + b.w / 2, y: b.y + b.h + 160 }}, null); return THINK.sel; }})()"""
        )
        check(app.js(f"document.querySelector('#think .tk-card[data-id=\"{note}\"]').classList.contains('tk-drop')"), "a placed card should land, not pop in")
        app.browser.type("Loose note")
        app.browser.key("Enter")
        time.sleep(0.4)
        app.js("thinkFit()")
        time.sleep(0.3)
        snap = app.js(
            f"""(() => {{ const el = document.querySelector('#think .tk-card[data-id="{note}"] .tk-handle'); const r = el.getBoundingClientRect();
            el.dispatchEvent(new PointerEvent('pointerdown', {{ bubbles: true, clientX: r.left + 5, clientY: r.top + 5, button: 0, buttons: 1 }}));
            const t = document.querySelector('#think .tk-card[data-id="{thesis}"]').getBoundingClientRect();
            document.body.dispatchEvent(new PointerEvent('pointermove', {{ bubbles: true, clientX: t.left + 60, clientY: t.top + 30, buttons: 1 }}));
            return THINK.drag.target; }})()"""
        )
        time.sleep(0.35)
        snap = [snap] + app.js(f"(() => {{ const b = thinkBox('{thesis}'); return [getComputedStyle(THINK.wires.querySelector('path.live')).d, b.x + b.w / 2, b.y + b.h]; }})()")
        nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", snap[1])[:2]]
        check(snap[0] == thesis and abs(nums[0] - snap[2]) < 1 and abs(nums[1] - snap[3]) < 1, f"over a card the live thread should start at that card's anchor: {snap}")
        app.browser.key("Escape")
        quote = app.js(
            """(() => { const q = { id: 'tq1', kind: 'quote', text: 'A captured line', ref: '', x: 0, y: 0, parent: null }; THINK.board.nodes.push(q); THINK.board.inbox.unshift(q.id); thinkRender();
            const item = document.querySelector('#think .tk-item[data-id="tq1"]'); const r = item.getBoundingClientRect();
            item.dispatchEvent(new PointerEvent('pointerdown', { bubbles: true, clientX: r.left + 30, clientY: r.top + 10, button: 0, buttons: 1 }));
            document.body.dispatchEvent(new PointerEvent('pointermove', { bubbles: true, clientX: r.left - 300, clientY: r.top + 40, buttons: 1 }));
            return !!document.querySelector('#think .tk-ghost'); })()"""
        )
        check(quote, "dragging an Inbox item should lift a ghost")
        app.browser.key("Escape")
        time.sleep(0.5)
        check(app.js("!THINK.drag && !document.querySelector('#think .tk-ghost') && !document.querySelector('#think .tk-item.tk-lift') && THINK.board.inbox.includes('tq1')"), "Escape should send the Inbox item home")
        app.js("document.querySelector('#think .tk-item[data-id=\"tq1\"]').focus()")
        app.browser.key("Enter")
        time.sleep(0.3)
        check(app.js("!THINK.board.inbox.includes('tq1') && !!document.querySelector('#think .tk-card[data-id=\"tq1\"]')"), "Enter on a focused Inbox item should place it on the board")
        app.js("THINK.canvas.focus()")
        app.browser.press_text("q")
        check(app.js("THINK.tool") == "quote", "Q should arm the Quote tool")
        app.browser.press_text("q")
        check(app.js("THINK.tool") == "select", "Q again should put it down")
        app.js("THINK.canvas.focus()")
        app.browser.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": " ", "code": "Space", "windowsVirtualKeyCode": 32})
        check(app.js("THINK.space"), "holding Space should arm panning")
        app.js("window.dispatchEvent(new Event('blur'))")
        check(app.js("!THINK.space && !THINK.canvas.classList.contains('tk-space')"), "losing focus while Space is held must not leave pan stuck on")
        app.browser.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": " ", "code": "Space", "windowsVirtualKeyCode": 32})
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")


def test_think_history_stays_honest(app):
    app.fresh()
    try:
        open_think(app)
        claim = app.js(CLAIM)
        before = len(board_ids(app))
        app.js(f"thinkPick(['{claim}']); THINK.canvas.focus()")
        app.browser.key("Delete")
        app.js("thinkHistory(-1)")
        time.sleep(0.5)
        check(len(board_ids(app)) == before and claim in board_ids(app), "an undo right after Delete must bring the card back and keep it")
        app.js(f"thinkPick(['{claim}']); THINK.canvas.focus()")
        depth = app.js("THINK.undos.length")
        app.js("for (let i = 0; i < 30; i += 1) window.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowRight', repeat: i > 0, bubbles: true }))")
        check(app.js("THINK.undos.length") == depth + 1, "holding an arrow key should make one undo step, not flood the history")
        app.js(f"thinkEdit('{claim}')")
        app.browser.type(" more")
        caret = app.js(
            """(() => { const el = THINK.editing.el; const node = el.firstChild; const r = document.createRange(); r.setStart(node, 3); r.collapse(true); const s = getSelection(); s.removeAllRanges(); s.addRange(r);
            thinkRender(); return thinkCaret(THINK.editing.el); })()"""
        )
        check(caret == [3, 3], f"a repaint while typing must keep the caret where it was: {caret}")
        app.browser.key("Escape")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")


def test_think_saves_are_checked(app):
    app.fresh()
    try:
        open_think(app)
        retry = app.js(
            """(async () => { const real = window.fetch; window.fetch = (url, init) => String(url).includes('board_save') ? Promise.resolve(new Response('{"error":"disk"}')) : real(url, init);
            thinkSave(); await thinkFlush(); window.fetch = real; const kept = !!THINK.pending; clearTimeout(THINK.timer); await thinkFlush(); return [kept, THINK.failed]; })()"""
        )
        check(retry[0], f"a refused save must be kept for a retry, not dropped: {retry}")
        check(retry[1] == 0, f"the retry should clear the failure once the save lands: {retry}")
        beacon = app.js(
            """(() => { const sent = []; const real = navigator.sendBeacon; navigator.sendBeacon = (url, data) => { sent.push([url, data.size]); return true; };
            const text = 'x'.repeat(30000); THINK.board.nodes.push({ id: 'big', kind: 'note', text, ref: '', x: 0, y: 4000, parent: null });
            thinkSave(); thinkFlush(new Event('pagehide')); navigator.sendBeacon = real; THINK.board.nodes = THINK.board.nodes.filter((n) => n.id !== 'big'); thinkSave(); return sent; })()"""
        )
        check(beacon and beacon[0][1] > 16000, f"a board over 16 KB should still be sent when the window closes: {beacon}")
        failed = app.js(
            """(async () => { const real = window.api; window.api = (path, body) => path === '/api/upload' ? Promise.reject(new Error('no')) : real(path, body);
            const before = THINK.board.nodes.length; await thinkTake({ files: [new File(['x'], 'notes.pdf', { type: 'application/pdf' })], getData: () => '' }); window.api = real;
            return [THINK.board.nodes.length - before, (document.querySelector('#toast') || {}).textContent || '']; })()"""
        )
        check(failed[0] == 0 and "notes.pdf" in failed[1], f"a failed upload should say so and add nothing: {failed}")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")


def test_think_inbox_and_evidence_panel_move(app):
    app.fresh()
    try:
        open_think(app)
        app.js("(() => { const q = { id: 'tq2', kind: 'quote', text: 'One quote', ref: '', x: 0, y: 0, parent: null }; THINK.board.nodes.push(q); THINK.board.inbox = ['tq2']; thinkRender(); })()")
        time.sleep(0.4)
        app.js("THINK.board.inbox = []; thinkRender()")
        left = app.js("[THINK.count.classList.contains('leaving') || THINK.count.hidden, THINK.count.textContent]")
        check(left[1] == "1", f"the count should keep its number while it leaves: {left}")
        app.js("THINK.board.inbox = ['tq2']; thinkRender(); evOpen('tq2')")
        time.sleep(0.6)
        app.js("thinkRender()")
        replay = app.js("(() => { const p = document.querySelector('#think .ev-panel'); return [p.classList.contains('ev-kept'), p.getAnimations().filter((a) => a.playState === 'running').length]; })()")
        check(replay[0] and replay[1] == 0, f"repainting the board must not replay the panel's entrance: {replay}")
        dot = app.js("(() => { const d = document.querySelector('#think .ev-dot'); return d ? [d.getAttribute('role'), d.getAttribute('aria-label')] : null; })()")
        check(dot and dot[0] == "img" and dot[1], f"the evidence dot must say its status in words: {dot}")
        app.js("evClose()")
        time.sleep(0.05)
        back = app.js("(() => { const i = document.querySelector('#think .tk-inbox'); return [getComputedStyle(i).display, i.getAnimations().length]; })()")
        check(back[0] != "none" and back[1] > 0, f"the Inbox should slide back while the panel leaves, not pop in after: {back}")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("thinkSetMode('write')")


def test_think_write_from_this_plays_the_mode_change(app):
    app.fresh()
    try:
        open_think(app)
        app.browser.click(*centre_of(app, "#think .tk-go"))
        seen = False
        for _ in range(20):
            if app.js("document.documentElement.classList.contains('mode-in') || !!document.querySelector('.mode-ghost')"):
                seen = True
                break
            time.sleep(0.02)
        check(seen, "Write from this should use the mode-change transition")
        app.wait("!document.documentElement.classList.contains('think-mode') && FLOW.on", 10, "Write to open")
        app.js("modeSet('think')")
        app.wait("document.documentElement.classList.contains('think-mode')", 10, "Think again")
        time.sleep(0.6)
        app.js("THINK.board.nodes.filter((n) => n.kind === 'claim').forEach((n) => { n.text = ''; }); thinkRender()")
        check(app.js("THINK.go.disabled"), "with no claim written there is nothing to write from")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("modeSet('write')")


def test_modes_and_board_survive_a_reload(app):
    app.fresh()
    try:
        open_think(app)
        app.js("THINK.board.nodes.push({ id: 'kept1', kind: 'note', text: 'Kept across reloads', ref: '', x: 40, y: 900, parent: null }); thinkRender(); thinkSave(); 0")
        app.js("thinkFlush()")
        for mode in ("think", "proof"):
            app.js(f"modeSet('{mode}'); 0")
            app.wait(f"modeNow() === '{mode}'", 20, f"the {mode} mode")
            time.sleep(0.6)
            app.browser.go(app.url)
            app.wait(f"typeof modeNow === 'function' && !!S.name && modeNow() === '{mode}'", 20, f"the {mode} mode after a reload")
            if mode == "think":
                app.wait("THINK.board && THINK.board.nodes.some((n) => n.text === 'Kept across reloads')", 15, "the board after a reload")
                app.wait("!!FLOW.editor && EV.editor === FLOW.editor && EV.essay === S.path", 10, "the evidence checks to follow the page after a reload")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    finally:
        app.js("modeSet('write'); 0")
        time.sleep(0.8)


TESTS = [
    test_think_sheets_have_no_invalid_font_shorthand,
    test_think_uses_shared_buttons_and_one_ui_face,
    test_think_wires_keep_their_elements_and_ease,
    test_think_drags_cancel_and_land,
    test_think_history_stays_honest,
    test_think_saves_are_checked,
    test_think_inbox_and_evidence_panel_move,
    test_think_write_from_this_plays_the_mode_change,
    test_modes_and_board_survive_a_reload,
]


def main():
    words = sys.argv[1:]
    app = App()
    failed = 0
    ran = 0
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
    print(f"{ran - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

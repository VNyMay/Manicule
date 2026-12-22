import base64
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, centre_of, check, open_think

SHOTS = os.environ.get("THINK_SHOTS")


def shot(app, name):
    if SHOTS:
        Path(SHOTS, f"{name}.png").write_bytes(base64.b64decode(app.browser.send("Page.captureScreenshot", {"format": "png"})["data"]))


def pick(app, ident):
    app.js(f"(() => {{ THINK.sel = {json.dumps(ident)}; THINK.picked = new Set([{json.dumps(ident)}]); thinkRender(); THINK.canvas.focus(); }})()")


def test_cards_are_captured_from_the_keyboard(app):
    app.fresh()
    open_think(app)
    claim = app.js("thinkClaims()[1].id")
    pick(app, claim)
    count = app.js("THINK.board.nodes.length")
    app.browser.key("Tab")
    app.wait("THINK.editing && document.activeElement === THINK.editing.el", 5, "Tab to open a new card under the claim")
    child = app.js("THINK.editing.id")
    check(app.js(f"thinkDescendants({json.dumps(claim)}).some((n) => n.id === {json.dumps(child)})"), "Tab should add the new card under the picked claim")
    app.browser.type("Mills moved to towns")
    app.browser.key("Tab")
    app.wait(f"THINK.editing && THINK.editing.id !== {json.dumps(child)}", 5, "Tab while typing to start the next card")
    check(app.js(f"thinkNode({json.dumps(child)}).text") == "Mills moved to towns", "Tab should keep what was typed")
    app.browser.type("Coal was close by")
    app.browser.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13, "modifiers": 2})
    app.browser.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Enter", "code": "Enter", "windowsVirtualKeyCode": 13, "modifiers": 2})
    app.wait("THINK.editing", 5, "Ctrl+Enter to start a card beside it")
    sibling = app.js("THINK.editing.id")
    app.browser.key("Escape")
    time.sleep(0.3)
    check(not app.js(f"!!thinkNode({json.dumps(sibling)})"), "an empty new card should go away on Escape")
    check(app.js("THINK.board.nodes.length") == count + 2, f"two typed cards should be on the board: {app.js('THINK.board.nodes.length')} vs {count}")
    pick(app, claim)
    app.browser.press_text("q")
    check(app.js("THINK.tool") == "quote", "Q should still pick the Quote kind")
    app.browser.key("Enter")
    app.wait("THINK.editing && thinkNode(THINK.editing.id).kind === 'quote'", 5, "Enter to add the picked kind")
    check(app.js(f"thinkDescendants({json.dumps(claim)}).some((n) => n.id === THINK.editing.id)"), "the quote should land under the picked claim")
    app.browser.type("Steam freed mills from rivers")
    app.browser.key("Enter")
    app.wait("!THINK.editing", 5, "Enter to finish the quote")
    pick(app, app.js("thinkThesis().id"))
    claims = app.js("thinkClaims().length")
    app.browser.key("Tab")
    app.wait("THINK.editing && thinkNode(THINK.editing.id).kind === 'claim'", 5, "Tab on the thesis to start a claim")
    app.browser.type("Railways tied it together")
    app.browser.key("Enter")
    app.wait("!THINK.editing", 5, "the new claim to be saved")
    check(app.js("thinkClaims().length") == claims + 1, "Tab on the thesis should add a claim")
    check(app.js("thinkOverlaps()") is False, "keyboard cards must never overlap others")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_argument_health_shows_gaps_at_a_glance(app):
    app.fresh()
    open_think(app)
    shot(app, "health-before")
    weak = app.js("thinkClaims().filter((c) => !thinkCase(c).any).length")
    check(weak == 1, f"only the claim whose section cites nothing should ask for evidence: {weak}")
    marks = app.js("document.querySelectorAll('#think .tk-card.tk-weak .tk-need').length")
    check(marks == weak, f"every claim without evidence should say so: {marks} of {weak}")
    chip = app.js("(() => { const c = THINK.health; return { shown: !c.hidden, text: c.textContent }; })()")
    check(chip["shown"] and "evidence" in chip["text"], f"the dock should count the gaps: {chip}")
    app.browser.click(*centre_of(app, "#think .tk-health"))
    time.sleep(0.6)
    first = app.js("THINK.sel")
    claim = app.js("thinkClaims()[0].id")
    check(first == claim, "the chip should take you to the claim that needs evidence")
    app.js(f"""(() => {{ thinkPush(); const c = thinkNode({json.dumps(claim)}); const n = {{ id: thinkMakeId(), kind: 'source', text: 'Engels 1845', ref: '', x: 0, y: 0, parent: c.id }}; Object.assign(n, thinkBelow(c.id, 254)); THINK.board.nodes.push(n); thinkChanged(); }})()""")
    time.sleep(0.4)
    check(not app.js(f"thinkCardEl({json.dumps(claim)}).classList.contains('tk-weak')"), "adding evidence should clear the mark")
    check("1 source" in app.js(f"thinkCardEl({json.dumps(claim)}).querySelector('.tk-meta').textContent"), "the claim should count its evidence by kind")
    check("evidence" not in app.js("THINK.health.hidden ? '' : THINK.health.textContent"), "the dock should stop asking once every claim has evidence")
    shot(app, "health-after")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_cards_show_and_open_their_place_in_the_essay(app):
    app.fresh()
    open_think(app)
    inside = app.js("[...document.querySelectorAll('#think .tk-card.tk-claim')].filter((c) => c.querySelector('.tk-in')).length")
    check(inside == app.js("thinkClaims().length"), f"claims that are headings in the text should show their word count: {inside}")
    target = app.js("thinkClaims()[2].text")
    card = app.js("thinkClaims()[2].id")
    app.js(f"thinkCardEl({json.dumps(card)}).querySelector('.tk-in').scrollIntoView()")
    app.browser.click(*centre_of(app, f"#think .tk-card[data-id={json.dumps(card)}] .tk-in"))
    app.wait("!document.documentElement.classList.contains('think-mode')", 10, "In the text to open Write")
    app.wait(
        f"""(() => {{ const sel = FLOW.editor.state.selection.$from; for (let d = sel.depth; d >= 0; d--) {{ const n = sel.node(d); if (n.type.name === 'heading') return thinkPlain(n.textContent) === thinkPlain({json.dumps(target)}); }} return false; }})()""",
        10,
        "the caret to land on that heading",
    )
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_claims_show_what_their_section_cites(app):
    app.fresh()
    open_think(app)
    feet = app.js("[...document.querySelectorAll('#think .tk-claim .tk-foot')].map((f) => f.textContent)")
    check(feet == ["Add evidence", "Ashton", "1 table \u00b7 1 chart", "Engels", "Allen, Mokyr +1"], f"each card should name what its section cites: {feet}")
    words = app.js("[[...document.querySelectorAll('#think .tk-claim .tk-in')].map((p) => p.textContent), thinkClaims().map((c) => `${S.sectionWords.find((row) => row[1] === c.text)[2]} words`)]")
    check(words[0] == words[1], f"the pill should say the words the outline says: {words}")
    check(app.js("THINK.health.textContent") == "1 claim needs evidence", f"one gap, not five: {app.js('THINK.health.textContent')}")
    used = app.js("[...document.querySelectorAll('#think .tk-item')].map((item) => [item.querySelector('.tk-by').textContent.split(',')[0], item.querySelector('.tk-used')?.textContent || ''])")
    check(used == [["Allen", "Claim 5"], ["Ashton", "Claim 2"], ["Engels", "Claim 4"], ["Hobsbawm", "Claim 5"], ["Mokyr", "Claim 5"]], f"used sources should say where: {used}")
    app.js("S.source = S.source.replace('@engels1845 described', 'Engels described'); THINK.essayMemo = null; thinkRender()")
    first = app.js("(() => { const item = document.querySelector('#think .tk-item'); return [item.querySelector('.tk-by').textContent.split(',')[0], !!item.querySelector('.tk-used')]; })()")
    check(first == ["Engels", False], f"a source not used yet should come first: {first}")
    app.browser.click(*centre_of(app, "#think .tk-claim .tk-cite"))
    app.wait("document.querySelector('.sview')?.dataset.key === 'ashton1948'", 6, "the source to open from its name")
    check(app.js("!THINK.drag"), "pressing a name must not start a drag")
    app.js("closeSourcePeek(true)")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_evidence_can_be_added_from_the_claim(app):
    app.fresh()
    open_think(app)
    claim = app.js("thinkClaims()[0].id")
    need = "#think .tk-weak .tk-need"
    height = app.js(f"document.querySelector('{need}').offsetHeight")
    check(height == 28, f"Add evidence should be a real button: {height}px")
    app.browser.click(*centre_of(app, need))
    app.wait("!!openMenu && openMenu.node.classList.contains('tk-give-menu')", 4, "the evidence menu")
    check(app.js("!THINK.drag"), "pressing the button must not start a drag")
    labels = app.js("[...openMenu.node.querySelectorAll('.list-row')].map((row) => row.querySelector('small')?.textContent || row.textContent)")
    check(labels == ["Allen, 2009", "Ashton, 1948", "Engels, 1845", "Hobsbawm, 1968", "Mokyr, 2009", "Quote", "Data", "Image"], f"the menu should offer the Inbox, then the kinds: {labels}")
    app.browser.key("ArrowDown")
    app.browser.key("ArrowDown")
    app.browser.key("Enter")
    app.wait("!openMenu", 3, "the menu to close")
    check(app.js("THINK.springs && THINK.springs.size > 0"), "the source should fly in from the Inbox")
    time.sleep(0.9)
    placed = app.js(f"thinkKids({json.dumps(claim)}).map((n) => n.ref)")
    check(placed == ["@ashton1948"], f"the picked source should land under the claim: {placed}")
    check(not app.js(f"thinkCardEl({json.dumps(claim)}).classList.contains('tk-weak')"), "the amber should go away")
    check(app.js("THINK.board.inbox.length") == 4, "the source should leave the Inbox")
    app.js("thinkHistory(-1)")
    check(app.js("THINK.board.inbox.length") == 5, "undo should put it back")
    app.js(f"thinkGiveMenu(thinkCardEl({json.dumps(claim)}).querySelector('.tk-need'), {json.dumps(claim)})")
    app.js("[...openMenu.node.querySelectorAll('.list-row')].find((row) => row.textContent.trim() === 'Quote').click()")
    app.wait("THINK.editing && thinkNode(THINK.editing.id).kind === 'quote'", 4, "a quote card to type in")
    check(app.js(f"thinkNode(THINK.editing.id).parent === {json.dumps(claim)}"), "the quote should sit under the claim")
    app.browser.key("Escape")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_an_empty_board_shows_the_first_step(app):
    app.fresh()
    app.js("api('/api/new', {}).then((state) => (load(state), 0))")
    app.wait("/Untitled document/.test(S.path || '')", 10, "a new document")
    open_think(app)
    app.wait("THINK.editing && thinkNode(THINK.editing.id).kind === 'thesis'", 5, "the first card to be ready to type in")
    check(app.js("THINK.editing.el.dataset.ph") == "Your main point", "the first card should say what goes in it")
    check(app.js("document.querySelector('#think .tk-next').textContent") == "Add a claim", "the next step should be on the board")
    app.browser.type("Libraries should stay open late")
    app.browser.click(*centre_of(app, "#think .tk-next"))
    app.wait("THINK.editing && thinkNode(THINK.editing.id).kind === 'claim'", 5, "the first claim")
    check(app.js("thinkThesis().text") == "Libraries should stay open late", "what was typed should be kept")
    check(app.js("!document.querySelector('#think .tk-next')"), "the step should go once it is done")
    check(app.js("![...(THINK.springs || new Map()).keys()].includes('thesis')"), "the first card should not slide when the claim arrives")
    app.browser.key("Escape")
    app.js("thinkSetMode('write')")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_wires_never_double_back_and_the_picked_card_stands_out(app):
    app.fresh()
    open_think(app)
    paths = app.js("thinkWireSpecs().map((spec) => [spec.key, spec.d])")
    check(len(paths) == 6 and all(" H" not in d and "Q" not in d for _, d in paths), f"every wire should run straight down or curve once: {paths}")
    app.js("UI.theme = 'periwinkle'; applyAppearance(); thinkPick([thinkClaims()[1].id])")
    time.sleep(0.5)
    ring = app.js("getComputedStyle(document.querySelector('#think .tk-card.tk-sel')).boxShadow")
    check(ring.startswith("rgb(68, 78, 152)") and "rgb(255, 255, 255) 0px 0px 0px 5px" in ring, f"the picked card should have a white ring on the canvas: {ring}")
    rules = app.js("[...document.querySelectorAll('#think .tk-dock-rule')].filter((r) => r.offsetWidth).map((r) => r.offsetHeight)")
    check(len(rules) == 3 and len(set(rules)) == 1, f"the bottom bar should have dividers of one height: {rules}")
    names = app.js("[...document.querySelectorAll('#think .tk-tool > span')].filter((s) => s.offsetWidth).map((s) => s.textContent)")
    check(names == ["Select", "Claim", "Counterpoint", "Note", "Source", "Quote", "Data", "Image"], f"every tool should say its name: {names}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_fit_shows_the_whole_map(app):
    app.fresh()
    open_think(app)
    app.js("""(() => { thinkPush(); const claims = thinkClaims(); for (let i = 0; i < 30; i++) { const c = claims[i % claims.length]; const n = { id: thinkMakeId(), kind: 'note', text: 'Point ' + i, ref: '', x: 0, y: 0, parent: c.id }; Object.assign(n, thinkBelow(c.id, 254)); THINK.board.nodes.push(n); thinkRender(); } thinkChanged(); })()""")
    time.sleep(0.5)
    app.browser.click(*centre_of(app, "#think .tk-zoom-label"))
    time.sleep(1.2)
    fits = app.js(
        """(() => { const room = THINK.canvas.getBoundingClientRect(); return [...document.querySelectorAll('#think .tk-card')].every((c) => { const r = c.getBoundingClientRect(); return r.top >= room.top - 1 && r.bottom <= room.bottom + 1 && r.left >= room.left - 1 && r.right <= room.right + 1; }); })()"""
    )
    check(fits, f"Fit should bring every card into view, zoom {app.js('THINK.zoom')}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_the_board_is_composited_and_sharpens_after_zoom(app):
    app.fresh()
    open_think(app)
    check(app.js("getComputedStyle(THINK.world).willChange") == "transform", "the board should move on the compositor")
    app.js("thinkZoomTo(1.6)")
    app.wait("THINK.world.classList.contains('tk-sharp') || THINK.sharpZoom === THINK.zoom", 3, "the board to redraw sharp after zooming")
    app.wait("!THINK.world.classList.contains('tk-sharp') && getComputedStyle(THINK.world).willChange === 'transform'", 3, "the board to go back on the compositor")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


TESTS = [
    test_cards_are_captured_from_the_keyboard,
    test_argument_health_shows_gaps_at_a_glance,
    test_cards_show_and_open_their_place_in_the_essay,
    test_claims_show_what_their_section_cites,
    test_evidence_can_be_added_from_the_claim,
    test_an_empty_board_shows_the_first_step,
    test_wires_never_double_back_and_the_picked_card_stands_out,
    test_fit_shows_the_whole_map,
    test_the_board_is_composited_and_sharpens_after_zoom,
]


def main():
    app = App()
    if SHOTS:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1707, "height": 1000, "deviceScaleFactor": 1.5, "mobile": False})
    failed = 0
    try:
        for test in TESTS:
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
            finally:
                try:
                    app.js("THINK.editing && thinkEndEdit(); thinkSetMode('write')")
                except Exception:
                    pass
    finally:
        app.close()
    print(f"{len(TESTS) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

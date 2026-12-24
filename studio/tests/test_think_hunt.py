import json
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import ROOT, App, add_claim, board_nodes, centre_of, check, open_board  # noqa: E402
from hands import key  # noqa: E402

sys.path.insert(0, str(ROOT / "studio"))


def board(claims=1):
    return {"version": 1, "layout": 2, "nodes": board_nodes(claims, 60, 220, 360), "inbox": []}


def raw_key(app, name, code, number, held=0):
    for kind in ("rawKeyDown", "keyUp"):
        app.browser.send("Input.dispatchKeyEvent", {"type": kind, "key": name, "code": code, "windowsVirtualKeyCode": number, "nativeVirtualKeyCode": number, "modifiers": held})
    time.sleep(0.15)


def touch(app, on):
    app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": on, "maxTouchPoints": 5 if on else 1})


def fingers(app, kind, *spots):
    app.browser.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [{"x": x, "y": y, "id": index} for index, (x, y) in enumerate(spots)]})
    time.sleep(0.03)


def camera(app):
    return app.js("[THINK.x, THINK.y, THINK.zoom]")


def headings(app):
    return app.js("S.source.split('\\n').filter((line) => /^#/.test(line))")


def draft(app):
    app.browser.click(*centre_of(app, "#think .tk-go"))
    app.wait("!thinkOn()", 5, "Write to open")
    time.sleep(1.2)
    return headings(app)


def test_a_damaged_card_never_costs_the_board():
    import serve

    made = board(2)
    made["nodes"][1]["x"] = "abc"
    made["nodes"][2]["y"] = float("nan")
    made["nodes"].append({"id": "d", "kind": "data", "text": "Data", "x": 0, "y": 0, "rows": [["a" * 200, "b" * 90]] * 60, "unit": "millions of tonnes a year"})
    kept = serve.board_clean(made)
    check(len(kept["nodes"]) == len(made["nodes"]), f"every card should be kept: {len(kept['nodes'])}")
    check(kept["nodes"][1]["x"] == 0 and kept["nodes"][2]["y"] == 0, "a broken place should become the start of the board")
    data = kept["nodes"][-1]
    check(len(data["rows"]) == 60 and data["rows"][0] == ["a" * 200, "b" * 90], "a data card should keep every row and every word")
    check(data["unit"] == "millions of tonnes a year", f"the unit should stay whole: {data['unit']}")


def test_a_growing_card_never_pushes_the_tools_away(app):
    open_board(app, board(), 1138, 667)
    app.js("thinkPick(['c1q'], 'c1q')")
    app.js("thinkQuick('note', 'c1q')")
    app.wait("THINK.editing", 5, "the new note")
    for _ in range(24):
        app.browser.send("Input.insertText", {"text": "River towns grew because boats could carry grain. "})
        time.sleep(0.04)
    time.sleep(0.6)
    scrolled, under = app.js("[THINK.canvas.scrollTop, innerHeight - document.querySelector('#think .tk-dock').getBoundingClientRect().bottom]")
    check(scrolled == 0 and 0 < under < 80, f"the bar should stay at the bottom while a card grows: {scrolled}, {under}")
    place = "(() => { const dock = document.querySelector('#think .tk-dock').getBoundingClientRect(); const caret = thinkCaretBox(); return [THINK.canvas.scrollTop, innerHeight - dock.bottom, dock.top - caret.bottom, caret.top]; })()"
    scrolled, under, clear, top = app.js(place)
    check(clear > 0 and top > 60, f"the words being typed should stay in sight above the bar: {clear}, {top}")
    key(app, "Home", 2)
    time.sleep(0.5)
    scrolled, under, clear, top = app.js(place)
    check(scrolled == 0 and clear > 0 and top > 60, f"the start of a long card should come into sight: {scrolled}, {clear}, {top}")
    key(app, "Escape")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_a_draft_keeps_maths_and_repeats_no_heading(app):
    open_board(app, board(0))
    texts = ["Growth $x^2$ wins", "Costs of $5 and $6", "3 * 4 is **12**", "Don't stop"]
    for text in texts:
        app.js("thinkPick([], null); thinkQuick('claim', null)")
        app.wait("THINK.editing", 5, "the new claim")
        app.browser.type(text)
        time.sleep(0.05)
        app.browser.key("Enter")
        app.wait("!THINK.editing", 5, "the claim to be kept")
    first = draft(app)
    check("# Growth $x^2$ wins" in first, f"maths on a card should be maths in the draft: {first}")
    check("# Costs of \\$5 and \\$6" in first, f"prices should stay words: {first}")
    app.js("modeSet('think')")
    app.wait("thinkOn()", 5, "Think")
    time.sleep(0.8)
    again = draft(app)
    check(again == first, f"a second press should add nothing: {again}")
    app.js("modeSet('think')")
    app.wait("thinkOn()", 5, "Think")
    time.sleep(0.8)
    app.js("thinkJump(THINK.board.nodes.find((node) => node.text.includes('x^2')).id)")
    app.wait("!thinkOn()", 5, "Write")
    time.sleep(1)
    at = app.js("flowInlineMd(FLOW.editor.state.selection.$from.parent)")
    check(at == "Growth $x^2$ wins", f"Show in Write should go to the heading with maths: {at}")


def test_a_claim_that_is_a_subheading_is_not_added_twice(app):
    app.fresh()
    text = app.js("S.source")
    app.essay.write_text(text.split("---")[0] + "---\n\n# Ports\n\n## Ports grow first\n\nHello.\n", encoding="utf-8")
    app.js(f"openPath({json.dumps(str(app.essay))})")
    app.wait("S.source.includes('## Ports grow first')", 10, "the text")
    app.js("modeSet('think')")
    app.wait("THINK.board && document.querySelectorAll('#think .tk-card').length", 10, "the board")
    time.sleep(0.6)
    add_claim(app, "Ports grow first")
    shown = draft(app)
    check(shown == ["# Ports", "## Ports grow first"], f"a claim that is already a heading should not be added again: {shown}")


def test_shortcuts_work_on_an_arabic_keyboard(app):
    open_board(app, board())
    app.js("THINK.canvas.focus()")
    raw_key(app, "\u0649", "KeyN", 78)
    check(app.js("THINK.tool") == "note", f"the N key should pick Note on any keyboard: {app.js('THINK.tool')}")
    raw_key(app, "Escape", "Escape", 27)
    app.js("thinkPick(['c1q'], 'c1q')")
    raw_key(app, "Delete", "Delete", 46)
    check(not app.js("Boolean(thinkNode('c1q'))"), "the card should be gone")
    raw_key(app, "\u0626", "KeyZ", 90, 2)
    check(app.js("Boolean(thinkNode('c1q'))"), "Ctrl and the Z key should undo on an Arabic keyboard")
    app.js("modeSet('write')")
    app.wait("!thinkOn()", 5, "Write")
    raw_key(app, "\u0638", "Slash", 191, 2)
    app.wait("!!document.getElementById('keysSheet')", 5, "Ctrl and the / key to open the shortcuts")
    raw_key(app, "Escape", "Escape", 27)


def test_choosing_a_word_with_enter_does_not_close_the_card(app):
    open_board(app, board())
    app.js("thinkEdit('c1q')")
    app.browser.send("Input.imeSetComposition", {"text": "\u304b\u306a", "selectionStart": 2, "selectionEnd": 2})
    app.js("THINK.editing.el.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', isComposing: true, bubbles: true, cancelable: true }))")
    check(app.js("Boolean(THINK.editing)"), "Enter that picks a word while composing should not end the card")
    key(app, "Escape")


def test_fingers_move_and_zoom_the_board(app):
    open_board(app, board())
    touch(app, True)
    try:
        box = app.js("(() => { const r = THINK.canvas.getBoundingClientRect(); return [r.right - 60, r.top + 60, r.left, r.bottom]; })()")
        x, y = box[0], box[1]
        before = camera(app)
        fingers(app, "touchStart", (x, y))
        for step in range(8):
            fingers(app, "touchMove", (x - step * 12, y + step * 9))
        fingers(app, "touchEnd")
        after = camera(app)
        check(after[0] < before[0] - 40 and after[1] > before[1] + 40 and after[2] == before[2], f"one finger should move the board: {before} to {after}")
        card = centre_of(app, "#think .tk-card[data-id=c1] .tk-tag")
        spot = app.js("[thinkNode('c1').x, thinkNode('c1').y]")
        fingers(app, "touchStart", card)
        fingers(app, "touchStart", card, (card[0] + 90, card[1]))
        for step in range(8):
            fingers(app, "touchMove", (card[0] - step * 6, card[1]), (card[0] + 90 + step * 6, card[1]))
        fingers(app, "touchEnd")
        time.sleep(0.3)
        zoomed = camera(app)
        check(zoomed[2] > after[2] * 1.3, f"two fingers should zoom the board: {after} to {zoomed}")
        check(app.js("[thinkNode('c1').x, thinkNode('c1').y]") == spot, "a pinch that starts on a card should not move the card")
        check(app.js("!THINK.drag && !THINK.fingers.size"), "nothing should stay held after the fingers lift")
    finally:
        touch(app, False)


def test_a_phone_shows_new_cards_and_every_button(app):
    app.fresh()
    touch(app, True)
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True})
    try:
        app.wait("document.documentElement.classList.contains('phone')", 5, "the phone view")
        app.js("modeSet('think')")
        app.wait("THINK.board && THINK.fitted && document.querySelectorAll('#think .tk-card').length", 10, "the board")
        time.sleep(0.8)
        go = app.js("(() => { const r = document.querySelector('#think .tk-go').getBoundingClientRect(); return [r.left, innerWidth - r.right]; })()")
        check(min(go) >= 0, f"the draft button should be on the screen: {go}")
        app.js("thinkQuick('note', thinkClaims().length ? thinkClaims()[0].id : null)")
        time.sleep(1.2)
        spot = app.js("(() => { const r = thinkCardEl(THINK.sel).getBoundingClientRect(); const rail = THINK.rail.getBoundingClientRect(); return [r.left, innerWidth - r.right, r.top - rail.bottom]; })()")
        check(min(spot) >= 0, f"a new card should be in sight under the tools: {spot}")
        app.js("thinkEndEdit()")
    finally:
        touch(app, False)
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})


def test_data_cards_read_numbers_and_say_what_is_left_out(app):
    made = board()
    made["nodes"].append({"id": "d", "kind": "data", "text": "Rain", "ref": "", "x": 60, "y": 560, "parent": "c1", "rows": [[str(2000 + index), "3,5" if index else "12,7"] for index in range(11)]})
    open_board(app, made)
    read = app.js("['3,5', '1,234', '\\u22124', '42%', 'many'].map(thinkNumber)")
    check(read == [3.5, 1234, -4, 42, None], f"numbers should read as people write them: {read}")
    shown = app.js("[...thinkCardEl('d').querySelectorAll('.tk-drow, .tk-dunit')].map((el) => el.textContent)")
    check(len(shown) == 9 and shown[-1] == "+3", f"the card should say how many rows it leaves out: {shown}")


TESTS = [
    test_a_damaged_card_never_costs_the_board,
    test_a_growing_card_never_pushes_the_tools_away,
    test_a_draft_keeps_maths_and_repeats_no_heading,
    test_a_claim_that_is_a_subheading_is_not_added_twice,
    test_shortcuts_work_on_an_arabic_keyboard,
    test_choosing_a_word_with_enter_does_not_close_the_card,
    test_fingers_move_and_zoom_the_board,
    test_a_phone_shows_new_cards_and_every_button,
    test_data_cards_read_numbers_and_say_what_is_left_out,
]


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    only = sys.argv[1:]
    chosen = [test for test in TESTS if not only or any(word in test.__name__ for word in only)]
    failed = []
    app = None
    try:
        for test in chosen:
            began = time.time()
            try:
                if test.__code__.co_argcount:
                    app = app or App()
                    test(app)
                else:
                    test()
                print(f"  pass  {test.__name__[5:]}  ({time.time() - began:.1f}s)", flush=True)
            except Exception as error:
                failed.append(test.__name__)
                detail = str(error) if isinstance(error, AssertionError) else traceback.format_exc(limit=3)
                print(f"  FAIL  {test.__name__[5:]}  {detail}", flush=True)
    finally:
        if app:
            app.close()
    print(f"{len(chosen) - len(failed)} passed, {len(failed)} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

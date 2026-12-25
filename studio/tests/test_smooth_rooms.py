import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent.parent / "engine"))

from e2e import App, check
from hands import CTRL, SHIFT, key
from test_smooth import click, nodes, open_maths, restyled
from test_write_trust import trace

OPEN_ROW = "[...document.querySelectorAll('.menu:not(.leaving) button, .fmenu:not(.leaving) button')].filter((row) => row.offsetHeight)"


def passes(app, run, share, wait=1.0):
    whole = nodes(app)

    def go():
        run()
        time.sleep(wait)

    counts = [event.get("args", {}).get("elementCount", 0) for event in trace(app, go) if event.get("name") == "UpdateLayoutTree" and event.get("ph") in ("X", "B")]
    return [count for count in counts if count > whole * share]


def pointer(app, x, y):
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})


def hold_the_print(app):
    app.js("window.__api = window.__api || api; api = function (path, ...rest) { return path === '/api/render' ? new Promise(() => {}) : __api(path, ...rest); }; 0")


def free_the_print(app):
    app.js("api = window.__api || api; S.building = false; schedule(0); 0")
    app.settled(60)


def settings_keys():
    text = (HERE.parent.parent / "engine" / "build.py").read_text(encoding="utf-8")
    body = text[text.index("def studio_build") :]
    return re.findall(r'"([\w-]+)"', re.search(r'"settings": \{.*?for key in \((.*?)\)\s*\}', body, re.S).group(1))


def test_a_design_is_read_like_the_engine_reads_it(app):
    from lib.parse import DEFAULTS, LOOKS

    app.fresh()
    keys = settings_keys()
    check(len(keys) > 20, f"the engine should name its settings: {keys}")
    for look in ["", *LOOKS]:
        for own in ({}, {"font-size": "13", "margins": "2.5 cm", "heading-style": "plain"}, {"line-spacing": "2", "accent": "#aa3344", "cover": "yes"}):
            head = {"title": "Example", **({"look": look} if look else {}), **own}
            wanted = {name: str({**DEFAULTS, **LOOKS.get(look, {}), **own}.get(name, "")) for name in keys}
            if own.get("margins"):
                wanted["margins"] = "25"
            source = "\n".join(f"{name}: {value}" for name, value in head.items()) + "\n---\n\n# One\n\nWords.\n"
            got = app.js(f"designRead({json.dumps(source)}).values")
            check(got == wanted, f"look {look!r} with {own}: {({k: (wanted[k], got.get(k)) for k in wanted if wanted[k] != got.get(k)})}, extra {set(got) - set(wanted)}")


def test_the_page_follows_a_design_choice_before_the_print(app):
    app.fresh()
    app.settled(60)
    hold_the_print(app)
    try:
        click(app, "#designBtn")
        time.sleep(1.2)
        look = "[FLOW.root.style.cssText, document.getElementById('flow-look').textContent, getComputedStyle(document.querySelector('.flow-doc p')).font].join('|')"
        choose = lambda finder: app.js(f"(() => {{ const node = {finder}; node.scrollIntoView({{ block: 'nearest' }}); node.setAttribute('data-press', ''); return 0; }})()") or click(app, "[data-press]") or app.js("document.querySelectorAll('[data-press]').forEach((node) => node.removeAttribute('data-press')); 0")
        row = "document.querySelectorAll('#set-page-page .set-row')"
        tiles = "document.querySelectorAll('#set-page-page .set-row.stack')"
        steps = [
            ("a look", [f"{tiles}[0].querySelectorAll('button')[2]"]),
            ("margins", [f"{tiles}[1].querySelectorAll('button')[2]"]),
            ("line spacing", [f"{row}[2].querySelector('button')", f"{OPEN_ROW}[4]"]),
            ("text size", [f"{row}[1].querySelectorAll('button')[1]", f"{OPEN_ROW}[7]"]),
        ]
        for name, presses in steps:
            before = app.js(look)
            for finder in presses:
                time.sleep(0.5)
                choose(finder)
            app.wait(f"{look} !== {json.dumps(before)}", 2, f"the page to follow {name} while the print is still busy")
        before = app.js(look)
        app.js("undo(-1); 0")
        app.wait(f"{look} !== {json.dumps(before)}", 2, "the page to follow an undo of the last choice")
    finally:
        free_the_print(app)
    check(app.js("JSON.stringify(S.settings) === JSON.stringify(S.design.values)"), "the print should agree with what the page already showed")
    app.js("closeSettings(); 0")


def test_a_theme_change_restyles_the_document_once(app):
    open_maths(app)
    app.js("openAppSettings(); 0")
    time.sleep(1.2)
    before = app.js("UI.theme")
    full = passes(app, lambda: click(app, "#set-page-appearance .themes .theme:nth-of-type(2)"), 0.6, 1.8)
    check(app.js("document.documentElement.dataset.theme") != before, "the theme should have changed")
    app.js(f"themePick({json.dumps(before)}); 0")
    time.sleep(1.4)
    app.js("closeSettings(); 0")
    check(len(full) <= 1, f"one theme change should restyle the whole document once, not {len(full)} times: {full}. A ::selection rule on :root makes every view transition do it twice more")


def test_the_interface_size_glides_without_the_document(app):
    open_maths(app)
    now = app.js("UI.size")
    full = passes(app, lambda: app.js("tweenSize(1.25); 0"), 0.6, 1.0)
    left = app.js("FLOW.editor.view.dom.style.getPropertyValue('--ui')")
    app.js(f"tweenSize({now}); 0")
    time.sleep(0.8)
    check(len(full) <= 1, f"while the size glides only the tools should restyle, the document went along {len(full)} times: {full}. SIZE_VARS in ui.js must name every variable made from --ui that the document inherits, and body must set each of them")
    check(left == "", f"the document should take the new size at the end, it kept {left}")
    check(app.js("getComputedStyle(FLOW.editor.view.dom).getPropertyValue('--ui')") == app.js("getComputedStyle(document.documentElement).getPropertyValue('--ui')"), "the document should know the same size as the app")


def test_focus_mode_dims_without_restyling_the_words(app):
    open_maths(app)
    whole = nodes(app)
    key(app, "f", CTRL | SHIFT)
    time.sleep(1.2)
    check(app.js("document.documentElement.classList.contains('focus-mode')"), "focus mode should be on")
    seen = app.js("[getComputedStyle(document.querySelector('#scroll')).backgroundColor, getComputedStyle(document.querySelector('#scroll'), '::-webkit-scrollbar-thumb').backgroundColor, getComputedStyle([...document.querySelectorAll('.flow-doc > p')].find((node) => !node.classList.contains('focus-now'))).opacity]")
    key(app, "Escape")
    time.sleep(1.2)
    check(seen == ["rgb(251, 250, 247)", "rgba(20, 24, 40, 0.22)", "0.34"], f"focus mode should look as before: {seen}")
    flip = "document.documentElement.classList.toggle('focus-mode'); document.body.offsetHeight"
    count = restyled(app, lambda: app.js(f"{flip}; {flip}; 0"), 0.1)
    check(count < whole * 0.4, f"focus mode on and off restyled {count} elements of a document with {whole}")


def test_the_still_mark_stays_in_its_room(app):
    open_maths(app)
    pointer(app, 640, 300)
    pointer(app, 646, 304)
    app.wait("!document.documentElement.hasAttribute('data-hover-still') && !document.querySelector('[data-hover-still-here]')", 3, "a real move to wake hover")
    count = restyled(app, lambda: app.js("stillSet(true, document.querySelector('#dock button')); document.body.offsetHeight; stillSet(false); document.body.offsetHeight; 0"), 0.1)
    check(count < 260, f"holding hover back over the dock restyled {count} elements, it should only touch the dock")
    held = app.js("(() => { stillSet(true, document.querySelector('#dock button')); const first = document.querySelector('[data-hover-still-here]').id; stillPlace(document.querySelector('#bar button')); const next = [...document.querySelectorAll('[data-hover-still-here]')].map((node) => node.id); stillSet(false); return [first, next, document.querySelectorAll('[data-hover-still-here]').length]; })()")
    check(held == ["dock", ["bar"], 0], f"the mark should follow what lies under the pointer and leave with it: {held}")


def test_scrolling_past_a_lit_button_searches_for_nothing(app):
    open_maths(app)
    box = app.js("(() => { const box = document.querySelector('#checkBtn').getBoundingClientRect(); return [box.left + box.width / 2, box.top + box.height / 2]; })()")
    for name, on in (("Print view", "false"), ("Edit", "true")):
        app.js(f"flowShow({on}); 0")
        time.sleep(0.8)
        pointer(app, box[0] - 6, box[1])
        pointer(app, *box)
        app.wait("FEEL.item === document.querySelector('#checkBtn')", 3, "the button to light up")
        time.sleep(0.4)
        app.js("(() => { window.__looks = 0; const look = document.elementFromPoint; document.elementFromPoint = function () { __looks += 1; return look.apply(document, arguments); }; return 0; })()")
        app.js("(async () => { const scroll = document.querySelector('#scroll'); for (let n = 0; n < 24; n += 1) { scroll.scrollTop += 90; await new Promise((done) => requestAnimationFrame(done)); } return 0; })()")
        time.sleep(0.4)
        looks = app.js("__looks")
        app.js("delete document.elementFromPoint; 0")
        check(looks <= 12, f"24 scroll steps in {name} searched the page {looks} times for a button that never moved")
        check(app.js("FEEL.item === document.querySelector('#checkBtn')"), "the button under the pointer should stay lit")


def test_a_light_going_on_leaves_every_icon_alone(app):
    open_maths(app)
    act = "(() => { const lit = document.createElement('div'); document.body.append(lit); document.body.offsetHeight; for (let n = 0; n < 10; n += 1) { lit.classList.toggle('on'); lit.classList.toggle('shown'); document.body.offsetHeight; } lit.remove(); return 0; })()"
    count = restyled(app, lambda: app.js(act), 0.1)
    check(count < 900, f"ten lights going on and off restyled {count} elements. A rule like '.box:has(.on) svg' makes every icon in the app wait for it")


def open_board(app):
    app.fresh()
    app.settled(60)
    app.js("modeSet('think'); 0")
    app.wait("modeNow() === 'think' && !!THINK.board && document.querySelectorAll('.tk-card').length > 3", 10, "the board")
    time.sleep(1.2)


def test_a_new_card_leaves_the_others_alone(app):
    open_board(app)
    app.js("thinkRender(); window.__cards = new Map([...document.querySelectorAll('.tk-card')].map((card) => [card.dataset.id, card])); window.__items = [...document.querySelectorAll('.tk-list > .tk-item')]; 0")
    app.js("thinkCreate('note', { x: 200, y: 900 }); 0")
    time.sleep(0.6)
    kept = app.js("[[...__cards].filter(([id, card]) => document.querySelector(`.tk-card[data-id=\"${id}\"]`) !== card).length, document.querySelectorAll('.tk-card').length - __cards.size, __items.every((item) => item.isConnected), document.querySelectorAll('.tk-card.tk-sel').length]")
    check(kept == [0, 1, True, 1], f"a new card should be added beside the others, not instead of them: {kept}")
    app.js("thinkEndEdit(); 0")
    time.sleep(0.4)
    app.js("(() => { const node = thinkClaims()[1]; window.__id = node.id; thinkPush(); node.text = 'Changed words here'; node.x += 40; thinkChanged(); return 0; })()")
    time.sleep(1.2)
    said = app.js("(() => { const card = thinkCardEl(__id); const node = thinkNode(__id); return [card.querySelector('.tk-text').textContent, parseFloat(card.style.left) === node.x, [...document.querySelectorAll('.tk-card')].map((el) => el.dataset.id).join() === thinkPlacedNodes().map((one) => one.id).join()]; })()")
    check(said == ["Changed words here", True, True], f"a changed card should show its new words and place: {said}")
    app.js("thinkHistory(-1); 0")
    time.sleep(1.2)
    check(app.js("thinkCardEl(__id).querySelector('.tk-text').textContent") != "Changed words here", "undo should bring the old words back")


def test_moving_over_the_board_touches_few_things(app):
    open_board(app)
    cards = app.js("document.querySelectorAll('.tk-cards *').length")
    act = "(async () => { for (let n = 0; n < 10; n += 1) { thinkZoomTo(0.5 + n * 0.04); await new Promise((done) => requestAnimationFrame(done)); } return 0; })()"
    count = restyled(app, lambda: app.js(act), 0.8)
    check(count < cards * 4, f"ten zoom steps restyled {count} elements of a board with {cards}")
    app.js("window.__paints = 0; const paint = thinkPaintInbox; thinkPaintInbox = function () { __paints += 1; return paint.apply(this, arguments); }; thinkPick([thinkClaims()[0].id]); thinkPick([thinkClaims()[1].id]); 0")
    check(app.js("__paints") == 0 and app.js("document.querySelectorAll('.tk-card.tk-sel').length") == 1, "picking a card should only move the mark")
    app.js("modeSet('write'); 0")
    time.sleep(0.8)


STORY = """(() => { const start = Date.now() - 600000; const text = 'title: Example\\n---\\n\\n' + Array.from({ length: 90 }, (_, n) => (n % 9 ? 'Paragraph ' + n + ' has some words to read.' : '# Part ' + n)).join('\\n\\n');
  const steps = [[start, 1000, 0, 0, text, 'b']]; for (let n = 0; n < 60; n += 1) steps.push([start + 5000 + n * 4000, 800, text.length + n * 24, 0, '\\n\\nA pasted line, number ' + String(n).padStart(2, '0') + '.', 'p']);
  const points = Array.from({ length: 40 }, (_, n) => [start + n * 7000, 100 + n * 8]);
  PROOF.data = { ...(PROOF.data || {}), points, sessions: [{ start, end: start + 280000, words: 300 }], milestones: [] };
  window.__story = { steps, from: start }; return 0; })()"""


def test_playback_opens_in_small_pieces(app):
    open_maths(app)
    app.js("modeSet('proof'); 0")
    app.wait("!!PROOF.root && !!PROOF.data", 10, "Proof")
    time.sleep(1)
    app.js(STORY)
    app.js("""(() => { window.__real = api; api = (path, ...rest) => (path === '/api/record_story' ? Promise.resolve(__story) : __real(path, ...rest)); window.__made = []; const paint = pbPaint; pbPaint = function () { const was = PB.blocks.length; paint.apply(this, arguments); __made.push(PB.blocks.length - was); };
      pbOpen(PROOF.data.sessions[0].start + 270000); return 0; })()""")
    app.wait("!!PB.root && !PB.part && PB.blocks.length > 80", 8, "the whole text")
    app.wait("PB.rows.length === PB.moments.length", 5, "the whole list")
    made = app.js("__made")
    check(max(made) <= 24, f"no frame should build more than a few blocks: {made}")
    same = app.js("[PB.doc.children.length === PB.blocks.length, PB.blocks.every((block, n) => PB.doc.children[n] === block.el), PB.listEl.children.length === PB.moments.length, PB.moments.length > 50, PB.side.querySelector('.pb-total').textContent === String(PB.moments.length), PB.doc.querySelector('.pb-at') === PB.at]")
    check(all(same), f"the text and the list should be whole and in order: {same}")
    box = app.js("(() => { const box = PB.track.getBoundingClientRect(); return [box.left, box.top + 20, box.width]; })()")
    app.js("pbPlay(false); window.__tips = 0; const tip = pbTip; pbTip = function () { __tips += 1; return tip.apply(this, arguments); }; 0")
    app.js(f"for (let n = 0; n < 30; n += 1) PB.track.dispatchEvent(new PointerEvent('pointermove', {{ clientX: {box[0]} + 40 + n * 6, clientY: {box[1]}, bubbles: true }})); 0")
    time.sleep(0.4)
    check(app.js("__tips") == 1 and app.js("PB.tipEl.classList.contains('on')"), "many moves in one frame should draw the bubble once")
    app.js("api = __real; pbClose(); modeSet('write'); 0")
    time.sleep(0.8)


def sources_text(count, start=0):
    names = "Adams Baker Clarke Dixon Evans Foster Grant Hughes Irwin Jones".split()
    return "\n\n".join(f"@list{n}\ntype: book\nauthor: {names[n % 10]}, {chr(65 + n % 26)}.\ntitle: Example title number {n} about towns\nyear: {1950 + n % 70}\npublisher: Example Press" for n in range(start, start + count))


def test_two_hundred_sources_stay_light(app):
    app.fresh()
    app.settled(60)
    app.js(f"restoreSource(S.source.replace(':::sources\\n', () => ':::sources\\n' + {json.dumps(sources_text(200))} + '\\n\\n')); 0")
    time.sleep(1)
    app.settled(120)
    click(app, "#sourcesBtn")
    app.wait("document.querySelectorAll('.srcs-list > .srcs-card').length > 200", 5, "the list")
    time.sleep(0.8)
    far = app.js("(() => { const cards = [...document.querySelectorAll('.srcs-list > .srcs-card')]; const seen = (card) => card.firstElementChild.checkVisibility({ contentVisibilityAuto: true }); return [seen(cards[0]), seen(cards[cards.length - 1]), cards.length]; })()")
    check(far[:2] == [True, False], f"cards far below should wait until they are scrolled to: {far}")
    size = "[document.querySelector('#panel').offsetHeight, document.querySelector('.srcs-view').classList.contains('steady')]"
    app.wait("document.querySelector('.srcs-view').classList.contains('steady')", 3, "the full list to keep its own height")
    tall = app.js(size)
    app.browser.send("Performance.enable")
    layouts = lambda: next(item["value"] for item in app.browser.send("Performance.getMetrics")["metrics"] if item["name"] == "LayoutCount")
    order = "[...document.querySelectorAll('.srcs-list > .srcs-card:not(.leaving)')].map((card) => card.dataset.key).join() === srcShown(srcBook().rows).map((row) => row.key).join()"
    click(app, ".srcs-find")
    for typed in ("1", "7", "3", "Backspace", "Backspace", "Backspace"):
        before = layouts()
        app.js(f"(() => {{ const find = document.querySelector('.srcs-find'); find.value = {json.dumps(typed)} === 'Backspace' ? find.value.slice(0, -1) : find.value + {json.dumps(typed)}; find.dispatchEvent(new Event('input')); return 0; }})()")
        count = layouts() - before
        check(count <= 14, f"one letter in the search forced {count} layouts")
        time.sleep(0.5)
        check(app.js(order), f"the list should show the right sources in order after {typed}")
        if typed == "3":
            time.sleep(0.4)
            low = app.js(size)
            check(low[0] < tall[0] and not low[1], f"the panel should shrink around a few results: {tall} -> {low}")
    app.wait("document.querySelector('.srcs-view').classList.contains('steady')", 3, "the full list again")
    check(app.js(size) == tall, f"the panel should come back to its height: {tall} -> {app.js(size)}")
    app.js("srcUpdateEntry('list3', { ...srcFieldsOf(srcFind('list3').item), author: 'Zimmer, Q.' }); srcHomeSync(); 0")
    time.sleep(0.8)
    check(app.js(order) and app.js("document.querySelector('.srcs-list').lastElementChild.dataset.key") == "list3", "a renamed author should move to the new place")


def test_a_long_list_is_added_in_one_go(app):
    app.fresh()
    app.settled(60)
    before = app.js("Object.keys(srcEntries()).length")
    bib = "\n\n".join(f"@book{{many{n}, title={{Listed book {n}}}, author={{Writer, A.}}, year={{{1900 + n}}}, publisher={{House}}}}" for n in range(90))
    app.js(f"window.__list = srcReadMany({json.dumps(bib)}).map((item) => item.fields); window.__reads = 0; const read = lines; lines = function () {{ __reads += 1; return read.apply(this, arguments); }}; 0")
    keys = app.js("srcPutMany([...__list, __list[4], { ...__list[5], title: 'Another', year: '2020' }]).map((one) => [one.key, one.existed])")
    reads = app.js("__reads")
    check(len({name for name, _ in keys}) >= 91, f"every source should get its own key: {len(keys)}")
    check(reads <= 24, f"adding 90 sources split the document {reads} times")
    after = app.js("Object.keys(srcEntries()).length")
    check(after == before + sum(1 for _, existed in keys if not existed), f"all of them should be in the document: {before} -> {after}")
    check(app.js("srcTwin(__list[7]) !== '' && srcTwin({ title: 'Nowhere to be found', year: '1999' }) === ''"), "a source that is there already should be known")
    app.js("undo(0); 0")


def test_the_font_list_loads_what_it_shows(app):
    app.fresh()
    click(app, "#designBtn")
    time.sleep(1.2)
    app.js("document.querySelectorAll('#set-page-page .set-row')[1].querySelector('button').click(); 0")
    app.wait("document.querySelectorAll('.fpop-item').length > 20", 15, "the font list")
    time.sleep(0.6)
    seen = app.js("(() => { const rows = [...document.querySelectorAll('.fpop-item')]; const on = (row) => row.firstElementChild.checkVisibility({ contentVisibilityAuto: true }); return [rows.length, rows.filter(on).length, on(rows[0]), rows.every((row) => row.offsetHeight === rows[0].offsetHeight)]; })()")
    app.js("closeFontPop(); closeSettings(); 0")
    check(seen[2] and seen[1] < seen[0], f"only the fonts in view should be drawn: {seen}")
    check(seen[3], f"rows out of view should keep their height: {seen}")


def test_the_cover_designer_is_drawn_once(app):
    app.fresh()
    app.settled(60)
    app.js("openCover(); 0")
    time.sleep(1.2)
    app.js("window.__drawn = 0; const draw = cvDrawPage; cvDrawPage = function () { __drawn += 1; return draw.apply(this, arguments); }; 0")
    click(app, "#set-page-cover .set-wide")
    app.wait("typeof CV !== 'undefined' && CV.mode === 'page' && document.querySelectorAll('.cover-layer .cvb').length > 0", 6, "the cover designer")
    drawn = app.js("__drawn")
    app.js("cvExitPage(); 0")
    app.wait("FLOW.on && !CV.mode", 5, "the way back to Write")
    check(drawn == 1, f"opening the designer drew the cover {drawn} times")


TESTS = [
    test_a_theme_change_restyles_the_document_once,
    test_the_interface_size_glides_without_the_document,
    test_focus_mode_dims_without_restyling_the_words,
    test_the_still_mark_stays_in_its_room,
    test_scrolling_past_a_lit_button_searches_for_nothing,
    test_a_light_going_on_leaves_every_icon_alone,
    test_a_new_card_leaves_the_others_alone,
    test_moving_over_the_board_touches_few_things,
    test_playback_opens_in_small_pieces,
    test_a_design_is_read_like_the_engine_reads_it,
    test_the_page_follows_a_design_choice_before_the_print,
    test_two_hundred_sources_stay_light,
    test_a_long_list_is_added_in_one_go,
    test_the_font_list_loads_what_it_shows,
    test_the_cover_designer_is_drawn_once,
]


def main():
    only = sys.argv[1:]
    app = App()
    failed = 0
    chosen = [test for test in TESTS if not only or any(word in test.__name__ for word in only)]
    try:
        for test in chosen:
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{len(chosen) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

import json
import re
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check
from hands import CTRL, key, write
from test_smooth import click, nodes, open_maths, restyled

STUDIO = Path(__file__).resolve().parent.parent

TABLE = [":::table", "id: steps", "caption: Steps.", "---", "| Name | First | Second | Third |", "|---|---|---|---|", *(f"| Row {n} | {n * 1.5} | {n * n} | word {n} |" for n in range(1, 9)), ":::"]

TOPS = """(() => { const top = FLOW.sheet.getBoundingClientRect().top; const zoom = flowSeenZoom(); return [...FLOW.editor.view.dom.children].map((node) => Math.round((node.getBoundingClientRect().top - top) / zoom)); })()"""

COUNT_FITS = """(() => { window.__fits = []; if (window.__fitted) return 0; window.__fitted = true; const base = flowFitPagesNow; flowFitPagesNow = function (typing, grown) { __fits.push(typing ? 'part' : grown ? 'below' : 'whole'); return base.apply(this, arguments); }; return 0; })()"""


def mouse(app, kind, x, y, **more):
    app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, **more})


def press(app, x, y):
    mouse(app, "mouseMoved", x, y)
    mouse(app, "mousePressed", x, y, button="left", buttons=1, clickCount=1)


def held(app, x, y):
    mouse(app, "mouseMoved", x, y, button="left", buttons=1)


def release(app, x, y):
    mouse(app, "mouseReleased", x, y, button="left", clickCount=1)


def paragraph(app, top=300):
    app.js("window.__long = [...document.querySelectorAll('.flow-doc > p')].find((node) => node.textContent.startsWith('Early mechanised')); 0")
    app.js(f"(() => {{ const scroll = document.querySelector('#scroll'); scroll.scrollTop += __long.getBoundingClientRect().top - scroll.getBoundingClientRect().top - {top}; return 0; }})()")
    time.sleep(0.8)
    return app.js("(() => { const box = __long.getBoundingClientRect(); return [box.left, box.top, box.width, box.height]; })()")


def grip(app):
    left, top, width, _ = paragraph(app)
    mouse(app, "mouseMoved", left + width / 2, top + 18)
    time.sleep(0.4)
    mouse(app, "mouseMoved", left + width / 2, top + 12)
    time.sleep(0.4)
    return app.js("(() => { const box = document.querySelector('.fh-grip').getBoundingClientRect(); return [box.left + box.width / 2, box.top + box.height / 2]; })()")


def table_open(app):
    app.caret_to_paragraph("Early mechanised")
    app.js(f"flowInsertBlocks({json.dumps(TABLE)}, 'table'); 0")
    app.wait("!!SHEET.root && SHEET.root.isConnected && document.querySelectorAll('.sheet-table td').length > 30", 20, "the table editor")
    app.settled(120)
    time.sleep(1)


def put_back(app, source):
    app.js("closeSheet(); closePanel(); flowPopClose(); 0")
    for _ in range(40):
        if app.js("S.source") == source:
            break
        app.js("FLOW.editor.commands.undo(); 0")
        time.sleep(0.05)
    app.settled(120)


def layouts(app):
    app.browser.send("Performance.enable")
    return next(item["value"] for item in app.browser.send("Performance.getMetrics")["metrics"] if item["name"] == "LayoutCount")


def test_no_function_is_written_twice(app):
    homes = {}
    for path in sorted(STUDIO.glob("*.js")):
        for name in re.findall(r"^(?:async )?function (\w+)", path.read_text(encoding="utf-8"), re.M):
            homes.setdefault(name, []).append(path.name)
    twice = {name: files for name, files in homes.items() if len(files) > 1}
    check(not twice, f"the later of two functions with one name silently replaces the first: {twice}")


def test_a_quotation_mark_in_a_cell_is_no_problem(app):
    open_maths(app)
    source = app.js("S.source")
    app.js("window.__cellErrors = []; window.addEventListener('error', (event) => __cellErrors.push(String(event.message))); 0")
    app.caret_to_paragraph("Early mechanised")
    app.js("""flowInsertBlocks([':::table', '---', '| Name | Value |', '|---|---|', '| a "big" one | 1 |', '| two | 2 |', ':::'], 'table'); 0""")
    app.wait("!!SHEET.root && document.querySelectorAll('.sheet-table td').length === 6", 20, "the table editor")
    time.sleep(1)
    click(app, '.sheet-table td[data-r="2"][data-c="0"]')
    time.sleep(0.4)
    key(app, "Enter")
    time.sleep(1)
    rows = app.js("document.querySelectorAll('.sheet-table td[data-c=\"0\"]').length")
    errors = app.js("__cellErrors")
    put_back(app, source)
    check(rows == 4, f"Enter in the last row should add a row, the table has {rows}")
    check(not errors, f"the page threw {errors}")


def test_a_wide_table_fits_the_page_while_you_edit(app):
    open_maths(app)
    source = app.js("S.source")
    app.caret_to_paragraph("Early mechanised")
    long = ["1.23456789012345678901234", "2.23456789012345678901234", "3.23456789012345678901234", "4.23456789012345678901234", "5.23456789012345678901234"]
    app.js(f"flowInsertBlocks({json.dumps([':::table', '---', '| a | b | c | d | e |', '|---|---|---|---|---|', '| ' + ' | '.join(long) + ' |', '| ' + ' | '.join(long) + ' |', ':::'])}, 'table'); 0")
    app.wait("!!SHEET.root && document.querySelectorAll('.sheet-table td').length === 15", 20, "the table editor")
    time.sleep(1.2)
    seen = app.js("(() => { const table = document.querySelector('.sheet-table').getBoundingClientRect(); const page = FLOW.editor.view.dom.getBoundingClientRect(); return [table.right, page.right, SHEET.root.classList.contains('squeezed')]; })()")
    put_back(app, source)
    check(seen[2], "long numbers should make the letters of the table smaller")
    check(seen[0] <= seen[1] + 24, f"the table should stay on the page: it ends at {seen[0]}, the text at {seen[1]}")


def test_waking_the_hover_leaves_the_page_alone(app):
    open_maths(app)
    whole = nodes(app)
    flip = "document.documentElement.toggleAttribute('data-hover-still')"
    count = restyled(app, lambda: app.js(f"{flip}; document.body.offsetHeight; {flip}; document.body.offsetHeight; 0"), 0.1)
    check(count < whole * 0.4, f"moving the mouse after a rest restyles {count} elements of a page with {whole}")
    wide = app.js(
        """(() => { const cut = (text, marks) => { const out = []; let depth = 0; let from = 0; for (let at = 0; at < text.length; at += 1) { const char = text[at]; if (char === '(' || char === '[') depth += 1; else if (char === ')' || char === ']') depth -= 1; else if (!depth && marks.includes(char)) { out.push(text.slice(from, at).trim()); from = at + 1; } } out.push(text.slice(from).trim()); return out.filter(Boolean); };
        const out = []; const walk = (rules) => [...rules].forEach((rule) => { if (rule.selectorText && rule.selectorText.includes(':hover')) cut(rule.selectorText, ',').forEach((part) => { if (part.includes(':hover') && /^(span|p|div|em|strong|a|li|\\*)$/.test(cut(part, ' >+~').pop())) out.push(part.slice(0, 160)); }); if (rule.cssRules && !rule.selectorText) walk(rule.cssRules); });
        [...document.styleSheets].forEach((sheet) => { try { walk(sheet.cssRules); } catch (error) { return; } }); return out; })()"""
    )
    check(not wide, f"a hover rule that ends in a bare tag touches every such tag of the page. Give that part a class: {wide}")


def test_dragging_a_block_leaves_the_page_alone(app):
    open_maths(app)
    whole = nodes(app)
    source = app.js("S.source")
    x, y = grip(app)
    seen = {}

    def drag():
        press(app, x, y)
        time.sleep(0.1)
        for step in range(1, 21):
            held(app, x + step, y + step * 20)
            time.sleep(0.02)
        time.sleep(0.3)
        seen["cover"] = app.js("(() => { const cover = document.querySelector('.grab-cover'); return cover ? [getComputedStyle(cover).cursor, document.elementFromPoint(400, 400) === cover, !!FLOW.blockDrag && FLOW.blockDrag.live] : null; })()")
        release(app, x + 20, y + 400)

    count = restyled(app, drag, 1.0)
    left = app.js("[!!document.querySelector('.grab-cover'), !!FLOW.blockDrag, document.body.classList.contains('feel-dragging')]")
    moved = app.js("S.source") != source
    put_back(app, source)
    check(seen["cover"] == ["grabbing", True, True], f"a dragged block should show the closed hand everywhere: {seen['cover']}")
    check(left == [False, False, False], f"nothing of the drag should stay behind: {left}")
    check(moved, "the paragraph should have moved")
    check(count < whole * 0.6, f"dragging one paragraph restyled {count} elements of a page with {whole}")


def test_the_wheel_works_while_you_drag(app):
    open_maths(app)
    source = app.js("S.source")
    x, y = grip(app)
    press(app, x, y)
    for step in range(1, 9):
        held(app, x + step, y + step * 8)
        time.sleep(0.02)
    time.sleep(0.2)
    before = app.js("document.querySelector('#scroll').scrollTop")
    mouse(app, "mouseWheel", x + 8, y + 64, deltaX=0, deltaY=240, button="left", buttons=1)
    time.sleep(0.8)
    after = app.js("document.querySelector('#scroll').scrollTop")
    app.browser.key("Escape")
    time.sleep(0.8)
    release(app, x + 8, y + 64)
    time.sleep(0.3)
    kept = app.js("[S.source, !!document.querySelector('.grab-cover')]")
    check(after - before > 120, f"turning the wheel should scroll the page under a dragged block: {before} -> {after}")
    check(kept == [source, False], "Escape should put the block back and end the drag")


def test_selecting_words_searches_the_page_once_a_move(app):
    open_maths(app)
    left, top, width, height = paragraph(app)
    check(height > 90, f"the paragraph should have some lines, it is {height} high")
    app.js(
        """(() => { window.__searches = 0; window.__native = window.__native || {}; ['elementFromPoint', 'elementsFromPoint', 'caretPositionFromPoint', 'caretRangeFromPoint'].forEach((name) => { const base = Document.prototype[name]; if (!base) return; document[name] = function () { __searches += 1; return base.apply(document, arguments); }; }); return 0; })()"""
    )
    press(app, left + 40, top + 14)
    time.sleep(0.15)
    app.js("__searches = 0; 0")
    moves = 30
    for step in range(moves):
        held(app, left + 60 + step * (width - 160) / moves, top + 14 + step * (height - 30) / moves)
        time.sleep(0.03)
    time.sleep(0.2)
    searches = app.js("__searches")
    release(app, left + width - 100, top + height - 16)
    time.sleep(0.4)
    painted = app.js("[FLOW.editor.state.selection.empty, SWIPE.flow.lines.length]")
    app.js("['elementFromPoint', 'elementsFromPoint', 'caretPositionFromPoint', 'caretRangeFromPoint'].forEach((name) => delete document[name]); FLOW.editor.commands.setTextSelection(3); 0")
    check(painted[0] is False and painted[1] >= 3, f"the words should be selected and painted: {painted}")
    check(searches <= moves * 3, f"{moves} moves of a selection searched the page {searches} times")


def test_the_painted_selection_ends_where_it_did(app):
    open_maths(app)
    paragraph(app)
    wrong = app.js(
        """(() => { const view = FLOW.editor.view; const at = view.posAtDOM(__long, 0); const out = []; const slow = swipeBeside;
        for (const [from, to] of [[3, 9], [5, 40], [12, 160], [0, 220], [7, 8], [30, 31]]) { FLOW.editor.commands.setTextSelection({ from: at + from, to: at + to }); const quick = swipeFlowGoals(view, view.state.selection); swipeBeside = (...parts) => parts[parts.length - 1]; const full = swipeFlowGoals(view, view.state.selection); swipeBeside = slow;
          const same = quick.length === full.length && quick.every((line, n) => Math.abs(line.l - full[n].l) < 0.05 && Math.abs(line.r - full[n].r) < 0.05); if (!same) out.push([from, to, quick.map((line) => [line.l, line.r]), full.map((line) => [line.l, line.r])]); }
        FLOW.editor.commands.setTextSelection(3); return out; })()"""
    )
    check(not wrong, f"the edges of the selection moved: {wrong}")


def test_the_press_on_a_block_shows_before_its_panel(app):
    open_maths(app)
    app.js("closePanel(); FLOW.editor.commands.setTextSelection(3); window.__order = []; if (!window.__openWatched) { window.__openWatched = true; const base = openPanel; openPanel = function () { __order.push([window.__frames, !!document.querySelector('.fb.on')]); return base.apply(this, arguments); }; window.__frames = 0; const tick = () => { __frames += 1; requestAnimationFrame(tick); }; window.addEventListener('pointerdown', () => { __frames = 0; }, true); requestAnimationFrame(tick); } 0")
    app.js("(() => { const block = [...document.querySelectorAll('.flow-doc > .fb')].find((node) => node.offsetHeight > 60); const scroll = document.querySelector('#scroll'); scroll.scrollTop += block.getBoundingClientRect().top - scroll.getBoundingClientRect().top - 260; window.__block = block; return 0; })()")
    time.sleep(0.8)
    x, y = app.js("(() => { const box = __block.getBoundingClientRect(); return [box.left + box.width / 2, box.top + Math.min(box.height / 2, 120)]; })()")
    press(app, x, y)
    release(app, x, y)
    app.wait("!!S.panel && !document.querySelector('#panel').hidden", 10, "the settings of the block")
    order = app.js("__order")
    app.js("closePanel(); FLOW.editor.commands.setTextSelection(3); 0")
    click(app, "#fbar .fpick.addmenu")
    time.sleep(0.6)
    app.browser.key("Escape")
    time.sleep(0.6)
    press(app, x, y)
    release(app, x, y)
    time.sleep(1)
    again = app.js("!!S.panel")
    app.js("closePanel(); FLOW.editor.commands.setTextSelection(3); 0")
    check(len(order) == 1 and order[0][0] >= 1 and order[0][1], f"the ring should be painted before the panel is built: {order}")
    check(again, "a press on a block should open its settings after a button of the toolbar was used too")


def test_a_key_right_after_the_press_waits_for_the_panel(app):
    open_maths(app)
    app.js("closePanel(); FLOW.editor.commands.setTextSelection(3); 0")
    source = app.js("S.source")
    seen = app.js(
        """(() => { const block = [...document.querySelectorAll('.flow-doc > .fb')].find((node) => node.offsetHeight > 60); block.dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true, button: 0 })); const soon = !!S.panel; window.dispatchEvent(new KeyboardEvent('keydown', { key: 'Shift' })); return [soon, !!S.panel]; })()"""
    )
    time.sleep(0.5)
    opened = app.js("[!!S.panel, S.source]")
    app.js("closePanel(); FLOW.editor.commands.setTextSelection(3); 0")
    check(seen == [False, True], f"a key should open the waiting panel first: {seen}")
    check(opened == [True, source], "the panel should stay open and the text untouched")


def test_letters_right_after_the_press_go_in_the_cell(app):
    open_maths(app)
    source = app.js("S.source")
    table_open(app)
    app.js("SHEET.root.scrollIntoView({ block: 'center', behavior: 'instant' }); 0")
    time.sleep(0.6)
    x, y = app.js("(() => { const box = document.querySelector('.sheet-table td[data-r=\"3\"][data-c=\"3\"]').getBoundingClientRect(); return [box.left + box.width / 2, box.top + box.height / 2]; })()")
    app.js("closeSheet(); closePanel(); FLOW.editor.commands.setTextSelection(3); 0")
    time.sleep(0.8)
    press(app, x, y)
    release(app, x, y)
    write(app, "qz", 0)
    app.wait("!!SHEET.root", 10, "the table editor")
    time.sleep(1)
    rows = [row for row in app.js("S.source").split("\n") if "word" in row and ("q" in row or "z" in row)]
    words = app.js("S.source").count("qz")
    put_back(app, source)
    check(len(rows) == 1 and "qz" in rows[0] and words == 1, f"both letters should land in the pressed cell: {rows}, found {words} times")


def test_a_new_block_fits_the_pages_in_pieces(app):
    open_maths(app)
    source = app.js("S.source")
    app.caret_to_paragraph("Early mechanised")
    app.js(COUNT_FITS)
    app.js("flowInsertTemplate(TEMPLATES.find((item) => item.id === 'chart')); 0")
    time.sleep(0.35)
    early = Counter(app.js("__fits"))
    app.wait("!FLOW.fitQueued", 10, "the pages to be fitted")
    app.settled(120)
    app.wait("!FLOW.fitLoose && !FLOW.fitQueued", 20, "the last fit")
    before = app.js(TOPS)
    app.js("flowFitPages(); 0")
    after = app.js(TOPS)
    put_back(app, source)
    check(not early["whole"], f"right after inserting, only what follows the block should be fitted: {dict(early)}")
    apart = [(one, two) for one, two in zip(before, after) if abs(one - two) > 1]
    check(len(before) == len(after) and not apart, f"the pieces should end where one whole fit ends: {apart[:4]}")


def test_a_new_row_fits_only_what_follows(app):
    open_maths(app)
    source = app.js("S.source")
    table_open(app)
    app.js(COUNT_FITS)
    app.js("sheetInsert('row', 4, [4, 0]); 0")
    time.sleep(0.4)
    early = Counter(app.js("__fits"))
    app.settled(120)
    app.wait("!FLOW.fitLoose && !FLOW.fitQueued", 20, "the last fit")
    before = app.js(TOPS)
    app.js("flowFitPages(); 0")
    after = app.js(TOPS)
    put_back(app, source)
    check(early["below"] and not early["whole"], f"a growing row should fit what follows it, not the whole document: {dict(early)}")
    apart = [(one, two) for one, two in zip(before, after) if abs(one - two) > 1]
    check(len(before) == len(after) and not apart, f"the pages should end where one whole fit ends: {apart[:4]}")


def test_the_next_find_moves_two_marks(app):
    open_maths(app)
    app.js("FLOW.editor.commands.setTextSelection(3); FLOW.editor.commands.focus(null, { scrollIntoView: false }); 0")
    key(app, "f", CTRL)
    app.wait("!!FLOW.find && !FLOW.find.box.hidden", 5, "the find bar")
    write(app, "steps")
    time.sleep(0.4)
    app.js("window.__scans = 0; if (!window.__scanWatched) { window.__scanWatched = true; const base = flowFindMatches; flowFindMatches = function () { __scans += 1; return base.apply(this, arguments); }; const swap = flowReplaceInCaptions; flowReplaceInCaptions = function () { __scans += 1; return swap.apply(this, arguments); }; } 0")
    look = "(() => { const state = FLOW_FIND_KEY.getState(FLOW.editor.state); const now = [...document.querySelectorAll('.flow-doc .find-hit.now')]; return [state.index, state.matches.length, now.length, document.querySelectorAll('.flow-doc .find-hit').length, now.length ? FLOW.editor.view.posAtDOM(now[0], 0) === state.matches[state.index].from : false]; })()"
    first = app.js(look)
    for _ in range(3):
        key(app, "Enter")
        time.sleep(0.3)
    third = app.js(look)
    scans = app.js("__scans")
    key(app, "Escape")
    time.sleep(0.6)
    gone = app.js("document.querySelectorAll('.flow-doc .find-hit').length")
    check(first[1] > 40 and first[2:] == [1, first[1], True], f"every hit should be marked and one of them be the current one: {first}")
    check(third[0] == first[0] + 3 and third[1:] == first[1:], f"three steps should move the current mark three hits on: {first} -> {third}")
    check(scans == 0, f"stepping through the hits read the whole document {scans} times")
    check(gone == 0, f"closing should clear the marks, {gone} stayed")


def test_a_slider_changes_only_its_block(app):
    open_maths(app)
    source = app.js("S.source")
    app.caret_to_paragraph("Early mechanised")
    app.js("flowInsertBlocks([':::chart', 'type: line', 'x: x', '---', '| x | y |', '|---|---|', '| 1 | 2 |', '| 2 | 4 |', ':::'], 'chart'); 0")
    app.wait("!!S.panel && !!document.querySelector('#panel input[type=range]')", 20, "the settings of the chart")
    app.settled(120)
    inserted = app.js("S.source")
    app.js("window.__splits = 0; if (!window.__splitWatched) { window.__splitWatched = true; const base = flowSplit; flowSplit = function () { __splits += 1; return base.apply(this, arguments); }; } 0")
    slide = "(() => { const range = document.querySelector('#panel input[type=range]'); __splits = 0; [80, 65, 50, 35].forEach((value) => { range.value = value; range.dispatchEvent(new Event('input', { bubbles: true })); }); return __splits; })()"
    first = app.js(slide)
    splits = app.js(slide)
    same = app.js(
        """(() => { const live = []; FLOW.editor.state.doc.forEach((node) => flowNodeLines(node).length && live.push(node)); const fresh = []; flowDocFrom(flowSplit(S.source).blocks).forEach((node) => fresh.push(node)); const map = flowAlignedMap(S.source);
        return [S.source.includes('width: 35%'), flowSerialize().source.trimEnd() === S.source.trimEnd(), live.length === fresh.length && live.every((node, n) => node.type === fresh[n].type && flowNodeLines(node).join('|') === flowNodeLines(fresh[n]).join('|')), JSON.stringify(map) === JSON.stringify(FLOW.map), FLOW.lastSource === S.source]; })()"""
    )
    app.js("closePanel(); 0")
    tries = 0
    while app.js("S.source") != inserted and tries < 12:
        app.js("FLOW.editor.commands.undo(); 0")
        tries += 1
    back = app.js("S.source") == inserted
    put_back(app, source)
    check(first <= 1, f"only the first change of a new block may take the complete way, not {first} of four steps")
    check(splits == 0, f"four steps of a slider read the whole document {splits} times")
    check(same == [True, True, True, True, True], f"the page, its lines and the text should agree after the quick change: {same}")
    check(back, "undo should take the widths back")


def test_text_fields_are_measured_together(app):
    open_maths(app)
    app.js("window.__fields = document.createElement('div'); __fields.style.cssText = 'position:fixed;left:0;top:0;width:300px'; __fields.innerHTML = Array.from({ length: 14 }, (_, n) => `<div><textarea rows=\"1\">Some words for the field number ${n} that go over the end of the line</textarea></div>`).join(''); 0")
    before = layouts(app)
    app.js("(async () => { document.body.append(__fields); for (let n = 0; n < 4; n += 1) await new Promise((done) => requestAnimationFrame(done)); return 0; })()")
    count = layouts(app) - before
    seen = app.js("[...__fields.querySelectorAll('textarea')].map((area) => { const mirror = area.nextElementSibling; return [area.dataset.nf, mirror.className.includes('nf-area-mirror'), mirror.offsetTop === area.offsetTop + area.clientTop, mirror.offsetWidth === area.clientWidth, parseFloat(area.style.height || area.offsetHeight) >= mirror.scrollHeight]; })")
    app.js("__fields.remove(); 0")
    check(all(item == ["textarea", True, True, True, True] for item in seen), f"every field should show its words: {seen}")
    check(count <= 14, f"showing 14 text fields took {count} layouts")


def test_pressing_a_column_edge_measures_the_cells_together(app):
    open_maths(app)
    source = app.js("S.source")
    table_open(app)
    x, y = app.js("(() => { const box = document.querySelector('.sheet-table td[data-r=\"2\"][data-c=\"1\"]').getBoundingClientRect(); return [box.right, box.top + box.height / 2]; })()")
    mouse(app, "mouseMoved", x, y)
    time.sleep(0.5)
    before = layouts(app)
    mouse(app, "mousePressed", x, y, button="left", buttons=1, clickCount=1)
    count = layouts(app) - before
    sizing = app.js("!!SHEET.sizing")
    held(app, x + 30, y)
    time.sleep(0.2)
    release(app, x + 30, y)
    time.sleep(0.6)
    wide = app.js("rowGet(S.panel.model, 'widths')")
    put_back(app, source)
    check(sizing and wide, f"the edge should have been dragged: {sizing}, {wide}")
    check(count <= 12, f"the press measured the cells with {count} layouts")


def test_a_menu_does_not_measure_the_side_room(app):
    open_maths(app)
    app.js("window.__rooms = 0; if (!window.__roomWatched) { window.__roomWatched = true; const base = flowRoom; flowRoom = function (glide) { if (glide) __rooms += 1; return base.apply(this, arguments); }; } 0")
    click(app, "#fbar .fpick.addmenu")
    time.sleep(0.8)
    opened = app.js("[!document.querySelector('#palette').hidden, __rooms]")
    app.browser.key("Escape")
    time.sleep(0.8)
    menu = app.js("__rooms")
    app.js("__rooms = 0; S.settingsOpen || openSettings(); 0")
    time.sleep(0.8)
    panel = app.js("__rooms")
    app.js("closeSettings(); 0")
    time.sleep(0.8)
    check(opened[0] and menu == 0, f"the Insert window should not measure the room beside the page, it did {menu} times")
    check(panel > 0, "a side panel should still make room for itself")


TESTS = [
    test_no_function_is_written_twice,
    test_a_quotation_mark_in_a_cell_is_no_problem,
    test_a_wide_table_fits_the_page_while_you_edit,
    test_waking_the_hover_leaves_the_page_alone,
    test_dragging_a_block_leaves_the_page_alone,
    test_the_wheel_works_while_you_drag,
    test_selecting_words_searches_the_page_once_a_move,
    test_the_painted_selection_ends_where_it_did,
    test_the_press_on_a_block_shows_before_its_panel,
    test_a_key_right_after_the_press_waits_for_the_panel,
    test_letters_right_after_the_press_go_in_the_cell,
    test_a_new_block_fits_the_pages_in_pieces,
    test_a_new_row_fits_only_what_follows,
    test_the_next_find_moves_two_marks,
    test_a_slider_changes_only_its_block,
    test_text_fields_are_measured_together,
    test_pressing_a_column_edge_measures_the_cells_together,
    test_a_menu_does_not_measure_the_side_room,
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

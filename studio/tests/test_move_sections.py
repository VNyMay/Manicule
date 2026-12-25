import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402
from hands import click, key, window  # noqa: E402

ALT = 1
CTRL = 2
SHIFT = 8
LINE = "The estimates settle as the order rises, and each step costs more than the one before it, so the last digits come slowly. "


def words(name, lines=2):
    return f"{name} starts here. " + (LINE * lines).strip()


CHART = "\n".join([":::chart", "type: line", "caption: Estimates by order.", "id: rates", "---", "| n | k |", "|---|---:|", "| 2 | 4.75 |", "| 3 | 4.66 |", "| 4 | 4.67 |", ":::"])
TABLE = "Table: Scores by group. {#scores}\n\n| Group | Score |\n|:------|------:|\n| A     | 12.5  |\n| B     | 14.0  |"
HEAD = "title: Rates\nnumbering: yes\nsection-breaks: no\nline-spacing: 1.8\ncontents: no\ncover: no\n---"
DOC = "\n\n".join(
    [
        HEAD,
        "# One",
        words("Alpha", 3),
        "## One point one",
        words("Bravo"),
        "- first item\n- second item\n  - inner item\n- third item",
        "### Small one",
        words("Charlie"),
        "$$ E = mc^2 $$ {#energy}",
        words("Delta", 1) + " As in @eq:energy and @fig:rates and @tbl:scores.",
        "## One point two",
        words("Echo", 3),
        TABLE,
        words("Foxtrot") + " It has a footnote.[^1]",
        "[^1]: The note at the foot of the page.",
        "# Two",
        words("Golf", 6),
        words("Hotel", 6),
        "## Rates",
        words("India", 1),
        CHART,
        words("Juliett"),
        "### Small two",
        words("Kilo"),
        "> A long quotation, set apart from the text.",
        "## After",
        words("Lima"),
        ":::pagebreak\n:::",
        "# Three",
        words("Mike"),
        ":::box\nA highlighted key sentence.\n:::",
        ":::divider\n:::",
        ":::columns 2\ngap: 8mm\n---\nText in the first column continues into the second.\n:::",
        "1. a numbered step\n2. the next step\n3. the last step",
        "هذه فقرة باللغة العربية تبدأ هنا وتستمر حتى نهاية السطر ثم تكمل في سطر آخر من الصفحة نفسها لكي نرى الاتجاه.",
        "# Four",
        words("November"),
        "The very last line.",
    ]
)
RATES = ["Rates", "India", "chart", "Juliett", "Small two", "Kilo", "A long"]
ROWS = "(() => { const out = []; FLOW.editor.state.doc.forEach((node) => out.push(node.type.name === 'figureBlock' ? node.attrs.kind : (node.textContent.trim().match(/^(Small \\S+|One point \\S+|A long|The very|\\S+)/) || [''])[0])); return out; })()"
NODES = "(() => { const out = []; FLOW.editor.state.doc.forEach((node) => out.push(JSON.stringify(node.toJSON()))); return out; })()"
FIND = "(() => { let at = null; FLOW.editor.state.doc.forEach((node, offset) => { if (at === null && (node.textContent.trim().startsWith(WORDS) || node.attrs.kind === WORDS)) at = offset; }); return at; })()"


def open_page(app, text=DOC, marker="The very last line.", size=(1138, 667, 1.5)):
    app.fresh()
    window(app, *size)
    app.essay.write_text(text + "\n", encoding="utf-8")
    app.js("openPath(" + json.dumps(str(app.essay)) + "); 0")
    app.wait(f"typeof FLOW !== 'undefined' && FLOW.editor && FLOW.editor.state.doc.textContent.includes({json.dumps(marker)})", 30, "the page")
    app.settled(90)
    time.sleep(0.5)


def find(app, start):
    return app.js(FIND.replace("WORDS", json.dumps(start)))


def box(app, start):
    return app.js(f"(() => {{ const r = FLOW.editor.view.nodeDOM({find(app, start)}).getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; }})()")


def bring(app, start, top=260):
    app.js(f"(() => {{ FLOW.pin = null; const scroll = document.querySelector('#scroll'); scroll.scrollTop += FLOW.editor.view.nodeDOM({find(app, start)}).getBoundingClientRect().top - scroll.getBoundingClientRect().top - {top}; }})(); 0")
    time.sleep(0.4)


def mouse(app, kind, spot, held=1, mods=0):
    app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": spot[0], "y": spot[1], "button": "left" if held or kind == "mouseReleased" else "none", "buttons": held, "clickCount": 1, "modifiers": mods})


def dots(app, start, top=260):
    bring(app, start, top)
    left, high, right, low = box(app, start)
    mouse(app, "mouseMoved", ((left + right) / 2, high + min(10, (low - high) / 2)), 0)
    time.sleep(0.35)
    found = app.js("(() => { const r = FLOW.handle.querySelector('.fh-grip').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, FLOW.handle.classList.contains('on'), FLOW.handlePos, r.left, r.right]; })()")
    check(found[2] and found[3] == find(app, start), f"the dots are not beside {start}: {found}")
    return found


def carry(app, start, goal, top=260, mods=0, wait=0.35):
    spot = dots(app, start, top)
    mouse(app, "mouseMoved", spot, 0, mods)
    mouse(app, "mousePressed", spot, 1, mods)
    goal = goal(spot) if callable(goal) else goal
    for step in range(1, 13):
        mouse(app, "mouseMoved", (spot[0] + (goal[0] - spot[0]) * step / 12, spot[1] + (goal[1] - spot[1]) * step / 12), 1, mods)
        time.sleep(0.02)
    time.sleep(wait)
    return goal


def drop(app, goal, mods=0):
    mouse(app, "mouseReleased", goal, 0, mods)
    app.wait("!document.querySelector('.flow-ghost, .flow-drop')", 3, "the card to land")
    time.sleep(0.2)


def held(app):
    return app.js("""(() => {
          const drag = FLOW.blockDrag;
          const card = document.querySelector('.flow-ghost');
          const line = document.querySelector('.flow-drop');
          const dim = [...FLOW.editor.view.dom.children].filter((el) => !el.classList.contains('pg-gap') && Number(getComputedStyle(el).opacity) < 0.9).length;
          return {
            slot: drag.slot,
            stack: card.classList.contains('lift-stack'),
            more: card.dataset.more || '',
            card: [card.getBoundingClientRect().top, card.getBoundingClientRect().bottom],
            line: line.classList.contains('on') ? line.getBoundingClientRect().top + line.getBoundingClientRect().height / 2 : null,
            dim,
          };
        })()""")


def undo(app):
    key(app, "z", CTRL)
    time.sleep(0.3)


def quiet(app):
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_the_dots_of_a_heading_carry_its_whole_section(app):
    open_page(app)
    before = app.js(NODES)
    rows = app.js(ROWS)
    place = "[Math.round(FLOW.editor.view.nodeDOM(%d).getBoundingClientRect().top), FLOW.editor.state.selection.from]"
    app.js(f"FLOW.editor.commands.setTextSelection({find(app, 'India') + 9}); FLOW.editor.view.focus(); 0")
    bring(app, "Rates", 240)
    was = app.js(place % find(app, "Rates"))
    goal = carry(app, "Rates", lambda at: (at[0], 90), top=240, wait=0.2)
    app.wait("document.querySelector('#scroll').scrollTop < 2", 15, "the page to scroll to its top")
    time.sleep(0.3)
    look = held(app)
    check(look["stack"] and look["more"] == "+6", f"the card does not show a section of seven parts: {look}")
    check(look["dim"] == 7 or look["dim"] == 0, f"the whole section should look lifted: {look}")
    check(look["line"] is not None, f"there is no line where the section will land: {look}")
    check(look["card"][0] > app.js("FLOW.bar.getBoundingClientRect().bottom"), f"the card hides under the toolbar: {look}")
    drop(app, goal)
    after = app.js(ROWS)
    check(after[:7] == RATES, f"the section did not go to the top in one piece: {after}")
    check(sorted(app.js(NODES)) == sorted(before), "a move lost or changed a block")
    check([row for row in after if row not in RATES] == [row for row in rows if row not in RATES], f"the rest changed its order: {after}")
    app.settled(60)
    undo(app)
    check(app.js(NODES) == before, "one undo did not put the section back")
    app.settled(60)
    now = app.js(place % find(app, "Rates"))
    check(abs(now[0] - was[0]) < 4 and now[1] == was[1], f"undo did not bring back the place and the caret: {was} {now}")
    quiet(app)


def test_alt_carries_only_the_heading(app):
    open_page(app)
    before = app.js(NODES)
    check("Alt" in app.js("FLOW_GRIP_SECTION"), "nothing tells about the Alt key")
    dots(app, "Rates")
    check(app.js("FLOW.grip.getAttribute('aria-label')") == app.js("FLOW_GRIP_SECTION"), "the dots of a heading do not say that they carry a section")
    goal = carry(app, "Rates", lambda at: (at[0], box(app, "India")[3] + 6), mods=ALT)
    look = held(app)
    check(not look["stack"], f"with Alt the card still shows a section: {look}")
    app.browser.send("Input.dispatchKeyEvent", {"type": "keyUp", "key": "Alt", "code": "AltLeft", "windowsVirtualKeyCode": 18, "modifiers": 0})
    time.sleep(0.2)
    check(held(app)["stack"], "letting Alt go does not bring the section back")
    app.browser.send("Input.dispatchKeyEvent", {"type": "keyDown", "key": "Alt", "code": "AltLeft", "windowsVirtualKeyCode": 18, "modifiers": ALT})
    time.sleep(0.2)
    drop(app, goal, ALT)
    rows = app.js(ROWS)
    check(rows[rows.index("Rates") - 1] == "India" and rows[rows.index("Rates") + 1] == "chart", f"the heading alone did not move below its first text: {rows}")
    undo(app)
    check(app.js(NODES) == before, "one undo did not put the heading back")
    dots(app, "India")
    check(app.js("FLOW.grip.getAttribute('aria-label')") == app.js("FLOW_GRIP_BLOCK"), "the dots of a text talk about a section")
    quiet(app)


def test_a_section_only_goes_where_a_section_can_go(app):
    open_page(app)
    goal = carry(app, "One point one", lambda at: (at[0], at[1] + 30))
    places = app.js("(() => { const drag = FLOW.blockDrag; const doc = FLOW.editor.state.doc; return drag.slots.map((slot) => (slot < drag.blocks.length ? doc.nodeAt(drag.blocks[slot].offset).textContent || doc.nodeAt(drag.blocks[slot].offset).attrs.kind : 'end')); })()")
    key(app, "Escape")
    mouse(app, "mouseReleased", goal, 0)
    check(places == ["One", "One point one", "One point two", "Two", "Rates", "Small two", "After", "pagebreak", "Four", "end"], f"a section can be dropped at {places}")
    quiet(app)


def test_a_drop_that_changes_nothing_is_put_back(app):
    open_page(app)
    before = app.js("S.source")
    for start in ("Rates", "Juliett", "One point two"):
        for down in (-14, 16):
            goal = carry(app, start, lambda at: (at[0], at[1] + down))
            look = held(app)
            check(look["slot"] is None and look["line"] is None, f"{start} shows a drop line at home: {look}")
            drop(app, goal)
            check(app.js("S.source") == before, f"{start} moved although it was put back")
            check(app.js("!document.querySelector('.toast:not(.leaving)')"), f"{start} was put back but the app says it moved")
    goal = carry(app, "Rates", lambda at: (at[0], at[1] - 150), top=420, wait=0.8)
    look = held(app)
    check(look["card"][0] < goal[1] < look["card"][1], f"the card is not under the pointer: {look} {goal}")
    key(app, "Escape")
    drop(app, goal)
    check(app.js("S.source") == before, "Escape did not put the section back")
    check(app.js("!document.body.classList.contains('feel-dragging')"), "the page still thinks something is carried")
    quiet(app)


def test_the_line_shows_where_a_block_really_lands(app):
    page = "(() => { const zoom = flowSeenZoom(); return flowSpillPager().at((%s.getBoundingClientRect().top - FLOW.sheet.getBoundingClientRect().top) / zoom + 2); })()"
    ends = []
    for many in (8, 9):
        open_page(app, "\n\n".join([HEAD, "# Start", *[words(f"Fill{n}") for n in range(many)], "## Next", words("Oscar", 1), "## Carried", words("Quebec", 3), "The very last line."]))
        goal = carry(app, "Carried", lambda at: (at[0], box(app, "Next")[1] - 2), top=420)
        look = held(app)
        check(look["slot"] is not None and look["line"] is not None, f"with {many} texts above there is no line at the end of the page: {look}")
        shown = app.js(page % "document.querySelector('.flow-drop')")
        drop(app, goal)
        app.settled(60)
        time.sleep(0.4)
        landed = app.js(page % f"FLOW.editor.view.nodeDOM({find(app, 'Carried')})")
        check(shown == landed, f"with {many} texts above the line was on page {shown + 1} and the heading landed on page {landed + 1}")
        ends.append(landed)
    check(ends == [0, 1], f"the two pages should end differently: {ends}")
    quiet(app)


def test_keys_menu_and_outline_move_a_section_alike(app):
    open_page(app)
    before = app.js(NODES)

    def caret(start):
        app.js(f"FLOW.editor.commands.setTextSelection({find(app, start) + 2}); FLOW.editor.view.focus(); 0")

    def by_key():
        caret("Rates")
        key(app, "ArrowDown", ALT | SHIFT)

    def by_menu():
        spot = dots(app, "Rates")
        for kind, held_down in (("mousePressed", 1), ("mouseReleased", 0)):
            mouse(app, kind, spot, held_down)
        row = "[...document.querySelectorAll('.fmenu button')].find((item) => item.textContent.trim() === 'Move down')"
        app.wait(f"!!{row}", 5, "the menu of the dots")
        click(app, row)

    def by_drag():
        goal = carry(app, "Rates", lambda at: (at[0], 600), top=120, wait=0)
        app.wait("(() => { const drag = FLOW.blockDrag; const block = drag.slot === null ? null : drag.blocks[drag.slot]; return Boolean(block) && block.node.attrs.kind === 'pagebreak'; })()", 15, "the end of the next section")
        drop(app, goal)

    ends = []
    for move in (by_key, by_menu, by_drag):
        move()
        time.sleep(0.4)
        rows = app.js(ROWS)
        check(rows[rows.index("Rates") - 1] == "Lima" and rows[rows.index("Rates") + 7] == "pagebreak", f"{move.__name__} moved the section elsewhere: {rows}")
        ends.append(app.js(NODES))
        undo(app)
        check(app.js(NODES) == before, f"one undo did not take back {move.__name__}")
        app.settled(60)
    check(ends[0] == ends[1] == ends[2], "the ways to move a section do not agree")
    quiet(app)


def test_keys_carry_a_section_past_the_end_of_its_part(app):
    open_page(app)
    app.js(f"FLOW.editor.commands.setTextSelection({find(app, 'One point two') + 2}); FLOW.editor.view.focus(); 0")
    key(app, "ArrowDown", ALT | SHIFT)
    time.sleep(0.3)
    rows = app.js(ROWS)
    check(rows.index("Two") < rows.index("One point two") < rows.index("Rates"), f"the section stops at the end of its part: {rows}")
    key(app, "ArrowUp", ALT | SHIFT)
    time.sleep(0.3)
    rows = app.js(ROWS)
    check(rows.index("Foxtrot") < rows.index("Two"), f"the section does not go back: {rows}")
    quiet(app)


def test_keys_move_every_selected_block_and_list_items(app):
    open_page(app)
    before = app.js(NODES)
    app.js(f"FLOW.editor.commands.setTextSelection({{ from: {find(app, 'Juliett') + 3}, to: {find(app, 'Kilo') + 9} }}); FLOW.editor.view.focus(); 0")
    key(app, "ArrowUp", ALT)
    time.sleep(0.3)
    rows = app.js(ROWS)
    at = rows.index("Juliett")
    check(rows[at : at + 4] == ["Juliett", "Small two", "Kilo", "chart"], f"the selected blocks did not move together: {rows}")
    check(app.js("FLOW.editor.state.doc.textBetween(FLOW.editor.state.selection.from, FLOW.editor.state.selection.from + 5)") == "liett", "the selection did not stay on its words")
    undo(app)
    check(app.js(NODES) == before, "one undo did not put the blocks back")
    items = "(() => { const out = []; FLOW.editor.state.doc.descendants((node) => { if (node.type.name === 'listItem') out.push(node.firstChild.textContent); }); return out; })()"
    app.js("(() => { let at = null; FLOW.editor.state.doc.descendants((node, pos) => { if (node.isText && node.text === 'third item') at = pos; }); FLOW.editor.commands.setTextSelection(at + 2); FLOW.editor.view.focus(); })(); 0")
    key(app, "ArrowUp", ALT)
    time.sleep(0.2)
    check(app.js(items)[:4] == ["first item", "third item", "second item", "inner item"], f"the list item did not move: {app.js(items)}")
    check(app.js("FLOW.editor.state.selection.$from.parent.textContent") == "third item", "the caret left its list item")
    undo(app)
    check(app.js(NODES) == before, "one undo did not put the list item back")
    quiet(app)


def test_selected_blocks_are_carried_together(app):
    open_page(app)
    before = app.js(NODES)
    app.js(f"FLOW.editor.commands.setTextSelection({{ from: {find(app, 'Juliett') + 3}, to: {find(app, 'Kilo') + 9} }}); FLOW.editor.view.focus(); 0")
    goal = carry(app, "Small two", lambda at: (at[0], box(app, "After")[1] - 6), top=160)
    look = held(app)
    check(look["more"] == "+2", f"the card does not show three blocks: {look}")
    drop(app, goal)
    rows = app.js(ROWS)
    at = rows.index("chart")
    check(rows[at : at + 6] == ["chart", "A long", "Juliett", "Small two", "Kilo", "After"], f"the selected blocks were not carried together: {rows}")
    undo(app)
    check(app.js(NODES) == before, "one undo did not put the blocks back")
    quiet(app)


def test_comments_and_numbers_follow_a_move(app):
    open_page(app)
    marks = "Object.fromEntries(flowNoteRanges(FLOW.editor.state.doc).map((range) => [range.id, FLOW.editor.state.doc.resolve(range.from).parent.textContent.slice(0, 7)]))"
    for start in ("India", "Juliett", "Lima"):
        app.js(f"(() => {{ const at = {find(app, start)} + 1 + FLOW.editor.state.doc.nodeAt({find(app, start)}).textContent.indexOf('each step costs'); FLOW.editor.commands.setTextSelection({{ from: at, to: at + 15 }}); flowNoteAdd(); NOTES.all = NOTES.all.map((note) => ({{ ...note, text: 'A note.', fresh: false }})); }})(); 0")
        time.sleep(0.3)
    before = app.js(marks)
    check(sorted(before.values()) == ["India s", "Juliett", "Lima st"], f"the comments did not start on their words: {before}")
    app.js("document.activeElement.blur(); FLOW.editor.view.focus(); 0")
    app.js(f"(() => {{ const now = flowSections(); flowMoveSection(now.find((item) => item.text === 'Rates'), 0); }})(); 0")
    time.sleep(0.4)
    check(app.js(ROWS)[0] == "Rates", "the section did not move")
    check(app.js(marks) == before, f"comments left their words after the move: {app.js(marks)}")
    undo(app)
    check(app.js(marks) == before, f"comments left their words after the undo: {app.js(marks)}")
    app.settled(60)
    app.js(f"(() => {{ const now = flowSections(); flowMoveSection(now.find((item) => item.text === 'One point two'), flowDocEnd()); }})(); 0")
    app.settled(60)
    numbers = app.js("flowSections().map((item) => `${item.number} ${item.text}`)")
    check(numbers[-1].startswith("4.1") and "One point two" in numbers[-1], f"the headings kept their old numbers: {numbers}")
    quiet(app)


def test_a_page_break_stays_with_the_heading_it_is_for(app):
    open_page(app)
    app.js("(() => { const now = flowSections(); flowMoveSection(now.find((item) => item.text === 'After'), now.find((item) => item.text === 'Rates').from); })(); 0")
    time.sleep(0.3)
    rows = app.js(ROWS)
    check(rows[rows.index("Lima") + 1] == "Rates" and rows[rows.index("Three") - 1] == "pagebreak", f"the page break left its heading: {rows}")
    undo(app)
    app.js("(() => { const now = flowSections(); flowMoveSection(now.find((item) => item.text === 'Three'), 0); })(); 0")
    time.sleep(0.3)
    rows = app.js(ROWS)
    check(rows[0] == "Three" and rows[rows.index("One") - 1] == "pagebreak", f"the document starts with a page break: {rows}")
    quiet(app)


def test_words_written_during_a_drag_are_never_lost(app):
    open_page(app)
    goal = carry(app, "Rates", lambda at: (at[0], box(app, "Hotel")[1] + 2), top=420)
    app.js("FLOW.editor.view.dispatch(FLOW.editor.state.tr.insertText('New words. ', 1)); 0")
    app.js(f"FLOW.editor.view.dispatch(FLOW.editor.state.tr.insertText('More words. ', {find(app, 'India') + 1})); 0")
    before = app.js(NODES)
    time.sleep(0.2)
    drop(app, goal)
    after = app.js(NODES)
    check(sorted(after) == sorted(before), "a change during the drag cost a block")
    check("New words. One" in app.js("FLOW.editor.state.doc.textContent"), "the new words are gone")
    goal = carry(app, "Lima", lambda at: (at[0], at[1] - 120))
    app.js(f"(() => {{ const at = {find(app, 'Lima')}; FLOW.editor.view.dispatch(FLOW.editor.state.tr.delete(at, at + FLOW.editor.state.doc.nodeAt(at).nodeSize)); }})(); 0")
    time.sleep(0.3)
    check(app.js("!FLOW.blockDrag"), "the drag goes on although its block is gone")
    before = app.js(NODES)
    drop(app, goal)
    check(app.js(NODES) == before, "a drag without its block changed the page")
    quiet(app)


def test_the_blank_end_of_the_page_takes_a_drop(app):
    open_page(app)
    goal = carry(app, "November", lambda at: (at[0], 655), top=150, wait=0)
    app.wait("(() => { const scroll = document.querySelector('#scroll'); return scroll.scrollTop + scroll.clientHeight > scroll.scrollHeight - 4; })()", 15, "the end of the document")
    time.sleep(0.4)
    look = held(app)
    check(look["slot"] is not None and look["line"] is not None, f"below the last text there is no place to drop: {look}")
    drop(app, goal)
    check(app.js(ROWS)[-2:] == ["The very", "November"], f"the text did not become the last one: {app.js(ROWS)}")
    time.sleep(0.4)
    check(60 < box(app, "November")[1] < 640, "the moved text is not in view")
    quiet(app)


def test_the_dots_stay_clear_of_the_heading(app):
    open_page(app)
    for zoom in (0.6, 1, 2):
        app.js(f"S.zoom = {zoom} * 96 / 72; layout(); 0")
        time.sleep(0.6)
        seen = app.js("flowSeenZoom()")
        for start in ("Two", "Rates", "Small two"):
            right = dots(app, start, 200)[5]
            check(not app.js("Boolean(document.querySelector('.flow-between.on'))"), f"at {zoom} the plus lies on the words of {start}")
            left = box(app, start)[0]
            check(left - right >= 4 * seen, f"at {zoom} the dots are {left - right:.1f} px from the number of {start}")
    quiet(app)


def test_leaving_the_window_and_coming_back(app):
    open_page(app)
    before = app.js(NODES)
    goal = carry(app, "Juliett", lambda at: (at[0], at[1] - 100))
    mouse(app, "mouseMoved", (-60, goal[1]), 1)
    mouse(app, "mouseMoved", (-60, 900), 1)
    time.sleep(0.5)
    check(app.js("Boolean(FLOW.blockDrag)"), "the drag ends at the window edge")
    mouse(app, "mouseMoved", (goal[0], 300), 0)
    time.sleep(0.6)
    check(app.js("!FLOW.blockDrag && !document.querySelector('.flow-ghost')"), "the card stays after the button was let go outside")
    check(app.js(NODES) == before, "letting go outside moved the block")
    quiet(app)


def test_a_finger_carries_a_section(app):
    open_page(app)
    app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
    try:
        spot = dots(app, "Rates", 420)
        goal = box(app, "Hotel")[1] - 6
        touch = lambda kind, y: app.browser.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": [] if kind == "touchEnd" else [{"x": spot[0], "y": y, "id": 1}]})
        touch("touchStart", spot[1])
        for step in range(1, 13):
            touch("touchMove", spot[1] + (90 - spot[1]) * step / 12)
            time.sleep(0.02)
        app.wait("(() => { const drag = FLOW.blockDrag; const block = drag && drag.slot !== null ? drag.blocks[drag.slot] : null; return Boolean(block) && block.node.textContent === 'Two'; })()", 15, f"the finger to reach the part above ({goal})")
        touch("touchEnd", 0)
        time.sleep(0.5)
    finally:
        app.browser.send("Emulation.setTouchEmulationEnabled", {"enabled": False})
    rows = app.js(ROWS)
    at = rows.index("Rates")
    check(rows[at : at + 7] == RATES and rows[at + 7] == "Two", f"the finger did not carry the section: {rows}")
    quiet(app)


def test_any_drag_keeps_every_block(app):
    open_page(app)
    pick = random.Random(7)
    start = app.js(NODES)
    moved = 0
    for turn in range(14):
        before = app.js(NODES)
        index = pick.randrange(len(before))
        app.js(
            f"FLOW.pin = null; (() => {{ const node = FLOW.editor.view.dom.children; let at = 0; FLOW.editor.state.doc.forEach((item, offset, i) => {{ if (i === {index}) at = offset; }}); window.CARRIED = at; const scroll = document.querySelector('#scroll'); const dom = FLOW.editor.view.nodeDOM(at); if (dom.offsetHeight) scroll.scrollTop += dom.getBoundingClientRect().top - scroll.getBoundingClientRect().top - {pick.randint(140, 400)}; }})(); 0"
        )
        time.sleep(0.3)
        rect = app.js("(() => { const r = FLOW.editor.view.nodeDOM(CARRIED).getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })()")
        if rect[3] <= rect[1]:
            continue
        mouse(app, "mouseMoved", ((rect[0] + rect[2]) / 2, rect[1] + min(10, (rect[3] - rect[1]) / 2)), 0)
        time.sleep(0.3)
        spot = app.js("(() => { const r = FLOW.handle.querySelector('.fh-grip').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
        mods = ALT if pick.random() < 0.3 else 0
        goal = (spot[0] + pick.randint(-20, 160), pick.randint(100, 620))
        mouse(app, "mousePressed", spot, 1, mods)
        for step in range(1, 9):
            mouse(app, "mouseMoved", (spot[0] + (goal[0] - spot[0]) * step / 8, spot[1] + (goal[1] - spot[1]) * step / 8), 1, mods)
            time.sleep(0.02)
        time.sleep(pick.choice([0.1, 0.7]))
        drop(app, goal, mods)
        after = app.js(NODES)
        check(sorted(after) == sorted(before), f"drag {turn} of block {index} lost or doubled a block")
        moved += after != before
        if pick.random() < 0.4 and after != before:
            undo(app)
            check(app.js(NODES) == before, f"one undo did not take back drag {turn}")
    check(moved > 4, f"too few drags moved something: {moved}")
    app.settled(60)
    saved = app.js("S.source")
    check(all(name in saved for name in ("Alpha", "Juliett", "November", "A highlighted key", "first column", "The note at the foot")), "saved words are missing")
    check(sorted(start) == sorted(app.js(NODES)), "the page lost or doubled a block")
    quiet(app)


def same(app, what):
    app.settled(60)
    page = app.js("FLOW.editor.state.doc.textContent.replace(/\\s+/g, '')")
    saved = app.js("flowDocFrom(flowSplit(S.source).blocks).textContent.replace(/\\s+/g, '')")
    check(page == saved, f"{what}: the page and the saved text should say the same")
    kept = app.essay.read_text(encoding="utf-8")
    check(app.js("S.source").strip() == kept.replace("\r\n", "\n").strip(), f"{what}: and so should the file")


def test_undo_after_a_move_is_always_saved(app):
    open_page(app)
    app.js("(() => { const end = FLOW.editor.state.doc.content.size - 1; FLOW.editor.commands.setTextSelection(end); FLOW.editor.view.focus(); })(); 0")
    key(app, "Enter")
    for word in ("penguin", "walrus"):
        app.browser.type(f"{word} words")
        time.sleep(0.6)
        key(app, "Enter")
    app.browser.type("seal")
    time.sleep(0.6)
    key(app, "ArrowUp", ALT)
    time.sleep(0.4)
    same(app, "after the move")
    for step in range(5):
        undo(app)
        same(app, f"undo {step + 1}")
    for step in range(4):
        key(app, "y", CTRL)
        time.sleep(0.3)
        same(app, f"redo {step + 1}")
    quiet(app)


def test_a_move_is_forgotten_in_the_next_document(app):
    open_page(app)
    app.js("(() => { const end = FLOW.editor.state.doc.content.size - 1; FLOW.editor.commands.setTextSelection(end); FLOW.editor.view.focus(); })(); 0")
    key(app, "ArrowUp", ALT)
    app.settled(60)
    path = app.essay.with_name("Short.txt")
    path.write_text("title: Short\n---\n\nTiny.\n", encoding="utf-8")
    app.js("openPath(" + json.dumps(str(path)) + "); 0")
    app.wait("FLOW.loadedPath === S.path && FLOW.editor.state.doc.textContent.includes('Tiny.')", 20, "the short document")
    app.settled(60)
    app.js("(() => { FLOW.editor.commands.setTextSelection(FLOW.editor.state.doc.content.size - 1); FLOW.editor.view.focus(); })(); 0")
    app.browser.type(" extra")
    time.sleep(0.8)
    undo(app)
    app.settled(60)
    check("extra" not in path.read_text(encoding="utf-8") and "extra" not in app.js("S.source"), "undone words should leave the file too")
    quiet(app)


TESTS = [
    test_the_dots_of_a_heading_carry_its_whole_section,
    test_alt_carries_only_the_heading,
    test_a_section_only_goes_where_a_section_can_go,
    test_a_drop_that_changes_nothing_is_put_back,
    test_the_line_shows_where_a_block_really_lands,
    test_keys_menu_and_outline_move_a_section_alike,
    test_keys_carry_a_section_past_the_end_of_its_part,
    test_keys_move_every_selected_block_and_list_items,
    test_selected_blocks_are_carried_together,
    test_comments_and_numbers_follow_a_move,
    test_a_page_break_stays_with_the_heading_it_is_for,
    test_words_written_during_a_drag_are_never_lost,
    test_the_blank_end_of_the_page_takes_a_drop,
    test_the_dots_stay_clear_of_the_heading,
    test_leaving_the_window_and_coming_back,
    test_a_finger_carries_a_section,
    test_any_drag_keeps_every_block,
    test_undo_after_a_move_is_always_saved,
    test_a_move_is_forgotten_in_the_next_document,
]


def main():
    wanted = sys.argv[1:]
    tests = [test for test in TESTS if not wanted or any(word in test.__name__ for word in wanted)]
    app = App()
    failed = 0
    try:
        for test in tests:
            started = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{len(tests) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

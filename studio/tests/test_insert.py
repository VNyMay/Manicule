import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check

LAYOUTS = ["gallery", "side", "drop"]
LAYOUT = {"name": "gallery"}


class LayoutApp(App):
    def fresh(self, *args, **kwargs):
        super().fresh(*args, **kwargs)
        self.js(f"localStorage.setItem('studio.insertLayout', '{LAYOUT['name']}'); 0")


def press(app, key, mods=0):
    codes = {"Enter": (13, "\r"), "ArrowDown": (40, ""), "ArrowUp": (38, ""), "ArrowRight": (39, ""), "Escape": (27, ""), "End": (35, ""), "Home": (36, "")}
    code, text = codes[key]
    base = {"key": key, "code": key, "windowsVirtualKeyCode": code, "nativeVirtualKeyCode": code, "modifiers": mods}
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyDown", **({"text": text} if text else {})))
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))
    time.sleep(0.15)


def new_line(app):
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.3)
    press(app, "Enter")
    time.sleep(0.3)


def slash(app, term):
    app.browser.type("/" + term)
    app.wait("!!FLOW.slash && FLOW.slash.term === %s" % json.dumps(term), 5, f"the slash menu for {term!r}")
    time.sleep(0.2)
    return app.js("FLOW.slash.list.map((item) => item.label)")


def close_slash(app):
    press(app, "Escape")
    app.js("(() => { const ed = FLOW.editor; const { $from } = ed.state.selection; const text = $from.parent.textBetween(0, $from.parentOffset); const m = text.match(/\\/[\\w-]*$/); if (m) ed.view.dispatch(ed.state.tr.delete($from.pos - m[0].length, $from.pos)); })()")


def paragraph_text(app, start):
    return app.js(f"(() => {{ let out = null; FLOW.editor.state.doc.descendants((n) => {{ if (out === null && n.isTextblock && (n.textContent.startsWith({json.dumps(start)}) || flowPrintSource(n).startsWith({json.dumps(start)}))) out = n.textContent; }}); return out; }})()")


def test_slash_and_palette_list_the_same_things(app):
    app.fresh()
    app.settled(60)
    app.js("localStorage.removeItem('studio.insert.recent'); 0")
    new_line(app)
    slash(app, "")
    menu = app.js("FLOW.slash.list.filter((item) => item.family !== 'For you').map((item) => insertFamily(insertGroup(item)) + '|' + item.label)")
    first = [row.split("|")[1] for row in app.js("FLOW.slash.list.filter((item) => item.family === 'For you').map((item) => 'For you|' + item.label)")]
    close_slash(app)
    app.js("flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
    time.sleep(0.8)
    lead = app.js("[...document.querySelectorAll('#palette .iv-sec[data-family=\"For you\"] .iv-card')].map((b) => b.title)")
    check(4 <= len(first) <= 6 and first == lead[: len(first)], f"a bare slash should start with the same blocks as Insert: {first} and {lead}")
    typed = ["Heading", "Subheading", "Bulleted list", "Numbered list"]
    check(all(any(row.endswith("|" + label) for row in menu) for label in typed), f"a slash should offer headings and lists to people who type: {menu[:12]}")
    menu = [row for row in menu if row.split("|")[1] not in typed]
    tiles = app.js("[...document.querySelectorAll('#palette .iv-sec:not(.iv-results)')].filter((s) => s.dataset.family !== 'For you').flatMap((s) => [...s.querySelectorAll('.iv-chip, .iv-card')].map((b) => s.dataset.family + '|' + b.title))")
    app.js("conceal(document.getElementById('palette')); 0")
    families = [row.split("|")[0] for row in tiles]
    check(sorted(row.split("|")[1] for row in tiles) == sorted(row.split("|")[1] for row in menu), "the slash menu and the palette should list the same items")
    check(app.js("insertItems().every((item) => insertFamily(item.group))"), "every item should belong to a family")
    check(all(families.index(f) == i or families[i - 1] == f for i, f in enumerate(families)), "each family should appear once, in one run")
    for label in ["Today's date", "Symbol", "Citation", "Table", "Image"]:
        check(any(row.endswith("|" + label) for row in menu), f"{label} should be offered")
    quiet = app.js("insertItems().filter((item) => !insertPlain(item)).map((item) => item.label)")
    check("Bulleted list" in quiet and not any(row.split("|")[1] in quiet for row in menu + tiles), "what the toolbar already does should wait for a search")
    lost = app.js("insertItems().filter((item) => !insertPlain(item)).filter((item) => !insertFind(insertItems(), item.label, 8).some((hit) => hit.id === item.id)).map((item) => item.label)")
    check(not lost, f"typing its name should still find every quiet item: {lost}")
    groups = [row.split("|")[0] for row in menu]
    check(all(groups.index(g) == i or groups[i - 1] == g for i, g in enumerate(groups)), "each group should appear once, in one run")
    pushed = app.js("(() => { TEMPLATES.push({ group: 'Layout', id: 'probe-block', label: 'Probe block', icon: 'box', kind: 'probe', lines: [':::probe', ':::'] }); const a = insertItems().some((i) => i.id === 'probe-block'); TEMPLATES.pop(); return a; })()")
    check(pushed, "new block templates should appear in Insert without any list being edited")


def test_slash_search_understands_common_words(app):
    app.fresh()
    app.settled(60)
    new_line(app)
    cases = {"pic": "Image", "photo": "Image", "bullet": "Bulleted list", "ol": "Numbered list", "todo": "Bulleted list", "ref": "Image or table reference", "eq": "Equation", "url": "Link", "today": "Today's date", "sym": "Symbol", "grid": "Table", "h2": "Subheading", "tabel": None}
    for term, want in cases.items():
        labels = slash(app, term)
        if want:
            check(want in labels[: 4 if term in ("bullet", "today", "sym") else 14], f"/{term} should offer {want}: {labels}")
        close_slash(app)
    labels = slash(app, "alpha")
    glyphs = app.js("FLOW.slash.list.map((i) => i.glyph || '')")
    check(any(glyphs), f"/alpha should offer the Greek letter: {labels}")
    app.js("FLOW.slash.index = FLOW.slash.list.findIndex((i) => i.glyph); flowSlashMark(FLOW.slash); 0")
    press(app, "Enter")
    time.sleep(0.3)
    check("α" in app.js("FLOW.editor.state.doc.textContent"), "choosing a symbol from the slash menu should type it")
    found = app.js("(() => { const s = document.querySelector('#palette .palette-search'); s.value = 'photo'; s.dispatchEvent(new Event('input')); const shown = [...document.querySelectorAll('#palette .iv-results .iv-card, #palette .iv-results .iv-chip')].map((b) => b.title); s.value = ''; s.dispatchEvent(new Event('input')); return shown; })()")
    check("Image" in found, f"palette search should understand the same words: {found}")


def test_recent_items_lead_an_empty_menu(app):
    app.fresh()
    app.settled(60)
    app.js("localStorage.removeItem('studio.insert.recent'); 0")
    new_line(app)
    slash(app, "numbered")
    press(app, "Enter")
    time.sleep(0.4)
    app.browser.type("one")
    press(app, "Enter")
    press(app, "Enter")
    time.sleep(0.3)
    slash(app, "")
    first = app.js("[FLOW.slash.list[0].group, FLOW.slash.list[0].label]")
    check(first == ["Recent", "Numbered list"], f"an empty slash menu should start with what was used last: {first}")
    close_slash(app)
    app.js("localStorage.setItem('studio.insert.recent', JSON.stringify(['gone-block', 'numbers'])); 0")
    slash(app, "")
    recent = app.js("FLOW.slash.list.filter((i) => i.group === 'Recent').map((i) => i.label)")
    check(recent == ["Numbered list"], f"recent items that no longer exist should be skipped: {recent}")
    close_slash(app)


def test_turn_into_changes_the_current_paragraph(app):
    app.fresh()
    app.settled(60)
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.3)
    app.browser.type(" ")
    labels = slash(app, "turn head")
    check(labels and labels[0] == "Turn into heading", f"a paragraph with text should offer Turn into: {labels}")
    press(app, "Enter")
    time.sleep(0.4)
    kind = app.js("(() => { let out = null; FLOW.editor.state.doc.forEach((n) => { if (out === null && n.textContent.startsWith('Newcomen')) out = n.type.name + (n.attrs.level || ''); }); return out; })()")
    check(kind == "heading1", f"Turn into heading should change the paragraph itself: {kind}")
    check(not paragraph_text(app, "Newcomen").rstrip().endswith("/turn head"), "the slash term should be removed")
    app.js("FLOW.editor.commands.undo(); 0")
    time.sleep(0.3)
    kind = app.js("(() => { let out = null; FLOW.editor.state.doc.forEach((n) => { if (out === null && n.textContent.startsWith('Newcomen')) out = n.type.name; }); return out; })()")
    check(kind == "paragraph", f"one undo should bring the paragraph back: {kind}")


def test_date_and_symbol_insert_at_the_caret(app):
    app.fresh()
    app.settled(60)
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.3)
    app.browser.type(" ")
    slash(app, "date")
    press(app, "Enter")
    app.wait("!!FLOW.pop && FLOW.pop.querySelectorAll('.frow').length >= 3", 5, "the date formats")
    formats = app.js("[...FLOW.pop.querySelectorAll('.frow')].map((r) => r.textContent.trim())")
    check(any(str(time.localtime().tm_year) in item for item in formats), f"the date formats should show today: {formats}")
    press(app, "ArrowDown")
    press(app, "Enter")
    time.sleep(0.4)
    text = paragraph_text(app, "Newcomen")
    check(formats[1] in text and "/date" not in text, f"Enter should type the chosen date where the slash was: {text[-60:]!r}")
    app.js("FLOW.editor.chain().focus().toggleBold().run(); 0")
    app.js("insertSymbolPicker(); 0")
    app.wait("!!document.querySelector('.fsym .fsym-cell') && document.activeElement && !!document.activeElement.closest('.fsym')", 5, "the symbols picker")
    app.browser.type("euro")
    time.sleep(0.3)
    press(app, "Enter")
    time.sleep(0.4)
    check(paragraph_text(app, "Newcomen").endswith("€"), "the symbols search should type the euro sign at the caret")
    bold = app.js("(() => { const { $from } = FLOW.editor.state.selection; return ($from.nodeBefore && $from.nodeBefore.marks || []).some((m) => m.type.name === 'bold'); })()")
    check(bold, "an inserted symbol should keep the formatting at the caret")
    app.js("insertSymbolPicker(); 0")
    app.wait("!!document.querySelector('.fsym-group')", 5, "the symbols picker again")
    first = app.js("[document.querySelector('.fsym-group').textContent, document.querySelector('.fsym-cell').dataset.ch]")
    check(first == ["Recent", "€"], f"recent symbols should lead the picker: {first}")
    press(app, "ArrowRight")
    press(app, "ArrowDown")
    check(app.js("document.querySelectorAll('.fsym-cell.on').length") == 1, "arrow keys should move through the symbols")
    press(app, "Escape")
    time.sleep(0.4)
    check(app.js("!FLOW.pop"), "Escape should close the symbols picker")
    app.js("FLOW.editor.commands.undo(); 0")
    time.sleep(0.3)
    check(not paragraph_text(app, "Newcomen").endswith("€"), "a symbol should undo in one step")


def test_lists_link_and_comment_from_the_menu(app):
    app.fresh()
    app.settled(60)
    new_line(app)
    slash(app, "bullet")
    press(app, "Enter")
    time.sleep(0.3)
    check(app.js("flowBlockType()") == "bullet", "Bulleted list should start a bulleted list on an empty line")
    app.browser.type("point")
    press(app, "Enter")
    press(app, "Enter")
    slash(app, "numbered")
    press(app, "Enter")
    time.sleep(0.3)
    check(app.js("flowBlockType()") == "ordered", "Numbered list should start a numbered list")
    app.browser.type("step")
    press(app, "Enter")
    press(app, "Enter")
    slash(app, "link")
    press(app, "Enter")
    app.wait("!!document.querySelector('.finput .fpop-input')", 5, "the link box")
    app.browser.type("example.com")
    press(app, "Enter")
    time.sleep(0.3)
    check(app.js("FLOW.editor.isActive('rlink') || (FLOW.editor.state.doc.textContent.includes('https://example.com') || flowPrintSourceBetween(FLOW.editor.state.doc, 0, FLOW.editor.state.doc.content.size).includes('https://example.com'))"), "Link should insert a link at the caret")
    app.caret_to_paragraph("Newcomen")
    app.js("(() => { const ed = FLOW.editor; let at = null; ed.state.doc.descendants((n, p) => { if (at === null && n.isText && n.text.startsWith('Newcomen')) at = p + 3; }); ed.commands.setTextSelection(at); ed.commands.focus(); })()")
    count = app.js("NOTES.all.length")
    app.js("flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
    time.sleep(0.8)
    app.js("(() => { const s = document.querySelector('#palette .palette-search'); s.value = 'comment'; s.dispatchEvent(new Event('input')); })(); 0")
    time.sleep(0.4)
    app.js("document.querySelector('#palette .iv-results [title=Comment]').click(); 0")
    app.wait(f"NOTES.all.length === {count + 1}", 5, "a comment from the palette")
    check(app.js("NOTES.all[NOTES.all.length - 1].quote").startswith("Newcomen"), "Comment from Insert should comment on the word at the caret")


def test_blocks_land_where_the_slash_was(app):
    app.fresh()
    app.settled(60)
    app.js("(() => { const ed = FLOW.editor; let at = null; ed.state.doc.descendants((n, p) => { if (at === null && n.isTextblock && n.textContent.startsWith('Newcomen')) at = p + 2 + n.textContent.indexOf(' It burned'); }); ed.commands.setTextSelection(at); ed.commands.focus(); })()")
    time.sleep(0.3)
    slash(app, "page break")
    press(app, "Enter")
    time.sleep(0.6)
    seen = app.js("(() => { const out = []; FLOW.editor.state.doc.forEach((n) => out.push(n.type.name === 'figureBlock' ? `[${n.attrs.kind}]` : n.textContent.slice(0, 24))); const i = out.findIndex((t) => t.startsWith('Newcomen')); return out.slice(i, i + 3); })()")
    check(seen[1] == "[pagebreak]" and seen[2].startswith("It burned"), f"a block chosen mid-paragraph should split the paragraph at the slash: {seen}")
    check(not seen[0].endswith("/page break"), "the slash term should be gone")
    app.js("FLOW.editor.commands.undo(); 0")
    time.sleep(0.3)
    whole = paragraph_text(app, "Newcomen")
    check(whole and "It burned" in whole and "/page" not in whole, f"one undo should rejoin the paragraph: {whole!r}")


def test_palette_moves_with_arrow_keys(app):
    app.fresh()
    app.settled(60)
    app.caret_to_paragraph("Newcomen")
    app.js("flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
    time.sleep(0.8)
    check(app.js("document.activeElement.classList.contains('palette-search')"), "the search should have focus")
    check(app.js("getComputedStyle(document.getElementById('palette')).opacity") == "1", "the Insert palette should be fully visible once open")
    check(app.js("document.getElementById('palette').dataset.layout") == LAYOUT["name"], "Insert should open in the chosen layout")
    spot = lambda: app.js("(() => { const r = INSERT_PAL.active.getBoundingClientRect(); const s = INSERT_PAL.active.closest('.iv-scroll'); return [INSERT_PAL.active.title, Math.round(r.left), Math.round(r.top + s.scrollTop)]; })()")
    app.js("(() => { const cards = insertPaletteVisible(); const top = (c) => Math.round(c.getBoundingClientRect().top); const left = (c) => Math.round(c.getBoundingClientRect().left); const i = cards.findIndex((c, n) => c.classList.contains('iv-card') && cards[n + 1] && top(cards[n + 1]) === top(c) && cards.some((d) => top(d) > top(c) + 4 && left(d) === left(cards[n + 1]) && d.parentElement === c.parentElement)); insertPaletteActive(cards[i], true); })()")
    time.sleep(0.2)
    first = spot()
    press(app, "ArrowRight")
    second = spot()
    press(app, "ArrowDown")
    third = spot()
    check(second[1] > first[1] and abs(second[2] - first[2]) < 4, f"Right should move along the row: {first} {second}")
    check(third[2] > second[2] and abs(third[1] - second[1]) < 6, f"Down should move to the sample below: {second} {third}")
    check(app.js("document.activeElement.classList.contains('palette-search')"), "the search should keep focus while arrowing")
    time.sleep(0.3)
    check(app.js("document.querySelector('#palette .iv-peek .iv-title').textContent") == third[0], "the detail should follow the highlighted sample")
    before = app.js("document.querySelector('#palette .iv-fam.on').textContent")
    press(app, "ArrowDown", 1)
    time.sleep(0.8)
    after = app.js("document.querySelector('#palette .iv-fam.on').textContent")
    check(after != before, f"Alt+Down should jump to the next family: {before} -> {after}")
    app.js("document.querySelector('#palette .iv-fam:nth-child(6)').click(); 0")
    time.sleep(1.0)
    tab = app.js("document.querySelector('#palette .iv-fam.on').textContent")
    check(tab == app.js("document.querySelector('#palette .iv-fam:nth-child(6)').textContent"), f"choosing a family should scroll to it and light its tab: {tab}")
    app.browser.type("zzqx")
    time.sleep(0.3)
    check(app.js("document.querySelector('#palette .iv-results .iv-head').textContent").startswith("No matches"), "a search with no hits should say so")
    check(app.js("document.querySelectorAll('#palette .iv-results .iv-card, #palette .iv-results .iv-chip').length") > 0, "a search with no hits should still offer the closest things")
    press(app, "Escape")
    time.sleep(0.3)
    check(app.js("!document.getElementById('palette').hidden && document.querySelector('#palette .palette-search').value === ''"), "the first Escape should clear the search, not close Insert")
    press(app, "Escape")


def test_insert_looks_right_in_every_theme(app):
    for theme in ("periwinkle", "dark", "light"):
        app.fresh()
        app.js(f"localStorage.setItem('studio.theme', '{theme}'); 0")
        app.browser.go(app.url)
        app.settled(60)
        new_line(app)
        slash(app, "")
        ink = app.js("(() => { const row = document.querySelector('.fslash .frow .frow-main'); const box = document.querySelector('.fslash'); return [getComputedStyle(row).color, getComputedStyle(box).backgroundColor]; })()")
        check(ink[0] != ink[1], f"slash rows must be readable in {theme}: {ink}")
        close_slash(app)
        app.js("insertSymbolPicker(); 0")
        app.wait("!!document.querySelector('.fsym-cell')", 5, "the symbols picker")
        ink = app.js("(() => { const cell = document.querySelector('.fsym-cell'); const box = document.querySelector('.fsym'); return [getComputedStyle(cell).color, getComputedStyle(box).backgroundColor]; })()")
        check(ink[0] != ink[1], f"symbols must be readable in {theme}: {ink}")
        press(app, "Escape")
    app.js("localStorage.removeItem('studio.theme'); 0")


FAKE_KITS = """(() => {
  if (window.__fake) return TEMPLATES.length;
  window.__fake = true;
  const groups = ['Charts', 'Diagrams', 'Maths', 'Science', 'Forms', 'Planning', 'Media', 'Publishing', 'Code', 'Humanities', 'Zeta probe'];
  for (let g = 0; g < groups.length; g += 1) {
    const kinds = [];
    for (let i = 0; i < 37; i += 1) kinds.push({ kind: `probe${g}x${i}`, label: `${groups[g]} probe ${i}`, icon: 'diagram', words: `alpha${i} sample`, template: [`:::probe${g}x${i}`, ':::'] });
    registerKit({ group: groups[g], kinds });
  }
  return TEMPLATES.length;
})()"""


def test_four_hundred_kinds_stay_fast(app):
    app.fresh()
    app.settled(60)
    total = app.js(FAKE_KITS)
    check(total >= 400, f"the probe should register hundreds of kinds: {total}")
    app.caret_to_paragraph("Newcomen")
    timing = app.js("""new Promise((done) => {
      const add = document.querySelector('#fbar .fpick.addmenu');
      const t0 = performance.now();
      flowAddMenu(add);
      requestAnimationFrame(() => requestAnimationFrame(() => done(performance.now() - t0)));
    })""")
    rows = app.js("document.querySelectorAll('#palette .iv-card, #palette .iv-chip').length")
    check(rows >= 400, f"every kind should be listed: {rows}")
    groups = app.js("[...document.querySelectorAll('#palette .iv-sub')].map((t) => t.textContent)")
    family = app.js("insertFamily('Zeta probe')")
    check("Zeta probe" in groups and family == "More", f"an unknown group should appear by itself in More: {family} {groups[-5:]}")
    check(app.js("insertFamily('Quantum chemistry')") == "Science", "an unknown group should be guessed into a sensible family")
    opened_again = app.js("""new Promise((done) => {
      const add = document.querySelector('#fbar .fpick.addmenu');
      conceal(document.getElementById('palette'));
      setTimeout(() => { const t0 = performance.now(); flowAddMenu(add); requestAnimationFrame(() => requestAnimationFrame(() => done(performance.now() - t0))); }, 500);
    })""")
    typing = app.js("""(() => { const s = document.querySelector('#palette .palette-search'); const out = []; let text = ''; for (const ch of 'probe 3') { text += ch; const t0 = performance.now(); s.value = text; s.dispatchEvent(new Event('input')); document.body.offsetHeight; out.push(performance.now() - t0); } return out; })()""")
    found = app.js("[...document.querySelectorAll('#palette .iv-results .iv-card')].map((r) => r.title)")
    check(found and "probe" in found[0].lower(), f"search should find the probe kinds: {found[:5]}")
    words = app.js("""(() => { const s = document.querySelector('#palette .palette-search'); s.value = 'alpha12'; s.dispatchEvent(new Event('input')); return [...document.querySelectorAll('#palette .iv-results .iv-card')].map((r) => r.title).slice(0, 3); })()""")
    check(words and words[0].endswith("probe 12"), f"search should use a kind's own search words: {words}")
    arrows = app.js("""(() => { const s = document.querySelector('#palette .palette-search'); s.value = ''; s.dispatchEvent(new Event('input')); s.focus(); const out = []; for (let i = 0; i < 60; i += 1) { const t0 = performance.now(); s.dispatchEvent(new KeyboardEvent('keydown', { key: 'ArrowDown', bubbles: true, cancelable: true })); document.body.offsetHeight; out.push(performance.now() - t0); } return [out.reduce((a, b) => a + b, 0) / out.length, Math.max(...out), INSERT_PAL.active && INSERT_PAL.active.title]; })()""")
    app.js("conceal(document.getElementById('palette')); 0")
    new_line(app)
    slash_ms = app.js("""(() => { const t0 = performance.now(); FLOW.editor.commands.insertContent('/'); return performance.now() - t0; })()""")
    app.wait("!!FLOW.slash", 5, "the slash menu")
    slash_rows = app.js("FLOW.slash.list.length")
    slash_arrow = app.js("""(() => { const out = []; for (let i = 0; i < 40; i += 1) { const t0 = performance.now(); flowSlashKey(new KeyboardEvent('keydown', { key: 'ArrowDown' })); document.body.offsetHeight; out.push(performance.now() - t0); } return Math.max(...out); })()""")
    close_slash(app)
    print(f"     open {timing:.0f}ms, reopen {opened_again:.0f}ms, search keys max {max(typing):.1f}ms, arrows avg {arrows[0]:.2f}ms max {arrows[1]:.1f}ms, slash open {slash_ms:.0f}ms with {slash_rows} rows, slash arrow max {slash_arrow:.1f}ms", flush=True)
    check(timing < 250, f"Insert should open fast with {rows} kinds: {timing:.0f}ms")
    check(opened_again < 120, f"reopening Insert should be instant: {opened_again:.0f}ms")
    check(max(typing) < 40, f"each search keystroke should be quick: {typing}")
    check(arrows[1] < 16, f"arrowing should never drop a frame: {arrows}")
    check(slash_ms < 120 and slash_arrow < 16, f"the slash menu should stay quick: {slash_ms:.0f}ms open, {slash_arrow:.1f}ms per arrow")


def test_star_keeps_favourites_on_top(app):
    app.fresh()
    app.settled(60)
    app.js("localStorage.removeItem('studio.insert.starred'); 0")
    app.caret_to_paragraph("Newcomen")
    app.js("flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
    time.sleep(0.8)
    app.js("(() => { const row = [...document.querySelectorAll('#palette .iv-card')].find((r) => r.title === 'Timeline'); const r = row.getBoundingClientRect(); row.dispatchEvent(new PointerEvent('pointermove', { bubbles: true, clientX: r.left + 5, clientY: r.top + 5 })); })()")
    time.sleep(0.3)
    check(app.js("document.querySelector('#palette .iv-peek .iv-title').textContent") == "Timeline", "pointing at a block should show it in the detail")
    app.js("document.querySelector('#palette .iv-starbtn').focus(); 0")
    press(app, "Enter")
    time.sleep(0.4)
    time.sleep(0.3)
    first = app.js("[document.querySelector('#palette .iv-sec').dataset.family, document.querySelector('#palette .iv-card').title]")
    check(first == ["For you", "Timeline"], f"a starred block should lead Insert: {first}")
    check(app.js("document.querySelector('#palette .iv-starbtn').getAttribute('aria-pressed')") == "true", "the star should show it is on")
    app.js("conceal(document.getElementById('palette')); 0")
    new_line(app)
    slash(app, "")
    lead = app.js("[FLOW.slash.list[0].group, FLOW.slash.list[0].label]")
    check(lead == ["Starred", "Timeline"], f"starred blocks should lead the slash menu too: {lead}")
    close_slash(app)
    app.js("localStorage.removeItem('studio.insert.starred'); 0")


def test_thumbnails_cover_every_block():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "engine"))
    import make_thumbs

    ids = make_thumbs.template_ids()
    folder = Path(__file__).resolve().parents[1] / "previews" / "thumbs"
    missing = [kind for kind in ids if not (folder / f"{kind}.webp").exists()]
    total = sum(path.stat().st_size for path in folder.glob("*.webp"))
    check(not missing, f"every block should have a thumbnail (run engine/make_thumbs.py): {missing[:12]}")
    check(total < 4 * 1024 * 1024, f"thumbnails should stay small: {total // 1024} KB")


def test_samples_speak_to_everyone():
    school = re.compile(r"\b(students?|pupils?|homework|examiners?|classroom|revision|school day|class [a-c]|classes\.id|exam tomorrow|my child)\b", re.I)
    shown = re.compile(r"\b(template|starter|hint|example|sample|placeholder|argTitle|intro|items)\s*:")
    folder = Path(__file__).resolve().parents[1]
    found = []
    for file in sorted(folder.glob("kit*.js")) + [folder / "insert-items.js"]:
        for number, line in enumerate(file.read_text(encoding="utf-8").splitlines(), 1):
            if shown.search(line) and not re.match(r"\s*words\s*:", line) and school.search(line):
                found.append(f"{file.name}:{number} {school.findall(line)}")
    check(not found, f"block samples are for everyone, not only schools: {found}")


def test_every_starter_builds(app):
    import subprocess
    import tempfile

    app.fresh()
    starters = app.js("(() => { const was = S.source; const out = TEMPLATES.filter((t) => !t.upload).map((t) => { const lines = flowWithId(templateStarter(t)); S.source += `\\n${lines.join('\\n')}`; return [t.id, lines]; }); S.source = was; return out; })()")
    body = "\n\n".join(f"Next: {ident}\n\n" + "\n".join(lines) for ident, lines in starters)
    with tempfile.TemporaryDirectory() as folder:
        essay = Path(folder) / "starters.txt"
        essay.write_text("title: Starters\n---\n\n" + body + "\n", encoding="utf-8")
        engine = Path(__file__).resolve().parents[2] / "engine" / "build.py"
        done = subprocess.run([sys.executable, str(engine), str(essay), str(Path(folder) / "starters.pdf")], capture_output=True, text=True, encoding="utf-8", timeout=900)
    errors = [line for line in done.stdout.splitlines() if line.startswith("ERROR")]
    check(done.returncode == 0 and not errors, f"every new block should build before it is filled in: {errors[:8]}{done.stderr[-300:]}")


def test_cards_show_the_cropped_thumbnail(app):
    from PIL import Image

    app.fresh()
    app.js("flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
    app.wait("[...document.querySelectorAll('#palette .iv-card img')].filter((i) => i.getClientRects().length).slice(0, 6).every((i) => i.complete && i.naturalWidth)", 10, "the first card pictures")
    shown = app.js("[...document.querySelectorAll('#palette .iv-card img')].filter((i) => i.getClientRects().length).slice(0, 6).map((i) => [i.getAttribute('src'), i.naturalWidth, i.naturalHeight])")
    app.js("conceal(document.getElementById('palette')); 0")
    folder = Path(__file__).resolve().parents[1]
    wrong = [[src, [wide, tall], list(Image.open(folder / src).size)] for src, wide, tall in shown if list(Image.open(folder / src).size) != [wide, tall]]
    check(len(shown) == 6 and not wrong, f"a card should show its own thumbnail file, not another picture: {wrong}")


def test_heading_for_the_detail_keeps_the_card(app):
    app.fresh()
    app.js("flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
    app.wait("document.querySelectorAll('#palette .iv-card').length > 3", 10, "the Insert cards")
    time.sleep(0.8)
    spots = app.js(
        """(() => { const box = (el) => { const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; };
            const scroll = document.querySelector('#palette .iv-scroll').getBoundingClientRect();
            const cards = [...document.querySelectorAll('#palette .iv-card')].filter((c) => { const r = c.getBoundingClientRect(); return r.top > scroll.top + 40 && r.bottom < scroll.bottom; });
            const first = cards[0]; const far = cards.find((c) => c !== first && c.getBoundingClientRect().left > first.getBoundingClientRect().right) || cards[1];
            return { first: box(first), far: box(far), name: first.title, other: far.title }; })()"""
    )
    move = lambda x, y: app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    title = lambda: app.js("(document.querySelector('#palette .iv-peek .iv-title') || {}).textContent || ''")
    move(spots["first"][0] - 6, spots["first"][1] - 6)
    move(*spots["first"])
    app.wait(f"(document.querySelector('#palette .iv-peek .iv-title') || {{}}).textContent === {json.dumps(spots['name'])}", 5, "the detail of the first card")
    time.sleep(0.4)
    goal = app.js("(() => { const r = document.querySelector('#palette .iv-peek .iv-acts').lastElementChild.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    steps = 40
    crossed = set()
    for index in range(1, steps + 1):
        x = spots["first"][0] + (goal[0] - spots["first"][0]) * index / steps
        y = spots["first"][1] + (goal[1] - spots["first"][1]) * index / steps
        move(x, y)
        crossed.add(app.js(f"(() => {{ const c = document.elementFromPoint({x}, {y}); const card = c && c.closest('.iv-card, .iv-chip'); return card ? card.title : ''; }})()"))
        time.sleep(0.012)
    time.sleep(0.5)
    check(title() == spots["name"], f"moving to the detail buttons should keep {spots['name']} shown, got {title()} after crossing {sorted(crossed - {''})}")
    move(spots["far"][0] + 4, spots["far"][1] + 4)
    move(*spots["far"])
    time.sleep(0.6)
    check(title() == spots["other"], f"resting on {spots['other']} should show it, got {title()}")
    move(spots["first"][0] + 5, spots["first"][1])
    move(*spots["first"])
    time.sleep(0.12)
    check(title() == spots["name"], f"moving away from the detail should switch at once, got {title()}")
    app.js("conceal(document.getElementById('palette')); 0")


def test_a_block_opens_bigger(app):
    app.fresh()
    app.js("flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
    app.wait("document.querySelectorAll('#palette .iv-card').length > 3", 10, "the Insert cards")
    time.sleep(0.8)
    words = app.js("FLOW.editor.state.doc.textContent.length")
    open_view = "!!document.querySelector('.help-view:not(.leaving)')"
    menu_open = "!document.getElementById('palette').hidden && !document.getElementById('palette').classList.contains('leaving')"
    key = lambda name, code: [app.browser.send("Input.dispatchKeyEvent", {"type": kind, "key": name, "code": name, "windowsVirtualKeyCode": code}) for kind in ("keyDown", "keyUp")]
    card = "(() => { const scroll = document.querySelector('#palette .iv-scroll').getBoundingClientRect(); return [...document.querySelectorAll('#palette .iv-card')].find((c) => { const r = c.getBoundingClientRect(); return r.top > scroll.top + 40 && r.bottom < scroll.bottom; }); })()"
    spot = app.js(f"(() => {{ const r = {card}.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 3]; }})()")
    name = app.js(f"{card}.title")
    for kind in ("mousePressed", "mouseReleased"):
        app.browser.send("Input.dispatchMouseEvent", {"type": kind, "x": spot[0], "y": spot[1], "button": "right", "clickCount": 1})
    app.wait(open_view, 5, "the bigger view after a right-click")
    app.wait("(() => { const i = document.querySelector('.help-view img'); return !!i && i.complete && i.naturalWidth > 0; })()", 8, "the bigger picture to load")
    shown = app.js("(() => { const i = document.querySelector('.help-view img'); const r = i.getBoundingClientRect(); return [document.querySelector('.help-view .help-title').textContent.trim(), Math.round(r.width), Math.round(r.height)]; })()")
    check(shown[0] == name, f"the bigger view should show {name}, got {shown[0]}")
    small = app.js(f"(() => {{ const r = {card}.querySelector('.iv-sheet').getBoundingClientRect(); return [Math.round(r.width), Math.round(r.height)]; }})()")
    check(shown[1] > small[0] * 1.5 or shown[2] > small[1] * 1.5, f"the bigger view should be clearly bigger than the card: {shown[1:]} against {small}")
    dense = app.js("new Promise((done) => { const i = document.querySelector('.help-view img'); const probe = new Image(); probe.onload = () => done([probe.naturalWidth, i.getBoundingClientRect().width]); probe.src = i.currentSrc; })")
    check(dense[0] >= dense[1] * 2 - 2, f"the bigger picture should carry two image pixels per screen pixel to stay sharp on a 2x screen: {dense}")
    check(app.js(menu_open), "the Insert menu should stay open behind the bigger view")
    key("Escape", 27)
    app.wait(f"!({open_view})", 5, "Escape to close the bigger view")
    check(app.js(menu_open), "Escape should close the bigger view first and leave the menu open")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0] - 4, "y": spot[1] - 4})
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0], "y": spot[1]})
    time.sleep(0.5)
    zoom = app.js(f"(() => {{ const r = {card}.querySelector('.iv-zoom').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, getComputedStyle({card}.querySelector('.iv-zoom')).opacity]; }})()")
    check(float(zoom[2]) > 0.5, f"a card under the pointer should show its bigger button: opacity {zoom[2]}")
    app.browser.click(zoom[0], zoom[1])
    app.wait(open_view, 5, "the bigger view from the card's button")
    check(app.js("FLOW.editor.state.doc.textContent.length") == words and app.js(menu_open), "the bigger button should not insert the block")
    key("Escape", 27)
    app.wait(f"!({open_view})", 5, "Escape to close the bigger view")
    look = app.js("(() => { const r = document.querySelector('#palette .iv-look').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.click(*look)
    app.wait(open_view, 5, "the bigger view from the detail picture")
    key("Enter", 13)
    app.wait(f"!({open_view})", 5, "Enter to insert from the bigger view")
    app.wait("document.getElementById('palette').hidden || document.getElementById('palette').classList.contains('leaving')", 5, "the menu to close after inserting")


def test_real_catalogue_budgets(app):
    app.fresh()
    app.settled(60)
    app.caret_to_paragraph("Newcomen")
    app.js("conceal(document.getElementById('palette')); 0")
    first = app.js("""new Promise((done) => { const t0 = performance.now(); flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); requestAnimationFrame(() => requestAnimationFrame(() => done(performance.now() - t0))); })""")
    app.js("conceal(document.getElementById('palette')); 0")
    time.sleep(0.6)
    again = app.js("""new Promise((done) => { const t0 = performance.now(); flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); requestAnimationFrame(() => requestAnimationFrame(() => done(performance.now() - t0))); })""")
    time.sleep(0.8)
    keys = app.js("""(() => { const s = document.querySelector('#palette .palette-search'); const out = []; let text = ''; for (const ch of 'chart') { text += ch; const t0 = performance.now(); s.value = text; s.dispatchEvent(new Event('input')); document.body.offsetHeight; out.push(performance.now() - t0); } s.value = ''; s.dispatchEvent(new Event('input')); return out; })()""")
    frames = app.js("""new Promise((done) => { const box = document.querySelector('#palette .iv-scroll'); const gaps = []; let last = 0; let n = 0; const tick = (now) => { if (last) gaps.push(now - last); last = now; box.scrollTop += 90; n += 1; if (n < 70) requestAnimationFrame(tick); else { gaps.sort((a, b) => a - b); done([gaps[Math.floor(gaps.length * 0.95)], gaps[gaps.length - 1]]); } }; requestAnimationFrame(tick); })""")
    count = app.js("document.querySelectorAll('#palette .iv-card, #palette .iv-chip').length")
    app.js("conceal(document.getElementById('palette')); 0")
    print(f"     {count} items: open {first:.0f}ms, reopen {again:.0f}ms, keys max {max(keys):.1f}ms, scroll frame p95 {frames[0]:.1f}ms max {frames[1]:.1f}ms", flush=True)
    check(again < 150, f"Insert should open in under 150 ms: {again:.0f}")
    check(sorted(keys)[len(keys) // 2] < 16 and max(keys) < 33, f"a search keystroke should usually take under a frame (16 ms) and never two (33 ms): {keys}")
    check(frames[0] < 34, f"scrolling Insert should stay smooth: {frames}")


def test_a_sample_travels_or_drops_onto_the_page(app):
    app.fresh()
    app.settled(60)
    app.caret_to_paragraph("Newcomen")
    app.js("flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
    time.sleep(0.9)
    tables = app.js("document.querySelectorAll('.fb[data-kind=table]').length")
    app.js("(() => { const card = [...document.querySelectorAll('#palette .iv-card')].find((c) => c.title === 'Table'); card.scrollIntoView({ block: 'nearest' }); })()")
    time.sleep(0.3)
    x, y = app.js("(() => { const card = [...document.querySelectorAll('#palette .iv-card')].find((c) => c.title === 'Table'); const r = card.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 3]; })()")
    app.browser.click(x, y)
    time.sleep(0.12)
    flying = app.js("!!document.querySelector('.iv-ghost') && document.querySelector('.iv-ghost').getAnimations().length > 0")
    app.wait(f"document.querySelectorAll('.fb[data-kind=table]').length === {tables + 1}", 10, "the table")
    time.sleep(0.8)
    check(flying, "the sample should travel to where the block lands")
    check(not app.js("!!document.querySelector('.iv-ghost')"), "the travelling sample should be gone afterwards")
    app.js("closePanel && closePanel(); closeSheet && closeSheet(); 0")
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.4)
    app.js("flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
    time.sleep(0.9)
    timelines = app.js("document.querySelectorAll('.fb[data-kind=timeline]').length")
    sx, sy = app.js("(() => { const card = [...document.querySelectorAll('#palette .iv-card')].find((c) => c.title === 'Timeline'); card.scrollIntoView({ block: 'nearest' }); const r = card.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 3]; })()")
    under = app.js(f"(() => {{ const e = document.elementFromPoint({sx}, {sy}); const c = e && e.closest('.iv-card'); return c ? c.title : String(e && e.className); }})()")
    check(under == "Timeline", f"the Timeline sample should be under the pointer: {under}")
    tx, ty = app.js("(() => { const p = [...document.querySelectorAll('.flow-doc > p')].find((n) => n.textContent.startsWith('Newcomen')); const r = p.getBoundingClientRect(); const bar = document.getElementById('fbar').getBoundingClientRect().bottom; const y = Math.min(r.bottom - 6, innerHeight - 70); return [r.left + 80, Math.max(y, r.top + r.height / 2 + 6, bar + 10)]; })()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": sx, "y": sy, "button": "left", "clickCount": 1})
    for i in range(1, 13):
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": sx + (tx - sx) * i / 12, "y": sy + (ty - sy) * i / 12, "button": "left", "buttons": 1})
        time.sleep(0.03)
    time.sleep(0.2)
    line = app.js(f"[!!document.querySelector('.iv-drop.on'), !!INSERT_PAL.drag && INSERT_PAL.drag.live, (() => {{ let e = document.elementFromPoint({tx}, {ty}); const out = []; while (e && out.length < 4) {{ out.push(e.tagName + '.' + String(e.className).slice(0, 24) + '#' + e.id); e = e.parentElement; }} return out.join(' < '); }})(), {tx}, {ty}]")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": tx, "y": ty, "button": "left", "clickCount": 1})
    check(line[0], f"dragging a sample over the page should show where it will land: {line}")
    app.wait(f"document.querySelectorAll('.fb[data-kind=timeline]').length === {timelines + 1}", 10, "the dropped timeline")
    order = app.js("(() => { const out = []; FLOW.editor.state.doc.forEach((n) => out.push(n.type.name === 'figureBlock' ? n.attrs.kind : n.textContent.slice(0, 8))); const i = out.findIndex((t) => t.startsWith('Newcomen')); return out.slice(i, i + 2); })()")
    check(order[1] == "timeline", f"the dropped block should land right after the paragraph it was dropped on: {order}")


def palette_geometry(app):
    return app.js("""(() => {
      const p = document.getElementById('palette');
      const r = p.getBoundingClientRect();
      const bar = document.getElementById('fbar').getBoundingClientRect();
      const foot = document.getElementById('statusbar');
      const floor = foot && getComputedStyle(foot).display !== 'none' ? foot.getBoundingClientRect().top : innerHeight;
      const outside = [];
      const within = (n, box) => { const b = n.getBoundingClientRect(); return !b.width || (b.left >= box.left - 1 && b.right <= box.right + 1 && b.top >= box.top - 1 && b.bottom <= box.bottom + 1); };
      p.querySelectorAll('.palette-head > :not(.iv-snap), .iv-peek button, .iv-peek .iv-look, .iv-peek .iv-title, .iv-famwrap').forEach((n) => { if (!within(n, r)) outside.push(String(n.className)); });
      const scroll = p.querySelector('.iv-scroll').getBoundingClientRect();
      const seen = [...p.querySelectorAll('.iv-scroll .iv-card, .iv-scroll .iv-chip, .iv-scroll .iv-head, .iv-scroll .iv-sub')].filter((n) => { const b = n.getBoundingClientRect(); return b.height && b.bottom > scroll.top && b.top < scroll.bottom; }).slice(0, 40);
      const hits = [];
      seen.forEach((a, i) => seen.slice(i + 1).forEach((b) => { if (a.contains(b) || b.contains(a)) return; const x = a.getBoundingClientRect(); const y = b.getBoundingClientRect(); const w = Math.min(x.right, y.right) - Math.max(x.left, y.left); const h = Math.min(x.bottom, y.bottom) - Math.max(x.top, y.top); if (w > 2 && h > 2 && !(a.classList.contains('iv-head') || b.classList.contains('iv-head'))) hits.push([a.title || a.textContent.slice(0, 20), b.title || b.textContent.slice(0, 20)]); }));
      const head = p.querySelector('.palette-head').getBoundingClientRect();
      const tab = p.querySelector('.iv-fam.on');
      const nav = p.querySelector('.iv-fams').getBoundingClientRect();
      const tb = tab ? tab.getBoundingClientRect() : null;
      return { rect: [r.left, r.top, r.right, r.bottom], vw: innerWidth, vh: innerHeight, below: r.top >= bar.bottom - 1, above: r.bottom <= floor + 1, outside, hits, headClear: document.elementFromPoint(head.left + 30, head.top + head.height / 2) && p.contains(document.elementFromPoint(head.left + 30, head.top + head.height / 2)), tabSeen: !!tb && tb.left >= nav.left - 1 && tb.right <= nav.right + 1 && tb.top >= nav.top - 1 && tb.bottom <= nav.bottom + 1, cards: seen.length };
    })()""")


def test_layout_fits_every_size(app):
    for width, height, size in ((1440, 900, None), (1280, 760, None), (1280, 760, "1.4"), (1440, 900, "1.4")):
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": 1, "mobile": False})
        app.fresh()
        if size:
            app.js(f"localStorage.setItem('studio.size', '{size}'); 0")
            app.browser.go(app.url)
        app.settled(60)
        app.caret_to_paragraph("Newcomen")
        app.js("flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
        time.sleep(1.0)
        label = f"{LAYOUT['name']} at {width}x{height}" + (" XL" if size else "")
        for step in ("open", "family", "search"):
            if step == "family":
                app.js("document.querySelectorAll('#palette .iv-fam')[7].click(); 0")
                time.sleep(1.2)
            if step == "search":
                app.js("(() => { const s = document.querySelector('#palette .palette-search'); s.value = 'chart'; s.dispatchEvent(new Event('input')); })()")
                time.sleep(0.5)
            geo = palette_geometry(app)
            left, top, right, bottom = geo["rect"]
            check(left >= 0 and top >= 0 and right <= geo["vw"] and bottom <= geo["vh"], f"{label} {step}: Insert should sit inside the window: {geo['rect']}")
            check(geo["below"] and geo["above"], f"{label} {step}: Insert should sit between the toolbar and the status bar: {geo['rect']}")
            check(not geo["outside"], f"{label} {step}: nothing should be clipped: {geo['outside']}")
            check(not geo["hits"], f"{label} {step}: nothing should overlap: {geo['hits'][:4]}")
            check(geo["headClear"], f"{label} {step}: the search should not sit under anything")
            check(geo["cards"] > 2, f"{label} {step}: samples should be visible: {geo['cards']}")
            if step == "family":
                check(geo["tabSeen"], f"{label}: the current family should be marked and in view")
        app.js("(() => { const s = document.querySelector('#palette .palette-search'); s.value = ''; s.dispatchEvent(new Event('input')); })()")
        press(app, "Escape")
        time.sleep(0.5)
        check(app.js("document.getElementById('palette').hidden"), f"{label}: Escape should close Insert")
        app.js("flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
        time.sleep(0.8)
        x, y = app.js("(() => { const r = document.getElementById('palette').getBoundingClientRect(); const s = document.getElementById('statusbar').getBoundingClientRect(); return [Math.max(6, r.left - 6 > 6 ? r.left - 6 : r.right + 6 < innerWidth - 6 ? r.right + 6 : innerWidth / 2), s.top - 4 > r.bottom ? s.top - 4 : r.bottom + 4]; })()")
        app.browser.click(x, y)
        time.sleep(0.6)
        check(app.js("document.getElementById('palette').hidden"), f"{label}: a click outside should close Insert")
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1440, "height": 900, "deviceScaleFactor": 1, "mobile": False})
    app.js("localStorage.removeItem('studio.size'); 0")


def test_layout_flyout_switches_and_tells_the_truth(app):
    app.fresh()
    app.settled(60)
    app.caret_to_paragraph("Newcomen")
    app.js("flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
    time.sleep(0.9)
    start = LAYOUT["name"]
    bx, by = app.js("(() => { const r = document.querySelector('#palette .iv-layout').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    corner = app.js("(() => { const b = document.querySelector('#palette .iv-layout').getBoundingClientRect(); const h = document.querySelector('#palette .palette-head').getBoundingClientRect(); return h.right - b.right < 24 && b.top - h.top < 20; })()")
    check(corner, "the layout button should sit in the top right corner of the menu")
    app.browser.click(bx, by)
    time.sleep(0.5)
    minis = app.js("[...document.querySelectorAll('#palette .iv-snap .iv-mini')].map((m) => [m.dataset.layout, m.getAttribute('aria-label'), m.title, m.classList.contains('on'), m.getAttribute('aria-checked')])")
    check(app.js("(() => { const s = document.querySelector('#palette .iv-snap'); return !s.hidden && getComputedStyle(s).display !== 'none'; })()"), "the layout flyout should open")
    check([m[0] for m in minis] == LAYOUTS, f"the flyout should show three miniatures: {minis}")
    check([m[1] for m in minis] == ["Gallery", "Side sheet", "Dropdown"] and all(m[1] == m[2] for m in minis), f"each miniature should have a name and a tooltip: {minis}")
    check([m[0] for m in minis if m[3] and m[4] == "true"] == [start], f"the current layout should be marked: {minis}")
    pictures = app.js("Object.fromEntries([...document.querySelectorAll('#palette .iv-mini')].map((m) => { const b = m.querySelector('.iv-board').getBoundingClientRect(); const k = m.querySelector('.iv-block').getBoundingClientRect(); return [m.dataset.layout, [(k.left - b.left) / b.width, (k.top - b.top) / b.height, k.width / b.width, k.height / b.height]]; }))")
    check(abs(app.js("(() => { const b = document.querySelector('#palette .iv-board').getBoundingClientRect(); return b.width / b.height - innerWidth / innerHeight; })()")) < 0.05, "each miniature should have the window's proportions")
    order = [name for name in LAYOUTS if name != start] + [start]
    for name in order:
        if app.js("document.querySelector('#palette .iv-snap').hidden"):
            app.browser.click(bx, by)
            time.sleep(0.5)
        mx, my = app.js(f"(() => {{ const r = document.querySelector('#palette .iv-mini[data-layout={name}]').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
        app.browser.click(mx, my)
        time.sleep(0.8)
        state = app.js("[document.getElementById('palette').dataset.layout, localStorage.getItem('studio.insertLayout'), document.querySelector('#palette .iv-snap').hidden, document.getElementById('palette').hidden]")
        check(state == [name, name, True, False], f"choosing {name} should switch the layout, store it, close the flyout and keep Insert open: {state}")
        real = app.js("(() => { const r = document.getElementById('palette').getBoundingClientRect(); return [r.left / innerWidth, r.top / innerHeight, r.width / innerWidth, r.height / innerHeight]; })()")
        drawn = pictures[name]
        check(all(abs(a - b) < 0.025 for a, b in zip(real, drawn)), f"the {name} miniature should show where the menu really sits: drawn {[round(v, 3) for v in drawn]} real {[round(v, 3) for v in real]}")
        bx, by = app.js("(() => { const r = document.querySelector('#palette .iv-layout').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.js("(() => { const s = document.querySelector('#palette .palette-search'); s.focus(); s.value = 'map'; s.dispatchEvent(new Event('input')); })()")
    time.sleep(0.3)
    press(app, "ArrowRight")
    picked = app.js("INSERT_PAL.active.title")
    app.js("document.querySelector('#palette .iv-layout').focus(); 0")
    press(app, "Enter")
    time.sleep(0.5)
    focus = app.js("[document.activeElement.classList.contains('iv-mini'), document.activeElement.dataset.layout]")
    check(focus == [True, start], f"Enter on the layout button should open the flyout on the current layout: {focus}")
    press(app, "ArrowRight")
    moved = app.js("document.activeElement.dataset.layout")
    target = LAYOUTS[(LAYOUTS.index(start) + 1) % 3]
    check(moved == target, f"arrow keys should move between the miniatures: {moved}")
    press(app, "Escape")
    time.sleep(0.4)
    check(app.js("[document.querySelector('#palette .iv-snap').hidden, document.getElementById('palette').hidden, document.activeElement.classList.contains('iv-layout')]") == [True, False, True], "Escape should close only the flyout and return to its button")
    press(app, "Enter")
    time.sleep(0.4)
    press(app, "ArrowRight")
    press(app, "Enter")
    time.sleep(0.8)
    kept = app.js("[document.getElementById('palette').dataset.layout, document.querySelector('#palette .palette-search').value, INSERT_PAL.active && INSERT_PAL.active.title, !!document.querySelector('#palette .iv-results:not([hidden])')]")
    check(kept == [target, "map", picked, True], f"switching should keep the search and the selected sample: {kept}")
    app.js("(() => { const s = document.querySelector('#palette .palette-search'); s.value = ''; s.dispatchEvent(new Event('input')); })()")
    app.js("document.querySelectorAll('#palette .iv-fam')[5].click(); 0")
    time.sleep(1.2)
    seen = app.js("(() => { const s = document.querySelector('#palette .iv-scroll').getBoundingClientRect(); const c = insertPaletteVisible().find((n) => { const r = n.getBoundingClientRect(); return r.top >= s.top && r.bottom <= s.bottom; }); insertPaletteActive(c, false); return c.title; })()")
    app.js(f"insertSetLayout('{start}'); 0")
    time.sleep(0.8)
    still = app.js("(() => { const s = document.querySelector('#palette .iv-scroll').getBoundingClientRect(); const r = INSERT_PAL.active.getBoundingClientRect(); return [INSERT_PAL.active.title, r.top >= s.top - 2 && r.bottom <= s.bottom + 2]; })()")
    check(still == [seen, True], f"switching should keep the place in the list: {seen} -> {still}")
    app.js("conceal(document.getElementById('palette')); 0")
    app.js(f"localStorage.setItem('studio.insertLayout', '{start}'); 0")


STATIC = [test_thumbnails_cover_every_block, test_samples_speak_to_everyone]

def test_insert_lights_nothing_under_a_parked_cursor(app):
    app.fresh()
    app.settled(60)
    app.caret_to_paragraph("Newcomen")
    mouse = lambda x, y: app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y, "button": "none", "buttons": 0})
    mouse(470, 330)
    time.sleep(0.4)
    app.js("flowAddMenu(document.querySelector('#fbar .fpick.addmenu')); 0")
    time.sleep(1.2)
    under = "(() => { const el = document.elementFromPoint(%d, %d); const card = el && el.closest('.iv-card, .iv-chip'); return [document.documentElement.hasAttribute('data-hover-still'), Boolean(card), card ? card.matches(':hover') : false]; })()"
    seen = app.js(under % (470, 330))
    check(seen[0] and seen[1], f"Insert opening under a parked cursor must not hover the card beneath it: {seen}")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseWheel", "x": 470, "y": 330, "deltaX": 0, "deltaY": 300})
    time.sleep(0.8)
    check(app.js(under % (470, 330))[0], "scrolling Insert under a parked cursor must not hover anything")
    mouse(476, 336)
    time.sleep(0.5)
    seen = app.js(under % (476, 336))
    check(not seen[0] and (not seen[1] or seen[2]), f"moving the mouse should hover again: {seen}")
    press(app, "Escape")
    press(app, "Escape")


TESTS = [
    test_slash_and_palette_list_the_same_things,
    test_slash_search_understands_common_words,
    test_recent_items_lead_an_empty_menu,
    test_turn_into_changes_the_current_paragraph,
    test_date_and_symbol_insert_at_the_caret,
    test_lists_link_and_comment_from_the_menu,
    test_blocks_land_where_the_slash_was,
    test_palette_moves_with_arrow_keys,
    test_insert_looks_right_in_every_theme,
    test_star_keeps_favourites_on_top,
    test_four_hundred_kinds_stay_fast,
    test_real_catalogue_budgets,
    test_a_sample_travels_or_drops_onto_the_page,
    test_layout_fits_every_size,
    test_layout_flyout_switches_and_tells_the_truth,
    test_insert_lights_nothing_under_a_parked_cursor,
    test_cards_show_the_cropped_thumbnail,
    test_heading_for_the_detail_keeps_the_card,
    test_a_block_opens_bigger,
    test_every_starter_builds,
]

ONCE = [test_layout_flyout_switches_and_tells_the_truth, test_cards_show_the_cropped_thumbnail, test_insert_lights_nothing_under_a_parked_cursor, test_every_starter_builds]


def main():
    args = sys.argv[1:]
    layouts = LAYOUTS
    for arg in list(args):
        if arg.startswith("--layout="):
            layouts = arg.split("=", 1)[1].split(",")
            args.remove(arg)
    chosen = [test for test in STATIC + TESTS if not args or any(word in test.__name__ for word in args)]
    runs = [(test, None) for test in chosen if test in STATIC] + [(test, name) for name in layouts for test in chosen if test not in STATIC and (test not in ONCE or name == layouts[0])]
    failed = []
    app = None
    started = time.time()
    try:
        for test, name in runs:
            began = time.time()
            tag = test.__name__[5:] + (f" [{name}]" if name else "")
            try:
                if name is None:
                    test()
                else:
                    LAYOUT["name"] = name
                    app = app or LayoutApp()
                    test(app)
                print(f"  pass  {tag}  ({time.time() - began:.1f}s)", flush=True)
            except Exception as error:
                failed.append(tag)
                print(f"  FAIL  {tag}  {error}", flush=True)
    finally:
        if app:
            app.close()
    print(f"\n{len(runs) - len(failed)} passed, {len(failed)} failed in {time.time() - started:.0f}s")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

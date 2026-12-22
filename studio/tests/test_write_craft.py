import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check
from hands import CTRL, key, write

STUDIO = Path(__file__).resolve().parent.parent
ALT = 1

PARA = """(() => {
  const ed = FLOW.editor;
  const { $from } = ed.state.selection;
  return $from.parent.textContent;
})()"""

WORD_HTML = """<html xmlns:o="urn:schemas-microsoft-com:office:office"><body lang=EN-GB><!--StartFragment-->
<p class=MsoNormal>Word para about mills<a style='mso-footnote-id:ftn1' href="#_ftn1" name="_ftnref1" title=""><span class=MsoFootnoteReference><span style='mso-special-character:footnote'><![if !supportFootnotes]><span class=MsoFootnoteReference>[1]</span><![endif]></span></span></a> and more text.<o:p></o:p></p>
<div style='mso-element:footnote-list'><![if !supportFootnotes]><br clear=all><hr align=left size=1 width="33%"><![endif]>
<div style='mso-element:footnote' id=ftn1><p class=MsoFootnoteText><a style='mso-footnote-id:ftn1' href="#_ftnref1" name="_ftn1" title=""><span class=MsoFootnoteReference><span style='mso-special-character:footnote'><![if !supportFootnotes]><span class=MsoFootnoteReference>[1]</span><![endif]></span></span></a> See <i>The Making of the English Working Class</i>, 1963.<o:p></o:p></p></div></div>
<!--EndFragment--></body></html>"""

DOCS_HTML = """<meta charset="utf-8"><b style="font-weight:normal;" id="docs-internal-guid-1"><p dir="ltr"><span>Docs line with a note</span><sup><a href="#ftnt1" id="ftnt_ref1">[1]</a></sup><span> here.</span></p><hr><div><p dir="ltr"><a href="#ftnt_ref1" id="ftnt1">[1]</a><span>&nbsp;Docs footnote body.</span></p></div></b>"""

WEB_HTML = """<div class="article"><nav>Home | About</nav><h2>Web title paste</h2><p>Wiki para with a link<sup class="reference"><a href="#cite_note-1">[1]</a></sup> and a marker<sup><a href="#cite_note-2">[2]</a></sup>, said "hello" and it's fine.</p><figure><img src="{image}" width="400" height="300" alt="pic"><figcaption>Web caption</figcaption></figure><figure><img src="https://invalid.invalid/missing.png" width="400"><figcaption>Lost caption</figcaption></figure><button>Subscribe</button><p>After the figure.</p></div>"""


def mods_key(app, name, code, vk, mods):
    base = {"key": name, "code": code, "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk, "modifiers": mods}
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyDown"))
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))


def type_text(app, text, pause=0.02):
    for char in text:
        if char == " " or char.isalnum():
            key(app, char)
        else:
            base = {"key": char, "code": "", "windowsVirtualKeyCode": 0, "nativeVirtualKeyCode": 0}
            app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyDown", text=char))
            app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))
        time.sleep(pause)


def new_line(app):
    app.caret_to_paragraph("Newcomen")
    time.sleep(0.3)
    key(app, "Enter")
    time.sleep(0.3)


def paste_html(app, html, text=""):
    return app.js(f"""(() => {{
      const dt = new DataTransfer();
      dt.setData('text/html', {json.dumps(html)});
      dt.setData('text/plain', {json.dumps(text)});
      const ev = new ClipboardEvent('paste', {{ clipboardData: dt, bubbles: true, cancelable: true }});
      FLOW.editor.view.dom.dispatchEvent(ev);
      return ev.defaultPrevented;
    }})()""")


def paste_text(app, text):
    app.js(f"""(() => {{
      const dt = new DataTransfer();
      dt.setData('text/plain', {json.dumps(text)});
      FLOW.editor.view.dom.dispatchEvent(new ClipboardEvent('paste', {{ clipboardData: dt, bubbles: true, cancelable: true }}));
      return 1;
    }})()""")


def test_smart_quotes_get_elisions_and_primes_right_when_typed_and_pasted(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.smart'); 0")
    new_line(app)
    type_text(app, "'It's the '90s and rock 'n' roll.' He is 5'10\" tall")
    time.sleep(0.4)
    typed = app.js(PARA)
    want = "\u2018It\u2019s the \u201990s and rock \u2019n\u2019 roll.\u2019 He is 5\u203210\u2033 tall"
    check(typed == want, f"typed quotes should resolve like a typesetter: {typed!r}")
    key(app, "Enter")
    paste_text(app, "She said \"yes\" in the '90s; 'tis true.")
    time.sleep(0.4)
    pasted = app.js(PARA)
    check(pasted == "She said \u201cyes\u201d in the \u201990s; \u2019tis true.", f"pasted plain text should get the same quotes: {pasted!r}")


def test_autocorrect_fixes_common_typos_and_ctrl_z_brings_them_back(app):
    app.fresh()
    new_line(app)
    type_text(app, "Teh mill dont ")
    time.sleep(0.3)
    fixed = app.js(PARA)
    check(fixed == "The mill don\u2019t ", f"common typos should be fixed as you type: {fixed!r}")
    mods_key(app, "z", "KeyZ", 90, CTRL)
    time.sleep(0.3)
    back = app.js(PARA)
    check(back == "The mill dont ", f"Ctrl+Z right after an autocorrect should bring the typed word back: {back!r}")


def test_footnote_shortcut_formatting_and_no_space_before_the_marker(app):
    app.fresh()
    new_line(app)
    write(app, "Mills grew fast. ", 0.03)
    mods_key(app, "f", "KeyF", 70, CTRL | ALT)
    app.wait("!!document.querySelector('.finput textarea')", 10, "the footnote box")
    time.sleep(0.3)
    app.js("(() => { const t = document.querySelector('.finput textarea'); t.focus(); t.value = 'See The Making'; t.setSelectionRange(4, 14); t.dispatchEvent(new Event('input')); return 1; })()")
    mods_key(app, "i", "KeyI", 73, CTRL)
    time.sleep(0.2)
    box = app.js("(() => ({ value: document.querySelector('.finput textarea').value, preview: (document.querySelector('.finput .fpop-preview') || {}).innerHTML || '' }))()")
    check(box["value"] == "See *The Making*", f"Ctrl+I in the footnote box should make the title italic: {box}")
    check("<i>The Making</i>" in box["preview"], f"the footnote box should show the italic title: {box}")
    key(app, "Enter")
    time.sleep(0.4)
    seen = app.js("""(() => {
      const { $from } = FLOW.editor.state.selection;
      const node = $from.parent;
      let text = '';
      node.forEach((child) => { text += child.isText ? child.text : `[${child.attrs.kind}:${child.attrs.src}]`; });
      return text;
    })()""")
    check(seen.startswith("Mills grew fast.[note:^[See *The Making*]]"), f"the marker should sit right after the full stop with the formatted note: {seen!r}")
    shortcuts = app.js("JSON.stringify(FLOW_SHORTCUTS)")
    check("Ctrl+Alt+F" in shortcuts and "Clear formatting" in shortcuts, "the shortcuts sheet should list the footnote and clear formatting keys")


def test_clear_formatting_answers_ctrl_backslash_and_ctrl_space(app):
    for name, code, vk in (("\\", "Backslash", 220), (" ", "Space", 32)):
        app.fresh()
        new_line(app)
        mods_key(app, "b", "KeyB", 66, CTRL)
        write(app, "Bold words", 0.02)
        app.js("(() => { const { $from } = FLOW.editor.state.selection; FLOW.editor.commands.setTextSelection({ from: $from.start(), to: $from.end() }); return 1; })()")
        check(app.js("FLOW.editor.isActive('bold')"), "the words should start bold")
        mods_key(app, name, code, vk, CTRL)
        time.sleep(0.2)
        check(not app.js("FLOW.editor.isActive('bold')"), f"Ctrl+{code} should clear formatting")


def test_find_has_whole_word_and_pattern_and_sees_footnotes(app):
    app.fresh()
    new_line(app)
    write(app, "Cat catalogue cat. ", 0.02)
    app.js("(() => { const { from } = FLOW.editor.state.selection; flowPutChip(from, from, 'note', '^[Hidden zebra note]', '\u2020'); return 1; })()")
    time.sleep(0.3)
    mods_key(app, "f", "KeyF", 70, CTRL)
    app.wait("FLOW.find && !FLOW.find.box.hidden", 10, "the find bar")

    def search(term):
        app.js(f"(() => {{ const i = FLOW.find.input; i.value = {json.dumps(term)}; i.dispatchEvent(new Event('input')); return 1; }})()")
        time.sleep(0.2)
        return app.js("(() => { const s = FLOW_FIND_KEY.getState(FLOW.editor.state); return { n: s.matches.length, word: s.word, rx: s.rx, chips: s.matches.filter((m) => m.chip).length }; })()")

    def toggle(name):
        app.js(f"FLOW.find.box.querySelector('{name}').click(); 0")
        time.sleep(0.15)

    plain = search("cat")
    check(plain["n"] >= 3, f"plain find should see every cat: {plain}")
    toggle(".ffind-word")
    whole = search("cat")
    check(whole["word"] and whole["n"] == 2, f"whole word should skip catalogue and location: {plain} {whole}")
    toggle(".ffind-word")
    toggle(".ffind-rx")
    pattern = search("cat(alogue)?\\.")
    check(pattern["rx"] and pattern["n"] >= 1, f"a pattern should find cat. : {pattern}")
    toggle(".ffind-rx")
    search("Newcomen")
    for _ in range(4):
        key(app, "Enter")
        time.sleep(0.5)
        cover = app.js("""(() => {
          const s = FLOW_FIND_KEY.getState(FLOW.editor.state);
          const bar = FLOW.find.box.getBoundingClientRect();
          const m = s.matches[s.index];
          const at = FLOW.editor.view.coordsAtPos(m.from);
          return at.top < bar.bottom && at.bottom > bar.top && at.left < bar.right && at.right > bar.left;
        })()""")
        check(not cover, "the find bar should never cover the current match")
    note = search("zebra")
    check(note["chips"] == 1, f"find should see words that only live in a footnote: {note}")
    app.js("(() => { FLOW.find.box.classList.add('with-swap'); FLOW.find.swap.value = 'horse'; return 1; })()")
    app.js("[...FLOW.find.box.querySelectorAll('.ffind-row.swap .pill')].find((b) => b.textContent === 'All').click(); 0")
    time.sleep(0.4)
    check("Hidden horse note" in app.js("S.source") or "Hidden horse note" in app.js("JSON.stringify(FLOW.editor.getJSON())"), "replace all should reach into footnotes")
    key(app, "Escape")


def test_paste_turns_word_and_docs_footnotes_into_footnotes_and_drops_web_junk(app):
    app.fresh()
    new_line(app)
    paste_html(app, WORD_HTML, "Word para about mills[1] and more text.")
    time.sleep(0.6)
    src = app.js("S.source")
    check("^[See *The Making of the English Working Class*, 1963.]" in src, f"a Word footnote should become a footnote with its italics: {src[-800:]!r}")
    check("_ftn" not in src and "[\\[1\\]]" not in src, "no dead Word footnote links should be left")
    key(app, "Enter")
    paste_html(app, DOCS_HTML, "Docs line with a note[1] here.")
    time.sleep(0.6)
    src = app.js("S.source")
    check("note^[Docs footnote body.]" in src, f"a Docs footnote should become a footnote right after its word: {src[-600:]!r}")
    check("ftnt" not in src, "no dead Docs footnote links should be left")
    key(app, "Enter")
    image = f"{app.url}brand-mark.png"
    paste_html(app, WEB_HTML.replace("{image}", image), "Web title paste")
    app.wait("S.source.includes('After the figure.')", 30, "the web paste to land")
    time.sleep(1.5)
    src = app.js("S.source")
    check("cite_note" not in src and "[1]" not in src and "[2]" not in src, f"Wikipedia markers should be dropped: {src[-900:]!r}")
    check("Subscribe" not in src and "Home | About" not in src, "buttons and navigation should be dropped")
    check("said \u201chello\u201d and it\u2019s fine" in src, "pasted web text should get smart quotes")
    check("caption: Web caption" in src and "src: assets/" in src, f"the web image should be saved with its caption: {src[-900:]!r}")
    check("Lost caption" not in src, "a caption whose image cannot be fetched should go with it")


def test_spelling_leaves_other_scripts_alone_and_grammar_marks_plain_slips(app):
    app.fresh()
    new_line(app)
    write(app, "Mills grew ", 0.02)
    app.js("FLOW.editor.commands.insertContent('\u0627\u0644\u0645\u0635\u0627\u0646\u0639 \u0643\u0627\u0646\u062a \u0645\u0647\u0645\u0629 and the the workers had a apple and could of left. '); 0")
    app.wait("!spellBusy()", 20, "the spell check")
    time.sleep(0.6)
    marks = app.js("[...document.querySelectorAll('.flow-doc .sp-miss')].map((n) => n.textContent)")
    check(not any("\u0627" <= ch <= "\u064a" for word in marks for ch in word), f"Arabic words in an English document should not be marked: {marks}")
    grammar = app.js("[...document.querySelectorAll('.flow-doc .gr-miss')].map((n) => n.textContent)")
    check("the the" in grammar and "a" in grammar and "of" in grammar, f"plain grammar slips should be marked: {grammar}")
    menu = app.js("(() => { const n = [...document.querySelectorAll('.flow-doc .gr-miss')].find((x) => x.textContent === 'a'); const pos = FLOW.editor.view.posAtDOM(n.firstChild, 0); return flowSpellMenu(flowSpellAt(pos + 1)).map((i) => i.label); })()")
    check(menu[0] == "an", f"the grammar menu should offer the fix first: {menu}")


def test_a_french_document_is_checked_in_french_or_left_unmarked(app):
    app.fresh()
    try:
        app.js("setHeader('language', 'french'); 0")
        time.sleep(1.5)
        new_line(app)
        app.js("FLOW.editor.commands.insertContent('La maison maisonn \u00e9taient belles. '); 0")
        app.wait("!spellBusy()", 60, "the French dictionary")
        time.sleep(1)
        state = app.js("({ lang: SPELL.lang, missing: SPELL.missing.has('fr'), marks: [...document.querySelectorAll('.flow-doc .sp-miss')].map((n) => n.textContent), native: FLOW.editor.view.dom.getAttribute('spellcheck'), grammar: document.querySelectorAll('.flow-doc .gr-miss').length })")
        check(state["lang"] == "fr", f"the document language should switch the checker: {state}")
        check(state["native"] == "false", f"the browser's own English checker should stay off: {state}")
        check(state["grammar"] == 0, f"English grammar rules should not run on French: {state}")
        if state["missing"]:
            check(not state["marks"], f"without a French dictionary nothing should be marked: {state}")
        else:
            check("maisonn" in state["marks"] and not {"La", "maison", "\u00e9taient", "belles"} & set(state["marks"]), f"French words should be checked in French: {state['marks'][-20:]}")
    finally:
        app.js("setHeader('language', ''); 0")


def test_a_new_table_starts_in_the_header_row_and_its_bar_keeps_off_text(app):
    app.fresh()
    app.caret_to_paragraph("Newcomen")
    app.js("flowInsertTemplate(TEMPLATES.find((t) => t.id === 'table'))")
    app.wait("!!SHEET.root && document.querySelectorAll('.sheet-table td[data-r]').length > 3", 20, "the table editor")
    time.sleep(1)
    active = app.js("document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.r : null")
    check(active == "0", f"typing in a new table should start in the header row: {active}")
    covered = app.js("""(() => {
      const bar = SHEET.root.querySelector('.sheet-bar').getBoundingClientRect();
      const host = SHEET.root.parentNode;
      const out = [];
      [host.previousElementSibling, host.nextElementSibling].forEach((node) => {
        if (!node) return;
        const range = document.createRange();
        range.selectNodeContents(node);
        [...range.getClientRects()].forEach((r) => { if (r.width && r.top < bar.bottom - 1 && r.bottom > bar.top + 1 && r.left < bar.right && r.right > bar.left) out.push(node.textContent.slice(0, 30)); });
      });
      return out;
    })()""")
    check(not covered, f"the table bar should not cover document text: {covered}")
    key(app, "Escape")


STATIC = []
LIVE = [
    test_smart_quotes_get_elisions_and_primes_right_when_typed_and_pasted,
    test_autocorrect_fixes_common_typos_and_ctrl_z_brings_them_back,
    test_footnote_shortcut_formatting_and_no_space_before_the_marker,
    test_clear_formatting_answers_ctrl_backslash_and_ctrl_space,
    test_find_has_whole_word_and_pattern_and_sees_footnotes,
    test_paste_turns_word_and_docs_footnotes_into_footnotes_and_drops_web_junk,
    test_spelling_leaves_other_scripts_alone_and_grammar_marks_plain_slips,
    test_a_french_document_is_checked_in_french_or_left_unmarked,
    test_a_new_table_starts_in_the_header_row_and_its_bar_keeps_off_text,
]


def main():
    only = sys.argv[1:]
    chosen = [test for test in STATIC + LIVE if not only or any(word in test.__name__ for word in only)]
    failed = []
    app = None
    started = time.time()
    try:
        for test in chosen:
            began = time.time()
            try:
                if test in LIVE:
                    app = app or App()
                    test(app)
                else:
                    test()
                print(f"  pass  {test.__name__[5:]}  ({time.time() - began:.1f}s)", flush=True)
            except Exception as error:
                failed.append(test.__name__)
                print(f"  FAIL  {test.__name__[5:]}  {error}", flush=True)
    finally:
        if app:
            app.close()
    print(f"\n{len(chosen) - len(failed)} passed, {len(failed)} failed in {time.time() - started:.0f}s")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

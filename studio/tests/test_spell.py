import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check, right_click

MISSES = "[...document.querySelectorAll('.flow-doc .sp-miss')].map((el) => el.textContent)"
MENU = "[...document.querySelectorAll('.menu.ctx-menu .menu-label')].map((el) => el.textContent)"


def write(app, text):
    app.caret_to_paragraph("Newcomen")
    app.browser.key("Enter")
    app.browser.type(text)
    app.browser.type(" ")
    time.sleep(0.4)
    app.wait("typeof SPELL !== 'undefined' && !spellBusy()", 20, "the spelling answers")
    time.sleep(0.5)


def misses(app):
    return app.js(MISSES)


def spot(app, word):
    return app.js(f"(() => {{ const el = [...document.querySelectorAll('.flow-doc .sp-miss')].find((node) => node.textContent === {json.dumps(word)}); if (!el) return null; el.scrollIntoView({{ block: 'center' }}); const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")


def menu_for(app, word):
    at = spot(app, word)
    check(at, f"{word} should be marked as misspelled: {misses(app)}")
    time.sleep(0.3)
    at = spot(app, word)
    right_click(app, *at)
    app.wait("!!document.querySelector('.menu.ctx-menu')", 5, "the right-click menu")
    time.sleep(0.4)
    return app.js(MENU)


def pick(app, label):
    app.js(f"[...document.querySelectorAll('.menu.ctx-menu .list-row')].find((row) => row.querySelector('.menu-label').textContent === {json.dumps(label)}).click(); 0")
    time.sleep(0.6)


def fresh(app, mode="auto"):
    app.fresh()
    app.js(f"localStorage.removeItem('studio.words'); localStorage.setItem('studio.smart', '0'); spellPick({json.dumps(mode)}); SPELL.skipped.clear(); 0")
    app.wait("typeof SPELL !== 'undefined' && SPELL.known.size > 50 && !spellBusy()", 30, "the document to be checked")
    time.sleep(0.5)


def test_misspellings_are_marked_and_real_words_are_not(app):
    fresh(app)
    check(app.js("FLOW.editor.view.dom.getAttribute('spellcheck')") == "false", "the browser's own checker should be off when Manicule checks the spelling")
    before = misses(app)
    check(before == [], f"a clean British document should have no marks at all: {before}")
    for word in ("industrialised", "labour", "mechanised", "Coalbrookdale", "Hobsbawm", "Watt-type", "steam-driven", "Boulton", "de"):
        check(word not in before, f"{word} is correct British English or a cited name and must not be marked: {before}")
    write(app, "We recieve the goverment report becuase the colour was definately right")
    now = misses(app)
    for word in ("recieve", "goverment", "becuase", "definately"):
        check(word in now, f"{word} should be marked: {now}")
    check("colour" not in now and "report" not in now, f"correct words must stay unmarked: {now}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_right_click_offers_fixes_and_replaces_the_word(app):
    fresh(app)
    write(app, "We recieve teh report")
    shown = menu_for(app, "recieve")
    check(shown[0] == "receive", f"the first suggestion for recieve should be receive: {shown}")
    check("Add to dictionary" in shown and "Ignore" in shown and "Cut" in shown, f"the menu should offer the dictionary, ignore and the usual actions: {shown}")
    pick(app, "receive")
    text = app.js("FLOW.editor.state.doc.textContent")
    check("We receive teh report" in text, "choosing a suggestion should replace the word")
    check("recieve" not in misses(app), f"the fixed word should lose its mark: {misses(app)}")
    shown = menu_for(app, "teh")
    check(shown[0] == "the", f"a swapped pair of letters should be the first suggestion: {shown}")
    app.browser.key("Escape")
    app.browser.key("z", 2)
    time.sleep(0.5)
    check("We recieve teh report" in app.js("FLOW.editor.state.doc.textContent"), "one undo should bring the old word back")


def test_british_and_american_follow_the_document_or_the_choice(app):
    fresh(app, "auto")
    check(app.js("spellVariant()") == "en-GB", f"a document written in British English should be read as British: {app.js('spellVariant()')}")
    write(app, "The color of the center")
    now = misses(app)
    check("color" in now and "center" in now, f"American spellings should be marked in a British document: {now}")
    app.js("spellPick('en-US'); 0")
    time.sleep(0.8)
    now = misses(app)
    check("color" not in now and "labour" in now, f"choosing American should flip which spellings are marked: {now}")
    check(app.js("localStorage.getItem('studio.spelling')") == "en-US", "the choice should be saved")
    app.js("spellPick('auto'); 0")
    time.sleep(0.6)
    check(app.js("localStorage.getItem('studio.spelling')") is None, "Automatic clears the saved choice")


def test_add_to_dictionary_and_ignore(app):
    fresh(app)
    write(app, "The zorbleck met quandrix and zorbleck left")
    check(misses(app).count("zorbleck") == 2, f"an unknown name should be marked each time: {misses(app)}")
    menu_for(app, "zorbleck")
    pick(app, "Add to dictionary")
    check("zorbleck" not in misses(app), f"a word added to the dictionary should never be marked: {misses(app)}")
    check("zorbleck" in json.loads(app.js("localStorage.getItem('studio.words')") or "[]"), "the dictionary should be saved")
    menu_for(app, "quandrix")
    pick(app, "Ignore")
    check("quandrix" not in misses(app), f"an ignored word should lose its mark: {misses(app)}")
    check("quandrix" not in json.loads(app.js("localStorage.getItem('studio.words')") or "[]"), "Ignore must not save the word")


def test_the_word_being_typed_is_not_marked_until_it_ends(app):
    fresh(app)
    app.caret_to_paragraph("Newcomen")
    app.browser.key("Enter")
    app.browser.type("becuase")
    time.sleep(0.8)
    check("becuase" not in misses(app), f"a word still being typed should not turn red: {misses(app)}")
    check(not app.js("SPELL.asked.has('becu')"), "half-typed words should not be sent for checking")
    app.browser.type(" ")
    time.sleep(0.4)
    app.wait("!spellBusy()", 20, "the answer for the finished word")
    time.sleep(0.5)
    check("becuase" in misses(app), f"the word should be marked once it is finished: {misses(app)}")


def test_other_languages_never_get_english_marks(app):
    fresh(app)
    app.js("setHeader('language', 'fr'); 0")
    app.settled(60)
    app.wait("!spellBusy()", 60, "the French check")
    time.sleep(0.8)
    check(app.js("FLOW.editor.view.dom.getAttribute('spellcheck')") == "false", "the browser's English checker must stay off on a French document")
    check(app.js("SPELL.lang") == "fr" and not app.js("[...SPELL.known.values()].some((v) => v.ok === 1 || v.ok === 2)"), "a French document should only get French verdicts")
    app.js("setHeader('language', ''); 0")
    app.settled(60)


def test_links_codes_and_shouted_words_are_left_alone(app):
    fresh(app)
    write(app, "See example.org/abcd and mail qwert@zxcv.io or the NASA JPEG fileName wxyz_abcd")
    now = misses(app)
    for word in ("abcd", "qwert", "zxcv", "NASA", "JPEG", "fileName", "wxyz"):
        check(word not in now, f"{word} is part of a link, a code or an acronym and must not be marked: {now}")


TESTS = [
    test_misspellings_are_marked_and_real_words_are_not,
    test_right_click_offers_fixes_and_replaces_the_word,
    test_british_and_american_follow_the_document_or_the_choice,
    test_add_to_dictionary_and_ignore,
    test_the_word_being_typed_is_not_marked_until_it_ends,
    test_other_languages_never_get_english_marks,
    test_links_codes_and_shouted_words_are_left_alone,
]


def main():
    words = sys.argv[1:]
    chosen = [test for test in TESTS if not words or any(word in test.__name__ for word in words)]
    app = App()
    failed = 0
    try:
        for test in chosen:
            began = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - began:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {str(error)[:600]}", flush=True)
    finally:
        app.close()
    print(f"{len(chosen) - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

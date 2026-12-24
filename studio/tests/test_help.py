import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, centre_of, check  # noqa: E402

ORDER = """(() => {
  const card = document.querySelector('#helpSheet .help-sheet');
  const edge = (css) => { const r = card.querySelector(css).getBoundingClientRect(); return { top: r.top, left: r.left, right: r.right }; };
  const text = (css) => { const range = document.createRange(); range.selectNodeContents(card.querySelector(css)); return range.getBoundingClientRect().left; };
  return {
    search: edge('.help-search'), list: edge('.help-list'), acts: edge('.help-acts'),
    title: text('.keys-head span'), ask: text('.help-q summary span'), act: card.querySelector('.help-act svg').getBoundingClientRect().left,
    columns: new Set([...card.querySelectorAll('.help-act')].map((row) => Math.round(row.getBoundingClientRect().left))).size,
    fits: card.scrollHeight - card.clientHeight, shown: card.querySelectorAll('.help-q').length,
  };
})()"""

ARROWS = """(root) => [...document.querySelectorAll(root + ' :is(.drop, .numbox, .font-drop, .set-link)')].flatMap((field) => {
  const box = field.getBoundingClientRect();
  const arrow = field.querySelector('.drop-chevron svg, .numbox-arrow svg, .set-link > svg, :scope > svg:last-child');
  if (!box.width || !arrow) return [];
  const at = arrow.getBoundingClientRect();
  return [{ name: field.textContent.trim().slice(0, 16), tall: Math.round(box.height), inset: Math.round(box.right - at.right), size: Math.round(at.width), colour: getComputedStyle(arrow).color }];
})"""


def shut(app):
    app.browser.key("Escape")
    app.wait("!document.querySelector('#helpSheet:not(.leaving)')", 4, "Help to close")


def test_help_starts_with_search_then_questions(app):
    app.fresh()
    app.js("helpOpen(); 0")
    app.wait("!!document.querySelector('#helpSheet .help-q')", 5, "Help")
    time.sleep(0.8)
    seen = app.js(ORDER)
    check(seen["search"]["top"] < seen["list"]["top"] < seen["acts"]["top"], f"search comes first, then questions, then links: {seen}")
    check(abs(seen["title"] - seen["ask"]) <= 1.5, f"the title and the questions share one left edge: {seen}")
    check(abs(seen["ask"] - seen["act"]) <= 1.5, f"the links share the same left edge: {seen}")
    check(seen["columns"] == 3, f"the links sit in three columns: {seen}")
    check(seen["shown"] == 8 and seen["fits"] <= 1, f"Help opens on eight questions and needs no scrolling: {seen}")
    app.js("document.querySelector('#helpSheet .help-all').click(); 0")
    time.sleep(0.6)
    check(app.js("document.querySelectorAll('#helpSheet .help-q').length === HELP_QUESTIONS.length"), "All questions shows every question")
    shut(app)
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_searching_for_a_backup_finds_it_first(app):
    app.fresh()
    app.js("helpOpen(); 0")
    app.wait("!!document.querySelector('#helpSheet .help-q')", 5, "Help")
    for words in ("backup", "back up", "restore", "onedrive", "sync"):
        first = app.js(f"(() => {{ const box = document.querySelector('#helpSheet .help-search'); box.value = {words!r}; box.dispatchEvent(new Event('input')); return document.querySelector('#helpSheet .help-q summary').textContent; }})()")
        check("backup" in first, f"searching {words} should answer about backups first: {first}")
    shut(app)


def test_help_answers_use_the_names_on_screen(app):
    app.fresh()
    words = app.js("HELP_QUESTIONS.flat().join(' ')")
    for old in ("Document tabs", "Chicago footnotes", "Smart symbols", "Settings menu", "Design menu", "Editable PDF"):
        check(old not in words, f"Help still says {old}")
    app.js("openSettings(); 0")
    app.wait("!!document.querySelector('#panel .set-wrap')", 8, "Design")
    names = app.js("Object.values(SET_BUILD).map((build) => (build() || {}).label)")
    for name in ("Page", "Cover", "Headings", "Contents"):
        check(name in names and name in words, f"Help and Design should both say {name}: {names}")
    check("App settings" in app.js("document.querySelector('#panel').textContent"), "Help sends people to App settings, so Design must show it")
    app.js("closeSettings(); 0")


def test_the_question_mark_opens_help_on_write_and_home(app):
    app.fresh()
    app.settled(60)
    spot = app.js(
        "(() => { const b = document.querySelector('#helpBtn').getBoundingClientRect(); const z = [...document.querySelectorAll('#dock > *')].filter((el) => el.id !== 'helpBtn' && el.getBoundingClientRect().width); return { last: z.every((el) => el.getBoundingClientRect().right <= b.left + 1), wide: b.width, tall: b.height }; })()"
    )
    check(spot["last"] and abs(spot["wide"] - spot["tall"]) <= 1, f"the ? is a circle at the right end of the bottom bar: {spot}")
    app.browser.click(*centre_of(app, "#helpBtn"))
    app.wait("!!document.querySelector('#helpSheet .help-q')", 5, "Help from Write")
    first = app.js("[...document.querySelectorAll('#helpSheet .help-q summary')].map((row) => row.textContent)")
    shut(app)
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home') && !!document.querySelector('#homeHelpBtn')", 12, "Home")
    time.sleep(0.8)
    app.browser.click(*centre_of(app, "#homeHelpBtn"))
    app.wait("!!document.querySelector('#helpSheet .help-q')", 5, "Help from Home")
    check(app.js("[...document.querySelectorAll('#helpSheet .help-q summary')].map((row) => row.textContent)") == first, "Help is the same on Home and in Write")
    shut(app)
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_arrows_in_fields_match_everywhere(app):
    app.fresh()
    rows = []
    for part in ("page", "headings", "contents"):
        app.js(f"openSettings('{part}'); 0")
        app.wait(f"!!document.querySelector('#set-page-{part}:not([hidden])')", 8, f"the {part} section")
        app.js("(() => { const more = document.querySelector('.set-page:not([hidden]) .more-head'); if (more && !more.classList.contains('open')) more.click(); })()")
        time.sleep(0.9)
        rows += [{**row, "at": part} for row in app.js(f"({ARROWS})('#panel .set-page:not([hidden])')")]
    app.js("closeSettings(); checkOpen(); 0")
    app.wait("!!document.querySelector('#checkSheet .check-score')", 20, "Check")
    time.sleep(0.8)
    rows += [{**row, "at": "check"} for row in app.js(f"({ARROWS})('#checkSheet')")]
    app.js("checkClose(); 0")
    check(len(rows) >= 6, f"too few fields to compare: {rows}")
    for key in ("inset", "size", "colour", "tall"):
        kinds = {row[key] for row in rows}
        check(len(kinds) == 1, f"every arrow should share one {key}: {[(row['at'], row['name'], row[key]) for row in rows]}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def main():
    words = sys.argv[1:]
    app = App()
    failed = 0
    try:
        for name, test in [(name, value) for name, value in globals().items() if name.startswith("test_")]:
            if words and not any(word in name for word in words):
                continue
            try:
                test(app)
                print("pass", name, flush=True)
            except Exception as error:
                failed += 1
                print("FAIL", name, error, flush=True)
    finally:
        app.close()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

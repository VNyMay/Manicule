import json
import re
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
ENGINE = ROOT / "engine"
BODY = "\n\n".join(f"Paragraph {i} " + "words in a line that keeps going for a while to fill the page nicely. " * 12 for i in range(14))


def head_lines(app):
    return app.js("S.source.split('\\n').filter((line) => /^(footer|header|page-)/.test(line))")


def move(app, x, y):
    for dx in (0, 3, 6):
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x + dx, "y": y})
        time.sleep(0.04)


def click(app, x, y):
    move(app, x, y)
    app.browser.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x + 6, "y": y, "button": "left", "clickCount": 1})
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x + 6, "y": y, "button": "left", "clickCount": 1})


def double(app, x, y):
    move(app, x, y)
    for count in (1, 2):
        app.browser.send("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x + 6, "y": y, "button": "left", "clickCount": count})
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x + 6, "y": y, "button": "left", "clickCount": count})


def spot(app, selector, index=0, dx=0, scroll=True):
    if scroll:
        app.js(f"document.querySelectorAll({json.dumps(selector)})[{index}].scrollIntoView({{ block: 'center' }})")
        time.sleep(0.5)
    return app.js(
        f"(() => {{ const r = document.querySelectorAll({json.dumps(selector)})[{index}].getBoundingClientRect(); return [r.left + r.width / 2 + {dx}, r.top + r.height / 2]; }})()"
    )


def test_engine_places_numbers_where_the_settings_say():
    sys.path.insert(0, str(ENGINE))
    from lib.furniture import zones

    check(zones({}, "{n}") == ("", "", True), "the default keeps the classic centred number")
    check(zones({"page-number-position": "top-right"}, "{n}") == ("|  | {page}", "", False), f"top right moves the number into the header: {zones({'page-number-position': 'top-right'}, '{n}')}")
    check(zones({"footer": "Name"}, "{n}")[1:] == ("Name", False), "footer text without a page token still hides the number")
    check(zones({"page-numbers": "no", "page-number-position": "top-left"}, "{n}") == ("", "", False), "numbers off stays off")
    with tempfile.TemporaryDirectory() as folder:
        essay = Path(folder) / "Numbers.txt"
        essay.write_text(f"title: Numbers\ncover: no\npage-number-position: top-right\npage-number-start: 5\n---\n\n# Intro\n\n{BODY}\n", encoding="utf-8")
        subprocess.run([sys.executable, str(ENGINE / "build.py"), str(essay)], cwd=ENGINE, check=True, capture_output=True, timeout=300)
        import pymupdf

        pdf = next(Path(folder).glob("*.pdf"))
        with pymupdf.open(pdf) as doc:
            body = next(page for page in doc if "Paragraph" in page.get_text())
            width, height = body.rect.width, body.rect.height
            words = [(w[0], w[1], w[4]) for w in body.get_text("words") if w[1] < 60 or w[1] > height - 60]
        check(any(text == "5" and x > width / 2 and y < 60 for x, y, text in words), f"the first numbered page should read 5 at the top right: {words}")
        check(not any(y > height - 60 for _, y, _ in words), f"nothing should stay at the bottom: {words}")
        sys.path.insert(0, str(ENGINE))
        from lib import docx_export

        out = Path(folder) / "Numbers.docx"
        docx_export.export(str(essay), str(out))
        with zipfile.ZipFile(out) as bundle:
            document = bundle.read("word/document.xml").decode()
            headers = [bundle.read(name).decode() for name in bundle.namelist() if re.match(r"word/header\d*\.xml", name)]
        check('w:start="5"' in document, "Word should start numbering at 5")
        check(any("PAGE" in xml for xml in headers), "Word should carry the number in the header")


def test_header_and_footer_edit_in_place(app):
    app.fresh()
    app.settled(60)
    x, y = spot(app, ".furn-zone.footer", 1, -200)
    move(app, x, y)
    time.sleep(0.4)
    check(app.js("getComputedStyle(document.querySelectorAll('.furn-zone.footer')[1].querySelector('.furn-tag')).opacity") == "1", "hovering the bottom margin should show the footer zone")
    click(app, x, y)
    time.sleep(0.5)
    check(not app.js("!!document.querySelector('.furn-edit')"), "a single click in the margin should go to the text, like Word and Docs")
    double(app, x, y)
    app.wait("!!document.querySelector('.furn-edit.footer')", 5, "the footer editor")
    check(app.js("(() => { const at = FURN.edit.page; furnClose(); furnEdit('footer', at); return document.activeElement.classList.contains('furn-in'); })()"), "the footer editor should hold the caret at once, so the first key never lands in the text")
    app.wait("document.querySelectorAll('.furn-edit').length === 1", 5, "the first editor to leave")
    values = app.js("[...document.querySelectorAll('.furn-edit .furn-in')].map((input) => input.value)")
    check(values == ["", "{page}", ""], f"the footer editor should hold the page number where it prints: {values}")
    shown = app.js("[...document.querySelectorAll('.furn-edit .furn-in')].map((field) => field.textContent).join('|')")
    check("{" not in shown and app.js("!!document.querySelector('.furn-in.centre .furn-chip.page')"), f"tokens should show as live chips, never braces: {shown}")
    check(app.js("document.activeElement.classList.contains('furn-in')"), "the footer editor should take the caret")
    app.js("document.querySelector('.furn-in.left').focus()")
    app.browser.type("Ada Lovelace")
    app.wait("S.source.includes('footer: Ada Lovelace | {page} |')", 5, "the footer to be written")
    app.js("[...document.querySelectorAll('.furn-bar .furn-token')].find((b) => b.textContent === 'Date').dispatchEvent(new MouseEvent('mousedown', { bubbles: true }))")
    app.wait("/footer: Ada Lovelace \\{date\\}/.test(S.source)", 5, "a date chip after the name")
    app.browser.key("Backspace")
    app.browser.key("Backspace")
    app.wait("S.source.includes('footer: Ada Lovelace | {page} |')", 5, "Backspace to remove the chip as one unit")
    bar = app.js("(() => { const b = document.querySelector('.furn-bar').getBoundingClientRect(); const z = document.querySelector('.furn-zone.footer.editing').getBoundingClientRect(); return b.top >= z.top - 1 && b.bottom <= z.bottom + 1; })()")
    check(bar, "the token bar should stay inside the margin and never cover the text")
    app.browser.key("Escape")
    app.wait("!document.querySelector('.furn-edit')", 5, "Escape to leave the footer")
    app.settled(60)
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_formats_fit_on_one_line_at_every_size(app):
    app.fresh()
    app.settled(60)
    for width, height, scale, mobile in ((1707, 1000, 1.5, False), (820, 1180, 2, True)):
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": scale, "mobile": mobile})
        time.sleep(0.6)
        app.js("document.querySelectorAll('.furn-zone.footer')[1].scrollIntoView({ block: 'center' })")
        time.sleep(0.6)
        app.js("furnNumbers(document.querySelectorAll('.furn-zone.footer')[1].querySelector('.furn-pn'))")
        app.wait("!!document.querySelector('.furn-pop .furn-format')", 5, "the number options")
        time.sleep(0.4)
        tall = app.js("[...document.querySelectorAll('.furn-format button')].filter((b) => b.querySelector('span') && b.querySelector('span').getClientRects().length > 1).map((b) => b.textContent)")
        inside = app.js("(() => { const p = document.querySelector('.furn-pop').getBoundingClientRect(); return p.left >= 0 && p.right <= innerWidth && p.top >= 0 && p.bottom <= innerHeight; })()")
        check(not tall, f"every format should fit on one line at {width}x{height}: {tall}")
        check(inside, f"the number options should fit the window at {width}x{height}")
        app.js("flowPopClose()")
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})


def test_page_number_popover_moves_and_formats_the_number(app):
    app.fresh()
    app.settled(60)
    x, y = spot(app, ".furn-zone.footer .furn-pn", 1, -6)
    move(app, x - 200, y)
    time.sleep(0.2)
    click(app, x, y)
    app.wait("!!document.querySelector('.furn-pop')", 5, "the page number options")
    time.sleep(0.5)
    x, y = spot(app, ".furn-cell.header.right", 0, -6, scroll=False)
    click(app, x, y)
    app.wait("S.source.includes('page-number-position: top-right')", 5, "the number to move to the top right")
    app.js("[...document.querySelectorAll('.furn-format button')].find((b) => b.textContent === 'i').click()")
    app.wait("S.source.includes('page-number-format: roman')", 5, "small roman numerals")
    app.js("(() => { const i = document.querySelector('.furn-pop input.num'); i.value = '3'; i.dispatchEvent(new Event('input', { bubbles: true })); })()")
    app.wait("S.source.includes('page-number-start: 3')", 5, "the start number")
    app.settled(60)
    check(app.js("document.querySelectorAll('.furn-zone.header .furn-pn.right').length > 0"), "the number button should follow the number to the top right")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_footnotes_link_both_ways_and_edit_on_the_page(app):
    app.fresh()
    app.settled(60)
    app.js(
        """(() => { const ed = FLOW.editor; let at = null; ed.state.doc.descendants((n, pos) => { if (at === null && n.type.name === 'paragraph' && n.textContent.length > 200) at = pos + 1 + n.textContent.indexOf('.'); });
        flowPutChip(at, at, 'note', '^[A short note about engines and coal.]', '†'); })()"""
    )
    app.wait("S.pages.some((page) => page.footnotes && page.footnotes.length)", 60, "the footnote to land on its page")
    app.settled(60)
    app.wait("document.querySelectorAll('.furn-note').length === 1 && !document.querySelector('.flow-furn.stale')", 10, "a clickable footnote")
    x, y = spot(app, ".furn-note")
    move(app, x, y)
    time.sleep(0.3)
    check(app.js("!!document.querySelector('.fchip.furn-link')"), "hovering the footnote should light its marker")
    mx, my = spot(app, ".fchip.note")
    move(app, mx - 6, my)
    time.sleep(0.3)
    check(app.js("!!document.querySelector('.furn-note.linked')"), "hovering the marker should light its footnote")
    x, y = spot(app, ".furn-note")
    click(app, x, y)
    app.wait("!!document.querySelector('.fmenu.finput .fpop-input')", 5, "the footnote editor")
    check(app.js("document.querySelector('.fmenu.finput .fpop-input').value") == "A short note about engines and coal.", "the footnote should open with its text")
    app.js("(() => { const i = document.querySelector('.fmenu.finput .fpop-input'); i.value = 'A longer note about engines.'; i.dispatchEvent(new Event('input')); })()")
    app.browser.key("Enter")
    app.wait("S.source.includes('^[A longer note about engines.]')", 5, "the edited footnote")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


TESTS = [test_header_and_footer_edit_in_place, test_formats_fit_on_one_line_at_every_size, test_page_number_popover_moves_and_formats_the_number, test_footnotes_link_both_ways_and_edit_on_the_page]


def main():
    failed = 0
    started = time.time()
    try:
        test_engine_places_numbers_where_the_settings_say()
        print(f"  pass  test_engine_places_numbers_where_the_settings_say  ({time.time() - started:.1f}s)", flush=True)
    except Exception as error:
        failed += 1
        print(f"  FAIL  test_engine_places_numbers_where_the_settings_say  {error}", flush=True)
    app = App()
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
        app.close()
    print(f"{len(TESTS) + 1 - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

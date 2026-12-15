import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import ROOT, App, check

STUDIO = ROOT / "studio"
SIZES = [(1700, 1000, 1.5), (1280, 720, 1)]

GROUP = """(() => {
  const group = [...document.querySelectorAll(%s)].find((node) => node.offsetParent);
  if (!group) return null;
  const host = group.parentElement.getBoundingClientRect();
  const parts = [...group.children].map((node) => {
    const box = node.getBoundingClientRect();
    return { name: node.textContent.trim(), on: node.classList.contains('on'), checked: node.getAttribute('aria-checked'), x: box.left, y: box.top, w: box.width, h: box.height };
  });
  const tag = group.parentElement.querySelector(':scope > .flow-page-tag');
  const tagBox = tag ? tag.getBoundingClientRect() : null;
  const box = group.getBoundingClientRect();
  return { parts, host: [host.left, host.top, host.right, host.bottom], box: [box.left, box.top, box.right, box.bottom], tag: tagBox && tagBox.width ? [tagBox.left, tagBox.top, tagBox.right, tagBox.bottom] : null };
})()"""

WRITE = "'.flow-page-switches'"
PREVIEW = "'#pages .page .page-switches'"


def header(app, key):
    return app.js(f"headerValue({json.dumps(key)})")


def group(app, where):
    return app.js(GROUP % where)


def reveal(app, where):
    app.js(f"[...document.querySelectorAll({where})].find((node) => node.offsetParent).scrollIntoView({{ block: 'center' }})")
    time.sleep(0.6)


def press(app, where, name):
    reveal(app, where)
    found = group(app, where)
    check(found, f"the page switches should be on page 1 ({where})")
    part = next(item for item in found["parts"] if item["name"] == name)
    x, y = part["x"] + part["w"] / 2, part["y"] + part["h"] / 2
    hit = app.js(f"(() => {{ const el = document.elementFromPoint({x}, {y}); const b = el && el.closest('.cover-toggle'); return b ? b.textContent.trim() : (el ? el.className : null); }})()")
    check(hit == name, f"the {name} switch should be the thing under the pointer, found {hit}")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    app.browser.click(x, y)


def built(app, write):
    if write:
        app.settled(60)
    else:
        app.wait("!S.dirty && !S.building && !S.timer && S.lastSent === S.source && S.pages.length", 60, "the preview to rebuild")
        time.sleep(0.8)


def fronts(app):
    return app.js("typeof FLOW !== 'undefined' && FLOW.on ? FLOW.frontCount : null")


def contents_page(app):
    return app.js("S.pages.length")


def check_layout(app, where, label):
    found = group(app, where)
    check(found and len(found["parts"]) == 2, f"{label}: page 1 should carry two switches, found {found}")
    a, b = found["parts"]
    check([a["name"], b["name"]] == ["Cover", "Contents"], f"{label}: the switches should read Cover then Contents, found {a['name']}, {b['name']}")
    check(abs(a["y"] - b["y"]) < 1 and abs(a["h"] - b["h"]) < 1, f"{label}: the switches should sit side by side, found {a} and {b}")
    check(a["x"] + a["w"] <= b["x"] - 2, f"{label}: the switches should not overlap, found {a} and {b}")
    host = found["host"]
    check(host[0] <= a["x"] and b["x"] + b["w"] <= host[2] and host[1] <= a["y"] and a["y"] + a["h"] <= host[3], f"{label}: the switches should stay on page 1, found {found}")
    if found["tag"]:
        tag, box = found["tag"], found["box"]
        apart = tag[2] <= box[0] or box[2] <= tag[0] or tag[3] <= box[1] or box[3] <= tag[1]
        check(apart, f"{label}: the page tag should never sit under the switches, found {tag} and {box}")


def toggle_round_trip(app, write):
    where = WRITE if write else PREVIEW
    label = "Write" if write else "Preview"
    built(app, write)
    start_pages = contents_page(app)
    start_front = fronts(app)
    check(header(app, "contents") in ("", "yes"), f"{label}: the demo should start with contents on, found {header(app, 'contents')!r}")
    on = next(item for item in group(app, where)["parts"] if item["name"] == "Contents")
    check(on["on"] and on["checked"] == "true", f"{label}: the Contents switch should start on, found {on}")
    press(app, where, "Contents")
    app.wait("headerValue('contents') === 'no'", 10, "contents: no in the header")
    built(app, write)
    app.wait(f"[...document.querySelectorAll({where})].some((node) => node.offsetParent)", 20, "the switches to come back")
    off = next(item for item in group(app, where)["parts"] if item["name"] == "Contents")
    check(not off["on"] and off["checked"] == "false", f"{label}: the Contents switch should read off after the rebuild, found {off}")
    check(contents_page(app) == start_pages - 1, f"{label}: turning contents off should drop the contents page ({start_pages} -> {contents_page(app)})")
    if write:
        check(fronts(app) == start_front - 1, f"Write: the contents page should leave the front pages ({start_front} -> {fronts(app)})")
    cover = next(item for item in group(app, where)["parts"] if item["name"] == "Cover")
    check(cover["on"], f"{label}: the Cover switch should not move when Contents does, found {cover}")
    press(app, where, "Contents")
    app.wait("headerValue('contents') === 'yes'", 10, "contents: yes in the header")
    built(app, write)
    app.wait(f"[...document.querySelectorAll({where})].some((node) => node.offsetParent)", 20, "the switches to come back")
    back = next(item for item in group(app, where)["parts"] if item["name"] == "Contents")
    check(back["on"], f"{label}: the Contents switch should read on again, found {back}")
    check(contents_page(app) == start_pages, f"{label}: turning contents on should bring the contents page back ({start_pages} -> {contents_page(app)})")
    if write:
        check(fronts(app) == start_front, f"Write: the contents page should rejoin the front pages ({start_front} -> {fronts(app)})")


def test_write_switch_turns_the_contents_page_off_and_on(app):
    app.fresh()
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1700, "height": 1000, "deviceScaleFactor": 1.5, "mobile": False})
    toggle_round_trip(app, True)
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_preview_switch_turns_the_contents_page_off_and_on(app):
    app.fresh()
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1700, "height": 1000, "deviceScaleFactor": 1.5, "mobile": False})
    app.js("flowShow(false)")
    app.wait(f"[...document.querySelectorAll({PREVIEW})].some((node) => node.offsetParent)", 20, "the preview switches")
    toggle_round_trip(app, False)
    app.js("flowShow(true)")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_switch_follows_undo_and_the_header(app):
    app.fresh()
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 720, "deviceScaleFactor": 1, "mobile": False})
    app.settled(60)
    press(app, WRITE, "Contents")
    app.wait("headerValue('contents') === 'no'", 10, "contents: no in the header")
    app.settled(60)
    app.js("undo(-1)")
    app.wait("headerValue('contents') !== 'no'", 10, "undo to bring the contents page back")
    app.settled(60)
    found = next(item for item in group(app, WRITE)["parts"] if item["name"] == "Contents")
    check(found["on"], f"the Contents switch should follow undo, found {found}")
    app.js("commitHistory(); setHeader('contents', 'off'); commitHistory()")
    app.settled(60)
    found = next(item for item in group(app, WRITE)["parts"] if item["name"] == "Contents")
    check(not found["on"], f"the Contents switch should follow a header edited by hand, found {found}")
    app.js("commitHistory(); setHeader('contents', 'yes'); commitHistory()")
    app.settled(60)


def test_switches_stay_on_page_one_without_a_cover(app):
    app.fresh()
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 720, "deviceScaleFactor": 1, "mobile": False})
    app.settled(60)
    press(app, WRITE, "Cover")
    app.wait("headerValue('cover') === 'no'", 10, "cover: no in the header")
    app.settled(60)
    check_layout(app, WRITE, "Write without a cover")
    first = app.js("(() => { const group = document.querySelector('.flow-page-switches'); const sheet = group.closest('.flow-page-sheet'); return sheet ? [...sheet.parentElement.children].indexOf(sheet) : -1; })()")
    check(first == 0, f"without a cover the switches should sit on the first page, found sheet {first}")
    press(app, WRITE, "Contents")
    app.wait("headerValue('contents') === 'no'", 10, "contents: no in the header")
    app.settled(60)
    check(fronts(app) == 0, f"with no cover and no contents there should be no front pages, found {fronts(app)}")
    check_layout(app, WRITE, "Write with no front pages")
    host = app.js("document.querySelector('.flow-page-switches').parentElement === FLOW.sheet")
    check(host, "with no front pages the switches should sit on the writing page")
    press(app, WRITE, "Contents")
    app.wait("headerValue('contents') === 'yes'", 10, "contents: yes in the header")
    app.settled(60)
    check(fronts(app) == 1, f"the contents page should come back as the only front page, found {fronts(app)}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_switch_works_with_no_headings(app):
    plain = app.folder / "No headings.txt"
    app.fresh()
    plain.write_text("title: Notes\ncontents: no\n---\nJust a paragraph of plain writing with no headings at all.\n\nAnother short paragraph.\n", encoding="utf-8")
    app.js(f"openPath({json.dumps(str(plain))})")
    app.wait("typeof FLOW !== 'undefined' && FLOW.on && FLOW.editor && FLOW.editor.state.doc.textContent.includes('Just a paragraph')", 30, "the plain document to open")
    app.settled(60)
    before = fronts(app)
    press(app, WRITE, "Contents")
    app.wait("headerValue('contents') === 'yes'", 10, "contents: yes in the header")
    app.settled(60)
    found = next(item for item in group(app, WRITE)["parts"] if item["name"] == "Contents")
    check(found["on"], f"the Contents switch should turn on with no headings, found {found}")
    check(fronts(app) == before + 1, f"a contents page should appear even with no headings ({before} -> {fronts(app)})")
    press(app, WRITE, "Contents")
    app.wait("headerValue('contents') === 'no'", 10, "contents: no in the header")
    app.settled(60)
    check(fronts(app) == before, f"the contents page should go again ({before} -> {fronts(app)})")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_switches_sit_side_by_side_at_both_sizes(app):
    app.fresh()
    for width, height, scale in SIZES:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": scale, "mobile": False})
        time.sleep(1.2)
        reveal(app, WRITE)
        tag = app.js("(() => { const t = document.querySelector('.flow-page-switches').parentElement.querySelector(':scope > .flow-page-tag'); return t ? t.getBoundingClientRect().toJSON() : null; })()")
        if tag:
            app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": tag["left"] + tag["width"] / 2, "y": tag["top"] + tag["height"] / 2 + 60})
            time.sleep(0.4)
        check_layout(app, WRITE, f"Write at {width}x{height}")
    app.js("flowShow(false)")
    app.wait(f"[...document.querySelectorAll({PREVIEW})].some((node) => node.offsetParent)", 20, "the preview switches")
    for width, height, scale in SIZES:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": scale, "mobile": False})
        time.sleep(1.2)
        app.wait(f"[...document.querySelectorAll({PREVIEW})].some((node) => node.offsetParent)", 20, "the preview switches")
        reveal(app, PREVIEW)
        check_layout(app, PREVIEW, f"Preview at {width}x{height}")
    app.js("flowShow(true)")
    app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, "deviceScaleFactor": 1, "mobile": False})


def test_both_views_build_the_same_switches():
    pages = (STUDIO / "flow-pages.js").read_text(encoding="utf-8")
    studio = (STUDIO / "studio.js").read_text(encoding="utf-8")
    check("frontSwitch('contents'" in pages and "setHeader('contents'" in pages, "the switch group should carry a Contents switch that writes the header")
    check("frontSwitches(coverOn, frontContentsOn())" in studio, "Preview should draw the same switch group as Write")
    check(".cover-toggle, .page-switches').forEach((node) => node.remove())" in studio, "a repaint should clear the old switch group before drawing a new one")


STATIC = [test_both_views_build_the_same_switches]
LIVE = [
    test_write_switch_turns_the_contents_page_off_and_on,
    test_preview_switch_turns_the_contents_page_off_and_on,
    test_switch_follows_undo_and_the_header,
    test_switches_stay_on_page_one_without_a_cover,
    test_switch_works_with_no_headings,
    test_switches_sit_side_by_side_at_both_sizes,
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

import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import check
from test_touch_targets import Desk, Pad

PORTRAIT = [("iPad Mini", "webkit"), ("Galaxy Tab S4", "chromium")]

COMMENT = """() => {
  const ed = FLOW.editor;
  let at = null;
  ed.state.doc.descendants((node, pos) => {
    if (at === null && node.type.name === 'paragraph' && node.textContent.length > 120) at = pos + 1;
  });
  ed.chain().focus(null, { scrollIntoView: true }).setTextSelection({ from: at, to: at + 18 }).run();
  flowNoteAdd();
}"""

CARD = """() => {
  const card = document.querySelector('.note-rail .note-card.on');
  if (!card) return null;
  const r = card.getBoundingClientRect();
  const body = card.querySelector('.note-body');
  return { left: r.left, right: r.right, top: r.top, bottom: r.bottom, w: innerWidth, h: innerHeight, font: parseFloat(getComputedStyle(body).fontSize), zoom: flowZoom(), float: document.documentElement.classList.contains('notes-float') };
}"""

TABLE = """() => {
  const block = [...document.querySelectorAll('#flow .fb')].find((el) => /table/.test(el.dataset.kind || el.className || ''));
  if (!block) return null;
  block.scrollIntoView({ block: 'center' });
  const r = block.getBoundingClientRect();
  return [r.left + r.width / 2, r.top + r.height / 2];
}"""

PANEL = """() => {
  const panel = document.querySelector('#panel');
  if (!panel || panel.hidden || panel.classList.contains('leaving')) return null;
  const r = panel.getBoundingClientRect();
  const bar = document.querySelector('#fbar').getBoundingClientRect();
  const zoomer = document.querySelector('.flow-zoomer').getBoundingClientRect();
  return { left: r.left, right: r.right, top: r.top, bottom: r.bottom, w: innerWidth, h: innerHeight, bar: bar.bottom, barLeft: bar.left, barRight: bar.right, page: zoomer.left, zoom: flowZoom(), edit: Boolean(panel.querySelector('.table-edit-data')) };
}"""

HEADER = """() => {
  const box = (id) => { const el = document.getElementById(id); if (!el || !el.getClientRects().length) return null; const r = el.getBoundingClientRect(); return { left: r.left, right: r.right, top: r.top, bottom: r.bottom }; };
  const modes = box('modeSwitch');
  const title = box('title');
  const crossed = ['designBtn', 'checkBtn', 'themeBtn', 'exportGroup'].map((id) => [id, box(id)]).filter(([, r]) => r && modes && r.left < modes.right - 1 && r.right > modes.left + 1).map(([id]) => id);
  return { crossed, title: title ? title.right - title.left : 0, titleRight: title ? title.right : 0, modesLeft: modes ? modes.left : 0 };
}"""

SPILL = """() => {
  const pages = [...FLOW.marks.children].filter((el) => el.dataset.page !== undefined).map((el) => el.getBoundingClientRect()).filter((r) => r.height > 40);
  const out = [];
  const view = innerHeight;
  for (const p of document.querySelectorAll('.flow-doc > p')) {
    const range = document.createRange();
    range.selectNodeContents(p);
    for (const line of range.getClientRects()) {
      if (line.height < 4 || line.bottom < 0 || line.top > view) continue;
      const mid = (line.top + line.bottom) / 2;
      const page = pages.find((r) => mid >= r.top - 2 && mid <= r.bottom + 2);
      if (!page || line.bottom > page.bottom + 2) out.push(`${p.textContent.slice(0, 30)} at ${Math.round(line.top)}`);
    }
  }
  return out.slice(0, 5);
}"""


def pad_for(desk, play, browsers, device, engine):
    pad = Pad(desk, play, browsers[engine], device)
    pad.start()
    pad.js("() => { const el = document.activeElement; if (el && el.blur) el.blur(); document.querySelector('#scroll').scrollTo(0, 0); }")
    time.sleep(1.2)
    return pad


def engines(play):
    return {"webkit": play.webkit.launch(), "chromium": play.chromium.launch(channel="msedge")}


def test_side_panels_never_squeeze_a_portrait_tablet(desk):
    with sync_playwright() as play:
        browsers = engines(play)
        try:
            for device, engine in PORTRAIT:
                pad = pad_for(desk, play, browsers, device, engine)
                try:
                    start = pad.js("() => flowZoom()")
                    check(start >= 0.74, f"{device}: Write opens at {start:.2f}, below 0.75")
                    pad.js(COMMENT)
                    time.sleep(1.6)
                    pad.page.keyboard.type("Check this figure")
                    time.sleep(0.8)
                    card = pad.js(CARD)
                    check(card and card["float"], f"{device}: a comment should float over the page in portrait: {card}")
                    check(abs(card["zoom"] - start) < 0.01, f"{device}: a comment changed the zoom from {start:.2f} to {card['zoom']:.2f}")
                    check(card["left"] >= 0 and card["right"] <= card["w"] and card["top"] >= 0 and card["bottom"] <= card["h"], f"{device}: the comment card is off screen: {card}")
                    check(card["font"] >= 15, f"{device}: comment text is {card['font']}px, under 15px")
                    pad.page.keyboard.press("Escape")
                    time.sleep(1.2)
                    check(abs(pad.js("() => flowZoom()") - start) < 0.01, f"{device}: closing the comment changed the zoom")
                    pad.js(TABLE)
                    time.sleep(0.8)
                    pad.tap(*pad.js(TABLE), wait=1.8)
                    panel = pad.js(PANEL)
                    check(panel, f"{device}: tapping the table did not open its panel")
                    check(abs(panel["zoom"] - start) < 0.01, f"{device}: the table panel changed the zoom from {start:.2f} to {panel['zoom']:.2f}")
                    check(abs(panel["bottom"] - panel["h"]) <= 2 and panel["left"] <= 2 and panel["right"] >= panel["w"] - 2, f"{device}: the table panel is not a bottom sheet: {panel}")
                    check(panel["top"] > panel["bar"], f"{device}: the table panel covers the format bar: {panel}")
                    check(panel["page"] >= 0, f"{device}: the page slid off the left edge: {panel}")
                    check(panel["barLeft"] >= 0 and panel["barRight"] <= panel["w"], f"{device}: the format bar runs off screen: {panel}")
                finally:
                    pad.context.close()
        finally:
            for browser in browsers.values():
                browser.close()


def test_closing_a_panel_keeps_the_comment_column(desk):
    with sync_playwright() as play:
        browsers = engines(play)
        try:
            pad = Pad.__new__(Pad)
            pad.desk, pad.device, pad.short = desk, "1280x800 tablet", []
            pad.context = browsers["chromium"].new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1.5, is_mobile=True, has_touch=True)
            pad.page = pad.context.new_page()
            try:
                pad.start()
                time.sleep(1.2)
                state = pad.js("() => ({ notes: (FLOW.notes || []).length, float: document.documentElement.classList.contains('notes-float'), side: flowSideWidth() })")
                check(state["notes"] and not state["float"] and state["side"] >= 260, f"the 1280 tablet should keep a comment column: {state}")
                wide = pad.js("() => { FLOW.sideMemo = { top: 0, width: innerWidth, rest: document.querySelector('#scroll').scrollTop, place: shellPlace() }; layout(); return S.scale * 1.3; }")
                time.sleep(1.4)
                after = pad.js("() => ({ scale: S.scale, fit: flowFitScale(), page: document.querySelector('.flow-zoomer').getBoundingClientRect().left, sideways: document.querySelector('#scroll').scrollWidth - document.querySelector('#scroll').clientWidth })")
                check(abs(after["scale"] - after["fit"]) < 0.01 and after["scale"] < wide - 0.01, f"closing a panel zoomed back past the comment column: {after}")
                check(after["page"] >= 0 and after["sideways"] <= 1, f"the page slid off the left edge: {after}")
            finally:
                pad.context.close()
        finally:
            for browser in browsers.values():
                browser.close()


def test_continue_writing_fits_the_header_and_pages(desk):
    with sync_playwright() as play:
        browsers = engines(play)
        try:
            pad = pad_for(desk, play, browsers, "Galaxy Tab S4", "chromium")
            try:
                pad.js("() => document.querySelector('#homeBtn').click()")
                time.sleep(2.5)
                pad.js("() => document.querySelector('#homeHero .home-go').click()")
                pad.page.wait_for_function("() => !document.documentElement.classList.contains('home') && FLOW.editor && FLOW.pageInfo", timeout=20000)
                time.sleep(4)
                head = pad.js(HEADER)
                check(not head["crossed"], f"header controls sit inside the mode switch after Continue writing: {head}")
                check(head["title"] >= 140 and head["titleRight"] <= head["modesLeft"] + 1, f"the title is squeezed after Continue writing: {head}")
                pad.js("() => document.querySelector('#scroll').scrollTo(0, 0)")
                time.sleep(0.8)
                for _ in range(6):
                    spill = pad.js(SPILL)
                    if spill:
                        break
                    pad.js("() => document.querySelector('#scroll').scrollBy(0, innerHeight * 0.7)")
                    time.sleep(0.5)
                check(not spill, f"text runs past the page bottom after Continue writing: {spill}")
            finally:
                pad.context.close()
        finally:
            for browser in browsers.values():
                browser.close()


def test_a_table_from_a_file_opens_its_cells_on_a_tablet(desk):
    with sync_playwright() as play:
        browsers = engines(play)
        try:
            pad = pad_for(desk, play, browsers, "iPad Mini", "webkit")
            try:
                pad.js(TABLE)
                time.sleep(0.8)
                pad.tap(*pad.js(TABLE), wait=1.8)
                panel = pad.js(PANEL)
                check(panel and panel["edit"], f"the table panel should offer Edit data: {panel}")
                pad.js("() => document.querySelector('#panel .table-edit-data').click()")
                pad.page.wait_for_function("() => typeof SHEET !== 'undefined' && SHEET.root && SHEET.root.querySelectorAll('td[data-r]').length > 4", timeout=10000)
                time.sleep(1.5)
                grid = pad.js(
                    "() => { const r = SHEET.root.getBoundingClientRect(); const cell = SHEET.root.querySelector('td[data-r]').textContent.trim(); const p = document.querySelector('#panel'); const floor = p && !p.hidden ? p.getBoundingClientRect().top : innerHeight; return { cell, src: rowGet(S.panel.model, 'src'), top: r.top, floor, cells: SHEET.root.querySelectorAll('td[data-r]').length }; }"
                )
                check(grid["cell"] and not grid["src"], f"Edit data should copy the file into the table: {grid}")
                check(grid["top"] < grid["floor"] - 40, f"the cell grid is hidden under the panel: {grid}")
            finally:
                pad.context.close()
        finally:
            for browser in browsers.values():
                browser.close()


def main():
    desk = Desk()
    failed = 0
    try:
        for test in (
            test_side_panels_never_squeeze_a_portrait_tablet,
            test_closing_a_panel_keeps_the_comment_column,
            test_continue_writing_fits_the_header_and_pages,
            test_a_table_from_a_file_opens_its_cells_on_a_tablet,
        ):
            started = time.time()
            try:
                test(desk)
                print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
            except AssertionError as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        desk.close()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

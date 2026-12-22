import json
import re
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import ROOT, App, check, files_close, files_open, home_open, press

sys.path.insert(0, str(ROOT / "engine"))

CLASSIC_DOC = """title: Quarterly Notes on the Riverside Project
look: classic
---

# Overview

The Riverside project moved forward steadily over the last three months. The team finished the survey of the north bank, agreed the plan for the new footpath and opened talks with the two landowners whose fields border the river.

Most of the work so far has been careful rather than visible. The survey took longer than planned because the water level stayed high well into June, which made two of the sample sites impossible to reach for several weeks.

## What the survey found

The north bank is more stable than the first study suggested. Erosion is concentrated in two short stretches near the old mill, and both can be protected with planting rather than stone.

### Footpath route

The agreed route follows the top of the bank for most of its length and drops to the water only where the ground is firm.

# Budget

The budget remains within the limit set at the start of the year. Savings from the planting approach offset the extra survey days, and a small reserve is held for the autumn work.

The project board will review the figures at its next meeting. Any change to the reserve will be reported in the autumn update, together with the final cost of the survey and the first estimate for the footpath works along the north bank.

Further detail on each line of the budget is available from the project office on request. The figures in this note are rounded to the nearest hundred and may change slightly once the last survey invoices arrive.

# Next quarter

The next quarter will focus on the landowner agreements and the planting plan. A short update will follow in the autumn, together with a revised budget that reflects the lower cost of planting and the time the survey team needs for the south bank.

Work on the south bank starts once the water level drops. The same method will be used there, so the two halves of the study can be compared directly and the planting plan can cover both banks in one season.

The team will also meet the parish council to agree how the footpath will be signed and maintained. The council has asked for a short plan before the winter, which the project office will prepare with the landowners.

## Risks

The main risk is another wet summer, which would delay the south bank survey again. A second risk is the cost of plants, which has risen this year. Both are covered by the reserve, and both will be reviewed at each board meeting until the work is finished.

## Decisions needed

The board is asked to approve the planting approach for the north bank, to release the first part of the reserve for the south bank survey and to agree the timetable for the footpath works set out in this note.

The board is also asked to confirm the membership of the steering group for the next year and to agree that the autumn update will include the first full budget for the footpath.
"""


NOTES_DOC = """title: Garden group notes
look: classic
---

The garden group met on Saturday to plan the spring planting. Twelve people came, and three of them were new to the group.

We agreed to start with the raised beds near the gate, because they get the most sun and are easiest to reach with the hose.

The next meeting is on the first Saturday of the month, at ten in the morning.
"""

PLACED = """(() => {
  const base = FLOW.sheet.getBoundingClientRect().top;
  const zoom = flowZoom();
  const out = [];
  let k = 0;
  FLOW.editor.state.doc.forEach((node, offset) => {
    if (!flowNodeLines(node).length) return;
    const rects = FLOW.lastRects[k] || [];
    k += 1;
    const dom = FLOW.editor.view.nodeDOM(offset);
    if (!dom || !rects.length || node.type.name !== 'paragraph') return;
    const top = (dom.getBoundingClientRect().top - base) / zoom - flowPageTop(rects[0].page);
    out.push([rects[0].page, node.textContent.slice(0, 16), Math.round((top - rects[0].y0 * FLOW_L) * 10) / 10]);
  });
  return out;
})()"""

CONTRAST = r"""(() => {
  const parse = (value) => {
    const fine = String(value).match(/^color\(srgb ([^)]+)\)/);
    if (fine) {
      const [r, g, b, a = 1] = fine[1].split(/[ /]+/).map(Number);
      return { r: r * 255, g: g * 255, b: b * 255, a };
    }
    const m = String(value).match(/rgba?\(([^)]+)\)/);
    if (!m) return null;
    const parts = m[1].split(/[ ,/]+/).filter(Boolean).map(Number);
    return { r: parts[0], g: parts[1], b: parts[2], a: parts.length > 3 ? parts[3] : 1 };
  };
  const lum = (c) => {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
  };
  const mix = (top, under) => ({ r: top.r * top.a + under.r * (1 - top.a), g: top.g * top.a + under.g * (1 - top.a), b: top.b * top.a + under.b * (1 - top.a), a: 1 });
  const background = (el) => {
    const layers = [];
    for (let node = el; node && node.nodeType === 1; node = node.parentElement) {
      const thumb = node.matches('.has-thumb > .on') && node.parentElement.querySelector(':scope > .seg-thumb');
      const c = parse(getComputedStyle(thumb || node).backgroundColor);
      if (c && c.a > 0) layers.push(c);
      if (c && c.a >= 1) break;
    }
    let base = { r: 255, g: 255, b: 255, a: 1 };
    for (let i = layers.length - 1; i >= 0; i -= 1) base = mix(layers[i], base);
    return base;
  };
  const opacity = (el) => {
    let o = 1;
    for (let node = el; node && node.nodeType === 1; node = node.parentElement) o *= Number(getComputedStyle(node).opacity);
    return o;
  };
  const bad = [];
  const seen = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const el = node.parentElement;
    if (!el || seen.has(el) || !node.textContent.trim()) continue;
    seen.add(el);
    if (el.closest('.flow-doc, .page, .pg-sheet, .ch-paper, .ch-thumb, [hidden], .leaving, svg, .fb, .flow-page-sheet, [aria-hidden=true], .tip, #tip, script, style')) continue;
    const box = el.getBoundingClientRect();
    if (!box.width || !box.height || box.bottom < 0 || box.top > innerHeight || box.right < 0 || box.left > innerWidth) continue;
    const style = getComputedStyle(el);
    if (style.visibility === 'hidden' || el.closest(':disabled, .disabled, [aria-disabled=true]')) continue;
    const o = opacity(el);
    if (o < 0.6) continue;
    const bg = background(el);
    const fgRaw = parse(style.color);
    if (!fgRaw) continue;
    const fg = mix({ ...fgRaw, a: fgRaw.a * o }, bg);
    const ratio = (Math.max(lum(fg), lum(bg)) + 0.05) / (Math.min(lum(fg), lum(bg)) + 0.05);
    const size = parseFloat(style.fontSize);
    const large = size >= 24 || (size >= 18.66 && Number(style.fontWeight) >= 700);
    if (ratio < (large ? 3 : 4.5)) bad.push([node.textContent.trim().slice(0, 30), Math.round(ratio * 100) / 100, style.color, `rgb(${Math.round(bg.r)},${Math.round(bg.g)},${Math.round(bg.b)})`, el.className && String(el.className).slice(0, 40)]);
  }
  return bad;
})()"""


def theme(app, name):
    app.js(f"UI.theme = {json.dumps(name)}; applyAppearance(); 0")
    app.wait(f"document.documentElement.dataset.theme === {json.dumps(name)} && !CLASSIC.swap", 5, f"the {name} theme")
    time.sleep(0.4)


def classic_doc(app):
    path = app.essays / "Classic notes.txt"
    path.write_text(CLASSIC_DOC, encoding="utf-8")
    return path


def open_doc(app, path):
    app.js(f"openPath({json.dumps(str(path))})")
    app.wait(f"(S.path || '').endsWith({json.dumps(path.name)}) && typeof FLOW !== 'undefined' && FLOW.on && !!FLOW.editor", 30, f"{path.name} to open")
    app.settled(60)


def test_classic_theme_applies_and_persists(app):
    app.fresh()
    try:
        check("classic" in app.js("THEMES.map((t) => t.id)"), "Classic should be one of the themes")
        app.js("openSettings('appearance'); 0")
        app.wait("!!document.querySelector('#panel .set-page[data-section=appearance]:not([hidden]) .themes .theme[data-pick=classic]')", 5, "the Classic card in the Settings theme grid")
        time.sleep(0.4)
        label = app.js("document.querySelector('#panel .themes .theme[data-pick=classic] .theme-label').textContent")
        check(label == "Classic", f"the Classic card should be named Classic: {label}")
        press(app, "#panel .themes .theme[data-pick=classic]")
        time.sleep(0.6)
        check(app.js("document.documentElement.dataset.theme") == "classic" and app.js("localStorage.getItem('studio.theme')") == "classic", "picking Classic should apply and keep it")
        check(app.js("document.querySelector('#panel .themes .theme[data-pick=classic]').getAttribute('aria-checked')") == "true", "the Classic card should be checked")
        app.js("closeSettings(); 0")
        app.browser.go(app.url)
        app.wait("document.readyState === 'complete' && typeof applyAppearance === 'function'", 20, "the app to reload")
        time.sleep(1)
        look = app.js("""(() => {
          const css = (el, key) => el ? getComputedStyle(el)[key] : '';
          return {
            theme: document.documentElement.dataset.theme,
            font: css(document.body, 'fontFamily'),
            bar: css(document.getElementById('bar'), 'backgroundColor'),
            grid: [css(document.getElementById('scroll'), 'backgroundImage'), css(document.getElementById('start'), 'backgroundImage')],
            accent: getComputedStyle(document.documentElement).getPropertyValue('--green').trim(),
          };
        })()""")
        check(look["theme"] == "classic", f"Classic should come back after a reload: {look}")
        check(look["font"].startswith('"Segoe UI"') or look["font"].startswith("Segoe UI"), f"Classic should use the system interface font: {look}")
        check(look["bar"] == "rgb(255, 255, 255)", f"the Classic bar should be white: {look}")
        check(all(image == "none" for image in look["grid"]), f"Classic should have no grid mat: {look}")
        check(look["accent"] == "#2f6fd6", f"Classic should use its one calm blue: {look}")
    finally:
        theme(app, "periwinkle")


def test_classic_home_has_templates_and_recent_cards(app):
    app.fresh()
    try:
        theme(app, "classic")
        home_open(app)
        app.wait("!!document.querySelector('#classicHome .ch-card') && document.querySelectorAll('#classicHome .ch-tile').length > 1", 10, "the Classic Home with its templates")
        seen = app.js("""(() => {
          const shown = (el) => !!el && el.getClientRects().length > 0;
          return {
            tiles: [...document.querySelectorAll('#classicHome .ch-tile .ch-tile-name')].map((el) => el.textContent),
            cards: [...document.querySelectorAll('#classicHome .ch-card')].map((el) => [el.querySelector('.ch-name').textContent, el.querySelector('.ch-when').textContent.trim(), !!el.querySelector('.ch-more')]),
            hero: shown(document.getElementById('homeHero')),
            heads: [...document.querySelectorAll('#classicHome h2')].map((el) => el.textContent),
          };
        })()""")
        check(seen["tiles"][0] == "Blank document" and len(seen["tiles"]) > 1, f"the band should start with Blank document, then templates: {seen}")
        check(seen["heads"] == ["Start a new document", "Recent documents"], f"Classic Home headings: {seen}")
        check(seen["cards"] and all(when.startswith(("Opened ", "Edited ")) and more for _, when, more in seen["cards"]), f"each recent card needs a time and its menu: {seen}")
        check(seen["cards"][0][1].startswith("Opened "), f"the document just opened should say when it was opened: {seen}")
        check(not seen["hero"], f"the default Home hero should not show in Classic: {seen}")
        app.js("document.querySelector('#classicHome .ch-more').click(); 0")
        app.wait("!!document.querySelector('.menu:not(.leaving)')", 5, "the document menu on a Classic card")
        items = app.js("[...document.querySelectorAll('.menu:not(.leaving) .item, .menu:not(.leaving) button')].map((b) => b.textContent.trim()).filter(Boolean)")
        check("Rename" in items and "Delete" in items, f"the Classic card menu should be the usual document menu: {items}")
        app.browser.key("Escape")
        time.sleep(0.4)
        app.js("localStorage.setItem('studio.recentView', 'grid'); 0")
        press(app, "#classicHome .ch-tools .round")
        app.wait("!!document.querySelector('#classicHome .ch-recent.ch-list .ch-card')", 5, "the Classic list view")
        time.sleep(0.6)
        rows = app.js(
            "[...document.querySelectorAll('#classicHome .ch-card')].map((c) => [c.querySelector('.ch-name').textContent, Math.round(c.querySelector('.ch-name').getBoundingClientRect().width), Math.round(c.querySelector('.ch-when').getBoundingClientRect().width)])"
        )
        check(rows and all(name >= 200 and when >= 80 for _, name, when in rows), f"list rows should keep room for the title and the time: {rows}")
        press(app, "#classicHome .ch-tools .round")
        app.wait("!document.querySelector('#classicHome .ch-list')", 5, "the Classic grid view")
        theme(app, "periwinkle")
        time.sleep(0.4)
        back = app.js("({ hero: document.getElementById('homeHero').getClientRects().length > 0, classic: document.getElementById('classicHome').getClientRects().length > 0 })")
        check(back["hero"] and not back["classic"], f"leaving Classic on Home should bring the usual Home back: {back}")
    finally:
        theme(app, "periwinkle")


SWAP = """(() => {
  window.__swap = [];
  const start = document.getElementById('start');
  const shown = (el) => { if (!el || !el.getClientRects().length) return 0; let o = 1; for (let node = el; node && node.nodeType === 1; node = node.parentElement) { const style = getComputedStyle(node); if (style.visibility === 'hidden') return 0; o *= Number(style.opacity); } return o; };
  const tick = () => {
    const box = document.getElementById('classicHome');
    const seen = [...box.querySelectorAll('img')].filter((img) => { const r = img.getBoundingClientRect(); return r.width && r.bottom > 0 && r.top < innerHeight; });
    window.__swap.push({ t: Math.round(performance.now()), classic: shown(box), hero: shown(start.querySelector('.hero')), blank: seen.filter((img) => !(img.complete && img.naturalWidth)).length, mat: getComputedStyle(start).backgroundColor });
    if (window.__swap.length < 120) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
  return 0;
})()"""


def test_switching_to_classic_on_home_hands_over_without_blanks(app):
    app.fresh()
    try:
        home_open(app)
        time.sleep(1.6)
        app.js(SWAP)
        app.js("UI.theme = 'classic'; applyAppearance(); 0")
        app.wait("window.__swap.length >= 120", 10, "the theme switch frames")
        frames = app.js("window.__swap")
        both = [frame for frame in frames if frame["classic"] > 0.02 and frame["hero"] > 0.02]
        check(not both, f"the old Home and the Classic Home must never show together: {both[:3]}")
        lit = [frame for frame in frames if frame["classic"] > 0.02]
        check(lit and not any(frame["blank"] for frame in lit), f"Classic Home should only appear once its pictures are drawn: {[frame for frame in lit if frame['blank']][:3]}")
        firm = [frame for frame in lit if frame["classic"] >= 0.5]
        mats = [[int(part) for part in re.findall(r"\d+", frame["mat"])[:3]] for frame in firm[:1]]
        check(firm and all(min(mat) >= 240 for mat in mats), f"Classic Home should come in on its own white desk, not the old colour: {firm[:1]}")
        gone = [frame["t"] for frame in frames if frame["hero"] <= 0.02]
        came = [frame["t"] for frame in lit]
        check(gone and came and came[0] - frames[0]["t"] < 1200, f"the switch should finish quickly: {frames[0]['t']} {gone[:1]} {came[:1]}")
        theme(app, "periwinkle")
        back = app.js("({ hero: document.getElementById('homeHero').getClientRects().length > 0, classic: document.getElementById('classicHome').getClientRects().length > 0 })")
        check(back["hero"] and not back["classic"], f"switching back should bring the usual Home: {back}")
    finally:
        theme(app, "periwinkle")


LATE_START = """(() => {
  const add = document.addEventListener.bind(document);
  document.addEventListener = function (type, run, options) {
    if (type === 'DOMContentLoaded' && run && run.name === 'classicInit') {
      return add(type, () => setTimeout(() => {
        window.__homeFirst = document.documentElement.classList.contains('home');
        run();
      }, 1500), options);
    }
    return add(type, run, options);
  };
})()"""


def test_classic_home_draws_when_home_shows_before_classic_starts(app):
    app.fresh()
    script = None
    try:
        theme(app, "classic")
        home_open(app)
        script = app.browser.send("Page.addScriptToEvaluateOnNewDocument", {"source": LATE_START})["identifier"]
        app.browser.go(app.url)
        app.wait("window.__homeFirst !== undefined", 20, "Classic to start after Home")
        check(app.js("window.__homeFirst"), "Home should already be showing when Classic starts in this check")
        app.wait("document.querySelectorAll('#classicHome .ch-open').length > 0 && document.querySelectorAll('#classicHome .ch-tile').length > 0", 5, "the Classic Home to draw once Classic starts")
        shown = app.js("({ classic: document.getElementById('classicHome').getClientRects().length > 0, hero: document.getElementById('homeHero').getClientRects().length > 0 })")
        check(shown["classic"] and not shown["hero"], f"a late start should still show the Classic Home and only that: {shown}")
    finally:
        if script:
            app.browser.send("Page.removeScriptToEvaluateOnNewDocument", {"identifier": script})
        theme(app, "periwinkle")


def test_classic_cards_grow_open_and_land_in_their_thumbnail(app):
    from test_home import FRAMES, landed_once

    app.fresh()
    try:
        theme(app, "classic")
        home_open(app)
        app.wait("!!document.querySelector('#classicHome .ch-grid > .ch-card:first-child .ch-thumb > img')", 10, "a Classic card with its first page")
        app.js(
            """(() => {
          window.__source = document.querySelector('#classicHome .ch-grid > .ch-card:first-child .ch-thumb');
          window.__opening = [];
          window.__stop = false;
          const tick = () => {
            if (document.getElementById('scroll').classList.contains('feel-flying')) window.__opening.push([...window.__source.children].every((child) => getComputedStyle(child).visibility === 'hidden') || Number(getComputedStyle(window.__source).opacity) === 0);
            if (!window.__stop) requestAnimationFrame(tick);
          };
          requestAnimationFrame(tick);
          setTimeout(() => (window.__stop = true), 6000);
          return 0;
        })()"""
        )
        press(app, "#classicHome .ch-grid > .ch-card:first-child .ch-open")
        app.wait("!document.documentElement.classList.contains('home') && !document.getElementById('start').classList.contains('feel-keep')", 15, "the document to open from its card")
        opening = app.js("window.__opening")
        check(opening and all(opening), f"a Classic card should grow into the page without showing both texts: {opening}")
        app.wait("S.pages.length && S.pages.every((page) => page.url) && !S.dirty && FLOW.marks && FLOW.marks.children.length && !FLOW.placing", 30, "the pages to draw")
        app.caret_to_paragraph("Newcomen")
        time.sleep(1.2)
        app.js(FRAMES % json.dumps("#classicHome .ch-grid > .ch-card:first-child .ch-thumb > img"))
        app.js("goHome(); 0")
        time.sleep(2.2)
        frames = app.js("window.__frames")
        landed_once(frames, "into the Classic card")
        end = max(index for index, frame in enumerate(frames) if frame["landing"])
        after = [frame["home"] for frame in frames[end + 1 :]]
        check(after and min(after) > 0.98, f"Classic Home must not fade in again after the page lands: {after}")
    finally:
        theme(app, "periwinkle")


def test_classic_new_documents_start_classic_and_old_ones_stay(app):
    app.fresh()
    try:
        before = app.js("S.source")
        theme(app, "classic")
        time.sleep(0.6)
        check(app.js("S.source") == before, "picking the Classic theme must not change an open document")
        home_open(app)
        app.wait("!!document.querySelector('#classicHome .ch-tile[data-template=\"\"]')", 10, "the Blank document tile")
        began = time.time()
        press(app, "#classicHome .ch-tile[data-template='']")
        app.wait("!document.documentElement.classList.contains('home') && /^look:\\s*classic\\s*$/m.test(S.source || '')", 15, "a new Classic document")
        check(time.time() - began < 3, f"a new document should open within 3 s: {time.time() - began:.1f}s")
        app.settled(60)
        made = Path(app.js("S.path"))
        check("look: classic" in made.read_text(encoding="utf-8"), "the new document should be saved with the Classic design")
        theme(app, "periwinkle")
        home_open(app)
        app.js("createFrom({ id: '', name: 'Blank' }); 0")
        app.wait(
            "!document.documentElement.classList.contains('home') && (S.path || '') !== " + json.dumps(str(made)) + " && typeof S.source === 'string' && S.source.length > 0",
            15,
            "a second new document",
        )
        check("look:" not in app.js("S.source"), "outside the Classic theme a new document keeps the usual design")
    finally:
        theme(app, "periwinkle")


def test_classic_design_matches_in_write_view_and_pdf(app):
    import pymupdf

    from lib.parse import LOOKS

    app.fresh()
    design = app.js("CLASSIC.design")
    check(
        all(LOOKS["classic"].get(key) == value for key, value in design.items()) and {"font", "font-size", "line-spacing", "paragraph-spacing", "heading-style", "justify", "margins"} <= set(design),
        f"the Write view's first paint should use the engine's Classic design: {design} / {LOOKS['classic']}",
    )
    path = classic_doc(app)
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home')", 10, "Home")
    app.js(f"openPath({json.dumps(str(path))}); 0")
    app.wait("!document.documentElement.classList.contains('home') && (S.path || '').endsWith('Classic notes.txt')", 20, "the Classic document to start opening")
    first = app.js("({ font: S.settings.font, spacing: S.settings['line-spacing'], rendered: !!S.pages.length })")
    check(first["font"] == "Calibri" and first["spacing"] == "1.25", f"a Classic document should open in its own face before the first render: {first}")
    open_doc(app, path)
    seen = app.js("""(() => {
      const doc = document.querySelector('.flow-doc');
      const p = doc.querySelector('p');
      const one = doc.querySelector('h1');
      const two = doc.querySelector('h2');
      const three = doc.querySelector('h3');
      const style = (el) => getComputedStyle(el);
      const size = (el) => parseFloat(style(el).fontSize);
      return {
        font: style(p).fontFamily,
        align: style(p).textAlign,
        ratio: parseFloat(style(p).lineHeight) / size(p),
        heads: [size(one) / size(p), size(two) / size(p), size(three) / size(p)],
        weight: [style(one).fontWeight, style(two).fontWeight, style(three).fontWeight],
        italic: style(three).fontStyle,
        after: parseFloat(style(p).marginBottom) / size(p),
        colour: [style(one).color, style(two).color],
        rule: style(one).borderBottomStyle,
        numbers: doc.querySelectorAll('.hnum').length ? [...doc.querySelectorAll('.hnum')].map((el) => el.textContent.trim()).filter(Boolean).length : 0,
        settings: S.settings,
      };
    })()""")
    check([name.strip("\"' ") for name in seen["font"].split(",") if "EB Arabic" not in name][0] == "Calibri", f"the Write view should use the Classic body face: {seen}")
    check(seen["align"] in ("left", "start"), f"Classic text is left-aligned: {seen}")
    check(abs(seen["ratio"] - 1.25) < 0.02 and abs(seen["after"] - 0.75) < 0.02, f"Classic line and paragraph spacing in the Write view: {seen}")
    for got, want in zip(seen["heads"], (16 / 11, 13 / 11, 11.5 / 11)):
        check(abs(got - want) < 0.02, f"Classic heading sizes in the Write view: {seen}")
    check(all(int(weight) >= 700 for weight in seen["weight"]) and seen["italic"] == "normal", f"Classic headings are plain bold: {seen}")
    check(all(colour in ("rgb(20, 20, 20)", "rgb(31, 31, 31)") for colour in seen["colour"]) and seen["rule"] == "none", f"Classic headings have no colour and no rule: {seen}")
    check(seen["numbers"] == 0, f"Classic headings are not numbered: {seen}")
    placed = app.js(PLACED)
    check(app.js("S.pages.length") >= 2 and len({page for page, _, _ in placed}) >= 2, f"the Classic test document should fill two pages: {placed}")
    check(all(abs(off) <= 2 for _, _, off in placed), f"every Classic paragraph should sit where the PDF puts it, on every page: {placed}")
    from build import studio_build

    out = Path(tempfile.mkdtemp(prefix="manicule-classic-")) / "classic.pdf"
    result = studio_build(path, CLASSIC_DOC, out)
    pdf = pymupdf.open(out)
    spans = [span for block in pdf[0].get_text("dict")["blocks"] if block["type"] == 0 for line in block["lines"] for span in line["spans"] if span["text"].strip()]
    title = spans[0]
    body = [span for span in spans if span["text"].startswith("The Riverside")][0]
    heads = {span["text"].strip(): span for span in spans if span["text"].strip() in ("Overview", "What the survey found", "Footpath route")}
    check(title["text"].startswith("Quarterly Notes") and "Bold" in title["font"], f"the PDF should open with a plain bold title: {title}")
    check(body["font"].split("+")[-1].split("-")[0].split(" ")[0] in ("Calibri", "Carlito") and abs(body["size"] - 11) < 0.1, f"the PDF body should be the Classic face at 11 pt: {body}")
    check([round(heads[name]["size"], 1) for name in ("Overview", "What the survey found", "Footpath route")] == [16.0, 13.0, 11.5], f"the PDF heading sizes should match the Write view: {heads}")
    check(all(heads[name]["color"] == 0x141414 for name in heads), f"the PDF headings should be near-black: {heads}")
    check(result["settings"]["font"] == "Calibri" and result["settings"]["line-spacing"] == "1.25", f"the Classic settings: {result['settings']}")


def design_looks(app):
    app.js("if (S.settingsOpen) closeSettings(); openSettings('page'); 0")
    app.wait("document.querySelectorAll('#panel .set-page:not([hidden]) .set-pics[aria-label=Look] .set-pic').length === 4", 5, "the document looks")
    time.sleep(0.4)
    return app.js("[...document.querySelectorAll('#panel .set-pics[aria-label=Look] .set-pic')].map((b) => [b.querySelector('.set-pic-name').textContent, b.getAttribute('aria-checked')])")


def design_pick(app, value):
    press(app, f'#panel .set-pics[aria-label=Look] .set-pic[data-value="{value}"]')


def test_classic_design_is_a_choice_in_design(app):
    app.fresh()
    app.js("commitHistory(); setHeader('look', 'compact'); commitHistory(); 0")
    app.settled(60)
    names = ["Standard", "Document", "Compact", "Classic look"]
    looks = design_looks(app)
    check([name for name, _ in looks] == names and dict(looks)["Compact"] == "true", f"Design should show every look by name, with the current one chosen: {looks}")
    design_pick(app, "classic")
    app.wait("/^look:\\s*classic\\s*$/m.test(S.source)", 5, "the Classic look to be picked")
    source = app.js("S.source")
    check("font: Cambria" not in source and "section-breaks:" not in source, f"the Classic look should take over the document's own type settings: {source[:400]}")
    check("cover-line: Candidate number" in source and "list-of-figures: yes" in source, f"the Classic look must leave the document's content settings alone: {source[:400]}")
    app.settled(60)
    check(app.js("S.settings.font") == "Calibri", f"the whole document should turn Classic, not half of it: {app.js('S.settings')}")
    app.wait("document.querySelector('#panel .set-page:not([hidden]) .drop, #panel .set-page:not([hidden]) .fpick')?.closest('.set-row').textContent.includes('Calibri')", 10, "the open panel to show the new font")
    check("look: classic" in app.essay.read_text(encoding="utf-8"), "the Classic look should be saved")
    app.browser.go(app.url)
    app.wait("document.readyState === 'complete' && typeof flowLoad === 'function'", 20, "the app to reload")
    open_doc(app, app.essay)
    looks = design_looks(app)
    check([name for name, _ in looks] == names and dict(looks)["Classic look"] == "true", f"after a reload no row renames itself and Classic look stays chosen: {looks}")
    design_pick(app, "compact")
    app.wait("/^look:\\s*compact\\s*$/m.test(S.source)", 5, "the Compact look to come back")
    source = app.js("S.source")
    check("font: Cambria" in source and "section-breaks: no" in source, f"leaving Classic should bring back the document's own settings: {source[:400]}")
    app.js("closeSettings(); 0")


def test_classic_text_meets_contrast(app):
    app.fresh()
    try:
        theme(app, "classic")
        time.sleep(0.6)
        weak = {"write": app.js(CONTRAST)}
        app.js("openSettings(); 0")
        time.sleep(1)
        weak["settings"] = app.js(CONTRAST)
        app.js("closeSettings(); 0")
        time.sleep(0.6)
        home_open(app)
        app.wait("!!document.querySelector('#classicHome .ch-card')", 10, "the Classic Home")
        time.sleep(0.6)
        weak["home"] = app.js(CONTRAST)
        weak = {where: found for where, found in weak.items() if found}
        check(not weak, f"Classic text should meet WCAG AA: {weak}")
    finally:
        theme(app, "periwinkle")


PICKED_SEGMENT = """(() => {
  const pen = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const lum = (color) => {
    pen.fillStyle = color;
    pen.fillRect(0, 0, 1, 1);
    const [r, g, b] = [...pen.getImageData(0, 0, 1, 1).data].map((v) => v / 255).map((v) => (v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  return [...document.querySelectorAll('.fv-back .segments')].map((box) => {
    const on = box.querySelector('button.on');
    const thumb = box.querySelector('.seg-thumb');
    const pair = [lum(getComputedStyle(on).color), lum(getComputedStyle(thumb && thumb.getClientRects().length ? thumb : on).backgroundColor)].sort((a, b) => b - a);
    return [on.textContent.trim() || on.title, Math.round(((pair[0] + 0.05) / (pair[1] + 0.05)) * 100) / 100];
  });
})()"""


def test_a_picked_segment_reads_clearly_in_classic(app):
    app.fresh()
    try:
        theme(app, "classic")
        time.sleep(0.6)
        files_open(app)
        seen = app.js(PICKED_SEGMENT)
        check(seen and all(ratio >= 4.5 for _, ratio in seen), f"the picked segment should be readable in Classic: {seen}")
        files_close(app)
    finally:
        theme(app, "periwinkle")


def test_bundled_classic_face_serves_the_pdf_without_calibri():
    from lib import fonts

    keep = fonts.find_system, fonts.downloaded, fonts.install, fonts.catalogue, fonts.faces, fonts.say
    fetched = []
    fonts.find_system = lambda family: None
    fonts.catalogue = lambda: {"carlito": {"family": "Carlito"}}
    fonts.faces = lambda ident, as_name: f"every alphabet of {ident} as {as_name}"
    fonts.say = lambda message: None
    try:
        fonts.downloaded = lambda ident: False
        fonts.install = lambda ident: fetched.append(ident) or False
        offline = fonts.resolve("Calibri", lambda message: None)
        fonts.install = lambda ident: fetched.append(ident) or True
        online = fonts.resolve("Calibri", lambda message: None)
        fonts.downloaded = lambda ident: True
        kept = fonts.resolve("Calibri", lambda message: None)
    finally:
        fonts.find_system, fonts.downloaded, fonts.install, fonts.catalogue, fonts.faces, fonts.say = keep
    files = sorted(path.name for path in (ROOT / "studio" / "typefaces").glob("carlito-latin-*.woff2"))
    check(len(files) == 4 and (ROOT / "studio" / "typefaces" / "OFL-Carlito.txt").is_file(), f"Carlito and its licence should be bundled: {files}")
    check(offline.count("@font-face") == 4 and "font-family: 'Calibri'" in offline and "carlito-latin-700-italic.woff2" in offline, f"Calibri should fall back to the bundled Carlito when the full family cannot be fetched: {offline[:300]}")
    full = "every alphabet of carlito as Calibri"
    check(online == full and kept == full and fetched == ["carlito", "carlito"], f"the full Carlito should be fetched and used whenever it can be: {online!r} {kept!r} {fetched}")


def test_classic_word_export_matches():
    from docx import Document
    from lib import docx_export

    folder = Path(tempfile.mkdtemp(prefix="manicule-classic-"))
    path = folder / "Classic notes.txt"
    path.write_text(CLASSIC_DOC, encoding="utf-8")
    done = docx_export.export(str(path), str(folder / "classic.docx"))
    doc = Document(done["path"])
    normal = doc.styles["Normal"]
    check(normal.font.name == "Calibri" and normal.font.size.pt == 11, f"Word Normal should be Calibri 11: {normal.font.name} {normal.font.size}")
    heads = [doc.styles[f"Heading {level}"] for level in (1, 2, 3)]
    check([round(style.font.size.pt, 1) for style in heads] == [16.0, 13.0, 11.5], f"Word heading sizes: {[style.font.size for style in heads]}")
    check(all(style.font.bold and not style.font.italic for style in heads), "Word headings should be plain bold")
    check(doc.paragraphs[0].text.startswith("Quarterly Notes"), f"Word should open with the plain title: {doc.paragraphs[0].text}")


def title_cases(folder):
    letter = (ROOT / "studio" / "starters" / "letter.txt").read_text(encoding="utf-8").replace("look: compact", "look: classic")
    contents = NOTES_DOC.replace("look: classic", "look: classic\ncontents: yes").replace("---\n\n", "---\n\n# Plan\n\n", 1)
    made = {}
    for name, source in (("notes", NOTES_DOC), ("letter", letter), ("contents", contents)):
        path = folder / f"{name}.txt"
        path.write_text(source, encoding="utf-8")
        made[name] = (path, source)
    return made


def test_classic_title_shares_its_page_with_the_text():
    import pymupdf
    from build import studio_build
    from docx import Document
    from lib import docx_export

    folder = Path(tempfile.mkdtemp(prefix="manicule-classic-title-"))
    pages = {}
    for name, (path, source) in title_cases(folder).items():
        studio_build(path, source, folder / f"{name}.pdf")
        pdf = pymupdf.open(folder / f"{name}.pdf")
        pages[name] = [pdf[index].get_text() for index in range(len(pdf))]
        doc = Document(docx_export.export(str(path), str(folder / f"{name}.docx"))["path"])
        breaks = [paragraph.text[:30] for paragraph in doc.paragraphs if paragraph.paragraph_format.page_break_before]
        check(not breaks, f"Word must not push the text after the Classic title to a new page ({name}): {breaks}")
        follow = doc.paragraphs[1].paragraph_format.space_before
        check(follow is None or follow.pt <= 12, f"Word should keep the text close under the Classic title ({name}): {follow}")
    check(len(pages["notes"]) == 1 and "Garden group notes" in pages["notes"][0] and "The garden group met" in pages["notes"][0], f"a Classic title and the text after it share page one: {pages['notes']}")
    check(len(pages["letter"]) == 1 and "Dear Name" in pages["letter"][0], f"a letter switched to Classic stays on one page: {pages['letter']}")
    check(len(pages["contents"]) == 2 and "Contents" in pages["contents"][0] and "Garden group notes" in pages["contents"][0] and "The garden group met" in pages["contents"][1], f"a Classic title shares its page with the contents, and the text starts after them: {pages['contents']}")


def test_classic_title_and_text_share_page_one_in_the_write_view(app):
    app.fresh()
    path = app.essays / "Garden group notes.txt"
    path.write_text(NOTES_DOC, encoding="utf-8")
    open_doc(app, path)
    seen = app.js("({ pages: S.pages.length, front: FLOW.frontCount || 0, first: (FLOW.lastRects[0] || [])[0] })")
    check(seen["pages"] == 1 and seen["front"] == 0 and seen["first"] and seen["first"]["page"] == 0, f"the Write view should put the text on page one under the Classic title: {seen}")
    check(seen["first"]["y0"] > 60, f"the first paragraph should sit below the title, not over it: {seen}")


TESTS = [
    test_classic_theme_applies_and_persists,
    test_classic_home_has_templates_and_recent_cards,
    test_switching_to_classic_on_home_hands_over_without_blanks,
    test_classic_home_draws_when_home_shows_before_classic_starts,
    test_classic_cards_grow_open_and_land_in_their_thumbnail,
    test_classic_new_documents_start_classic_and_old_ones_stay,
    test_classic_design_matches_in_write_view_and_pdf,
    test_classic_title_and_text_share_page_one_in_the_write_view,
    test_classic_design_is_a_choice_in_design,
    test_classic_text_meets_contrast,
    test_a_picked_segment_reads_clearly_in_classic,
]
ENGINE = [test_bundled_classic_face_serves_the_pdf_without_calibri, test_classic_word_export_matches, test_classic_title_shares_its_page_with_the_text]


def main():
    words = sys.argv[1:]
    failed = 0
    ran = 0
    for test in ENGINE:
        if words and not any(word in test.__name__ for word in words):
            continue
        ran += 1
        started = time.time()
        try:
            test()
            print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
        except Exception as error:
            failed += 1
            print(f"  FAIL  {test.__name__}  {error}", flush=True)
    chosen = [test for test in TESTS if not words or any(word in test.__name__ for word in words)]
    if chosen:
        app = App()
        try:
            for test in chosen:
                ran += 1
                started = time.time()
                try:
                    test(app)
                    print(f"  pass  {test.__name__}  ({time.time() - started:.1f}s)", flush=True)
                except Exception as error:
                    failed += 1
                    print(f"  FAIL  {test.__name__}  {error}", flush=True)
        finally:
            app.close()
    print(f"{ran - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

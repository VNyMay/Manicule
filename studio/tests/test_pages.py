import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import ROOT, App, check

STUDIO = ROOT / "studio"
ENGINE = ROOT / "engine"

ARRIVING = """(() => {
  const el = document.getElementById(FLOW.on ? 'flow' : 'pages');
  const fades = el.getAnimations({ subtree: true }).filter((a) => a.playState === 'running' && !(a instanceof CSSAnimation) && !(a instanceof CSSTransition) && a.effect.getKeyframes().some((k) => 'opacity' in k));
  return fades.map((a) => [a.effect.getKeyframes()[0].opacity, a.effect.getTiming().duration, a.effect.target === el || a.effect.target.classList.contains('page') || a.effect.target.classList.contains('pg-sheet'), a.effect.target.className]);
})()"""


def rule(text, selector):
    found = re.search(r"(?:^|[}\s])" + re.escape(selector) + r"\s*\{([^{}]*)\}", text, re.M)
    return found.group(1) if found else ""


def test_cover_text_wraps_alike_in_designer_and_pdf():
    engine = (ENGINE / "essay.css").read_text(encoding="utf-8")
    designer = (STUDIO / "coverfree.css").read_text(encoding="utf-8")
    printed = "balance" in rule(engine, ".cvx-text")
    shown = "balance" in rule(designer, ".cvb-text")
    check(printed == shown, f"cover text boxes should wrap the same way in the designer and the PDF: {rule(engine, '.cvx-text')} vs {rule(designer, '.cvb-text')}")
    check((printed or "balance" in rule(engine, ".cvx-title")) == (shown or "balance" in rule(designer, ".cvb-title")), "cover titles should wrap the same way in the designer and the PDF")
    code = (STUDIO / "coverfree.js").read_text(encoding="utf-8")
    check("cvb-title" in code and "{title}" in re.search(r"function cvBalanced\(box\) \{(.*?)\n\}", code, re.S).group(1), "title boxes should be marked so their lines can follow the PDF")


SPEC = re.compile(r"#[\w-]+|\.[\w-]+|\[[^\]]*\]|:(?!not\b|is\b|where\b)[\w-]+|(?<![\w.#:-])[a-z][\w-]*")


def spec(selector):
    found = SPEC.findall(selector)
    return (sum(item.startswith("#") for item in found), sum(item[0] in ".[:" for item in found), sum(item[0].isalpha() for item in found))


def last_classes(selector):
    return set(re.findall(r"\.([\w-]+)", re.split(r"[\s>+~]+", selector.strip())[-1]))


def still_moves(text):
    calm = re.search(r"@media \(prefers-reduced-motion: reduce\) \{(.*?)\n\}", text, re.S)
    reduced = [(sel.strip(), body) for chunk in re.findall(r"@media \(prefers-reduced-motion: reduce\) \{(.*?)\n\}", text, re.S) for group, body in re.findall(r"([^{}]+)\{([^{}]*)\}", chunk) for sel in group.split(",")]
    plain = re.sub(r"@media[^{]*\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}", "", text)
    bad = []
    for group, body in re.findall(r"([^{}]+)\{([^{}]*)\}", plain):
        props = dict((key.strip(), value.strip()) for key, value in re.findall(r"(scale|translate)\s*:\s*([^;]+);", body))
        moving = [key for key, value in props.items() if (key == "scale" and value != "1") or (key == "translate" and value not in ("0 0", "0", "-50% 0"))]
        for selector in group.split(","):
            selector = selector.strip()
            for key in moving:
                cover = [sel for sel, calm_body in reduced if re.search(rf"(?<![-\w]){key}\s*:", calm_body) and spec(sel) >= spec(selector) and last_classes(sel) >= last_classes(selector)]
                if not cover:
                    bad.append(f"{selector} {{{key}}}")
    return bad if calm else ["no reduced-motion block"]


def test_reduced_motion_outranks_every_state():
    for name in ("place.css", "pager.css"):
        bad = still_moves((STUDIO / name).read_text(encoding="utf-8"))
        check(not bad, f"{name}: these states still move under reduced motion: {bad}")
    css = (STUDIO / "coverfree.css").read_text(encoding="utf-8")
    calm = " ".join(re.findall(r"@media \(prefers-reduced-motion: reduce\) \{(.*?)\n\}", css, re.S))
    check(".cvh" in calm and ".cvrot" in calm, "the cover handles should not spring under reduced motion")


def test_classic_layout_title_matches_the_classic_cover():
    css = (ENGINE / "essay.css").read_text(encoding="utf-8")
    height = re.search(r"line-height:\s*([\d.]+)", rule(css, ".cover-ib .ib-title")).group(1)
    preset = re.search(r"classic: \(ink\) => \[(.*?)\n  \],", (STUDIO / "coverpage.js").read_text(encoding="utf-8"), re.S).group(1)
    box = re.search(r"cvTextBox\('\{title\}', \{([^}]*)\}", preset).group(1)
    check(f"line: '{height}'" in box, f"customising the classic cover should keep its title leading of {height}: {box}")
    foot = re.search(r"cvTextBox\('([^']*\{words\}[^']*)'", preset).group(1)
    check("{author}" in foot, f"the classic foot should keep name, session and word count together like the classic cover: {foot}")


def test_insert_points_and_grips_never_snap():
    css = (STUDIO / "place.css").read_text(encoding="utf-8")
    check("transition" in rule(css, ".ins"), "the insert point should fade in, not pop")
    check("transition" in rule(css, ".grip"), "the drag grip should ease its hover colour")
    check("scale" in rule(css, ".grip:active"), "the drag grip should give press feedback")
    check("prefers-reduced-motion" in css, "insert point motion should respect reduced motion")


def test_view_switch_dissolves_but_opening_does_not(app):
    app.fresh()
    opened = app.js(ARRIVING)
    check(not opened, f"opening a document should not fade the page in: {opened}")
    app.js("flowShow(false)")
    seen = app.js(ARRIVING)
    check(seen and float(seen[0][0]) < 0.5 and 150 <= seen[0][1] <= 320, f"Preview should dissolve in after the switch: {seen}")
    check(not any(item[2] for item in seen), f"only the ink should dissolve, the paper never flashes the desk through: {seen}")
    time.sleep(0.6)
    app.js("flowShow(true)")
    seen = app.js(ARRIVING)
    check(seen and float(seen[0][0]) < 0.5, f"Write should dissolve in after the switch: {seen}")
    time.sleep(0.6)
    check(not app.js(ARRIVING), "the dissolve should finish and leave nothing running")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_designer_title_wraps_like_the_cover(app):
    app.fresh()
    app.js("openCoverFree('classic')")
    app.wait("CV.mode === 'page' && document.querySelectorAll('.cover-layer .cvb-text').length > 2", 15, "the cover designer")
    time.sleep(0.8)
    lines = app.js("""(() => {
      const box = [...document.querySelectorAll('.cover-layer .cvb-text')].find((el) => el.textContent.includes('Steam Power'));
      const walker = document.createTreeWalker(box, NodeFilter.SHOW_TEXT);
      const rows = [];
      let node;
      while ((node = walker.nextNode())) {
        const range = document.createRange();
        range.selectNodeContents(node);
        for (const r of range.getClientRects()) {
          const row = rows.find((x) => Math.abs(x.top - r.top) < 4);
          if (row) row.width += r.width;
          else rows.push({ top: r.top, width: r.width });
        }
      }
      return rows.map((x) => Math.round(x.width));
    })()""")
    check(len(lines) == 2 and min(lines) / max(lines) > 0.75, f"the title should break into two even lines: {lines}")
    app.js("cvExitPage()")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_designer_shows_the_whole_cover_clear_of_its_tools(app):
    app.fresh()
    before = app.js("[S.zoom, S.scale]")
    app.js("openCoverFree()")
    app.wait("CV.mode === 'page' && !!CV.page && !!document.querySelector('.cover-tools')", 15, "the cover designer")
    time.sleep(1.4)
    room = app.js("""(() => {
      const page = document.querySelector('#pages').children[0].getBoundingClientRect();
      const panel = document.querySelector('#panel').getBoundingClientRect();
      const rail = document.querySelector('.cover-tools').getBoundingClientRect();
      return { left: Math.round(page.left - rail.right), right: Math.round(panel.left - page.right), top: Math.round(page.top), bottom: Math.round(innerHeight - page.bottom) };
    })()""")
    check(room["left"] >= 0 and room["right"] >= 0 and room["top"] > 0 and room["bottom"] > 0, f"the whole cover should show beside the designer tools, not under them: {room}")
    app.js("cvExitPage()")
    time.sleep(1)
    after = app.js("[S.zoom, S.scale]")
    check(after == before, f"leaving the designer should bring back the zoom you had: {before} -> {after}")
    check(app.js("FLOW.on"), "leaving the designer should return to Write")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


TITLES = {
    "two lines": "Steam Power and the Growth of British Industrial Cities",
    "three lines": "Steam Power, Factory Labour and the Uneven Growth of British Industrial Cities, 1760 to 1850",
    "very long": "Steam Power, Factory Labour, Canal Building and the Uneven Growth of British Industrial Cities Between 1760 and 1850: Manchester, Leeds and Birmingham",
    "italic": "The Presentation of Guilt in *Macbeth* and Its Consequences for the Tragic Hero",
    "math": "Estimating $\\pi$ with Buffon's Needle: How Many Throws Make a Reliable Estimate of the Constant",
}

QUESTION = "To what extent was steam power, rather than access to canals and cheap coal, responsible for the growth of Manchester between 1760 and 1850?"

DESIGNER_STACK = """(() => {
  const rows = (el) => {
    const out = [];
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      if (node.parentElement.closest('.chip')) continue;
      for (let i = 0; i < node.length; i += 1) {
        if (!node.data[i].trim()) continue;
        const range = document.createRange();
        range.setStart(node, i);
        range.setEnd(node, i + 1);
        const r = range.getBoundingClientRect();
        if (!r.width && !r.height) continue;
        let row = out.find((x) => Math.abs(x.top - r.top) < r.height / 2);
        if (!row) out.push((row = { top: r.top, bottom: r.bottom, text: '' }));
        row.text += node.data.slice(i, i + 1);
        row.bottom = Math.max(row.bottom, r.bottom);
      }
    }
    return out.sort((a, b) => a.top - b.top);
  };
  const texts = [...document.querySelectorAll('.cover-layer .cvb-text')];
  const title = texts.find((el) => el.classList.contains('cvb-title'));
  const label = texts.find((el) => /research question/i.test(el.textContent));
  const question = texts.find((el) => el.textContent.includes('responsible for the growth'));
  const foot = texts.find((el) => el.textContent.includes('Word count'));
  const line = document.querySelector('.cover-layer .cvb-line').getBoundingClientRect();
  const page = document.querySelector('.cover-layer').getBoundingClientRect();
  const lines = rows(title);
  return {
    lines: lines.map((row) => row.text.replace(/[^A-Za-z0-9]/g, '')),
    ask: rows(question).map((row) => row.text.replace(/[^A-Za-z0-9]/g, '')),
    chips: title.querySelectorAll('.chip.math').length,
    raw: title.textContent.includes('$'),
    title: lines[lines.length - 1].bottom,
    rule: line.top,
    label: label ? [label.getBoundingClientRect().top, label.getBoundingClientRect().bottom] : null,
    question: question.getBoundingClientRect().top,
    foot: foot.getBoundingClientRect().bottom,
    page: [page.top, page.bottom, page.height],
    ruleY: CV.boxes.find((box) => box.kind === 'line').p.y,
  };
})()"""


def head_of(source):
    keep = ("title", "subject", "question", "author", "candidate", "school", "supervisor", "session", "course", "date", "cover-style", "cover-box", "cover-line", "font")
    return [line for line in source.split("\n---")[0].splitlines() if line.split(":")[0].strip().lower() in keep] + ["contents: no"]


def grouped(spans):
    rows = []
    for span in sorted(spans, key=lambda item: (item["bbox"][1], item["bbox"][0])):
        row = next((row for row in rows if abs(row[0] - span["bbox"][1]) < span["size"] / 2), None)
        if row:
            row[1].append(span)
        else:
            rows.append((span["bbox"][1], [span]))
    return [(top, "".join(span["text"] for span in sorted(items, key=lambda item: item["bbox"][0]))) for top, items in sorted(rows, key=lambda row: row[0])]


def printed_stack(pdf):
    import pymupdf

    with pymupdf.open(pdf) as doc:
        page = doc[0]
        spans = [span for block in page.get_text("dict")["blocks"] for row in block.get("lines", []) for span in row["spans"] if span["text"].strip()]
        title = [span for span in spans if abs(span["size"] - 22) < 0.6]
        first = next(span for span in spans if "To what extent" in span["text"])
        same = [span for span in spans if abs(span["size"] - first["size"]) < 0.3 and span["bbox"][1] >= first["bbox"][1] - 1]
        ask = []
        for row in grouped(same):
            if ask and row[0] - ask[-1][0] > 2 * first["size"]:
                break
            ask.append(row)
        label = [span for span in spans if abs(span["size"] - 9) < 0.6 and span["bbox"][1] > page.rect.height * 0.3]
        question = [span for span in spans if "responsible" in span["text"] or "To what extent" in span["text"]]
        foot = max(span["bbox"][3] for span in spans if abs(span["size"] - 11) < 0.6)
        rules = [item["rect"] for item in page.get_drawings() if 0.15 * page.rect.width < item["rect"].width < 0.45 * page.rect.width and item["rect"].height < 3]
        return {
            "lines": [re.sub(r"[^A-Za-z0-9]", "", text) for top, text in grouped(title)],
            "ask": [re.sub(r"[^A-Za-z0-9]", "", text) for top, text in ask],
            "title": max(span["bbox"][3] for span in title),
            "rule": min(rect.y0 for rect in rules) if rules else None,
            "label": [min(span["bbox"][1] for span in label), max(span["bbox"][3] for span in label)] if label else None,
            "question": min(span["bbox"][1] for span in question),
            "foot": foot,
            "height": page.rect.height,
        }


def stacked(where, seen):
    check(seen["rule"] is not None and seen["rule"] > seen["title"] + 2, f"{where}: the rule should sit below the whole title: {seen}")
    check(seen["label"] and seen["label"][0] > seen["rule"] and seen["question"] >= seen["label"][1] - 1, f"{where}: the label and question should follow the rule: {seen}")


def test_classic_cover_clears_any_title(app):
    import tempfile
    from concurrent.futures import ThreadPoolExecutor

    from e2e import front_build

    folder = Path(tempfile.mkdtemp(prefix="eb-cover-titles-"))
    sources = {}
    designer = {}
    for name, title in TITLES.items():
        app.fresh()
        app.js(f"setHeader('title', {title!r})")
        app.js(f"setHeader('question', {QUESTION!r})")
        app.settled()
        app.js("openCoverFree('classic')")
        app.wait("CV.mode === 'page' && document.querySelectorAll('.cover-layer .cvb-text').length > 3", 15, "the cover designer")
        time.sleep(0.8)
        seen = app.js(DESIGNER_STACK)
        designer[name] = seen
        stacked(f"designer, {name}", seen)
        if name == "two lines":
            check(seen["ruleY"] == "46", f"a two line title should keep the classic look: rule at {seen['ruleY']}%")
        if name == "math":
            check(seen["chips"] == 1 and not seen["raw"], f"the designer title should show maths, not its source: {seen}")
        sources[name] = app.js("S.source")
        app.js("cvExitPage()")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
    with ThreadPoolExecutor(3) as pool:
        built = dict(zip(sources, pool.map(lambda name: front_build(folder, name.replace(" ", "-"), head_of(sources[name]), ["# One", "", "Text."]), sources)))
    for name, pdf in built.items():
        seen = printed_stack(pdf)
        stacked(f"printed, {name}", seen)
        check(seen["lines"] == designer[name]["lines"], f"{name}: the designer and the page should break the title alike: {designer[name]['lines']} vs {seen['lines']}")
        check(seen["ask"] == designer[name]["ask"], f"{name}: the designer and the page should break the question alike: {designer[name]['ask']} vs {seen['ask']}")


def test_designer_title_follows_a_font_that_loads_late(app):
    app.fresh()
    app.js(f"setHeader('title', {TITLES['three lines']!r})")
    app.settled()
    app.js("openCoverFree('classic')")
    app.wait("CV.mode === 'page' && document.querySelectorAll('.cover-layer .cvb-text').length > 3", 15, "the cover designer")
    time.sleep(0.8)
    app.js("CV.sel = CV.boxes.findIndex((box) => box.kind === 'text' && box.text.includes('{title}')); cvSet('font', 'Caveat')")
    app.wait("document.fonts.status === 'loaded' && document.fonts.check('22px Caveat')", 15, "the late font")
    time.sleep(0.6)
    stale = app.js(DESIGNER_STACK)["lines"]
    app.js("cvDrawPage()")
    time.sleep(0.3)
    fresh = app.js(DESIGNER_STACK)["lines"]
    check(stale == fresh, f"the title should break again once its font loads: {stale} vs {fresh}")
    app.js("cvExitPage()")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_classic_foot_fits_every_field(app):
    import tempfile

    from e2e import front_build

    app.fresh()
    for key, value in (("author", "Jane Example"), ("candidate", "000000"), ("school", "Example International School"), ("supervisor", "A. Teacher"), ("session", "May 2027"), ("course", "History HL"), ("date", "1 March 2027")):
        app.js(f"setHeader({key!r}, {value!r})")
    app.settled()
    app.js("openCoverFree('classic')")
    app.wait("CV.mode === 'page' && document.querySelectorAll('.cover-layer .cvb-text').length > 3", 15, "the cover designer")
    time.sleep(0.8)
    seen = app.js(DESIGNER_STACK)
    margin = seen["page"][2] * (25 * 72 / 25.4) / 841.89
    check(seen["foot"] <= seen["page"][1] - margin + 1, f"the foot should stay on the page in the designer: {seen}")
    source = app.js("S.source")
    app.js("cvExitPage()")
    folder = Path(tempfile.mkdtemp(prefix="eb-cover-foot-"))
    printed = printed_stack(front_build(folder, "foot", head_of(source), ["# One", "", "Text."]))
    check(printed["foot"] <= printed["height"] - 25 * 72 / 25.4 + 4, f"the printed foot should stay inside the page: {printed}")
    app.fresh()
    app.js("openCoverFree('classic')")
    app.wait("CV.mode === 'page' && document.querySelectorAll('.cover-layer .cvb-text').length > 3", 15, "the cover designer")
    foot = app.js("CV.boxes.find((box) => box.text.includes('{words}')).p.y")
    check(foot == "85", f"a short foot should keep the classic look at 85%: {foot}")
    app.js("cvExitPage()")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_cover_lines_drop_only_the_repeated_session(app):
    app.fresh()
    app.js("setHeader('session', 'May 2027')")
    app.js("setHeaderLines('cover-line', ['May 2027 session', 'Weekly reading session'])")
    app.settled()
    foot = app.js("cvKeepContent([cvTextBox('{author}', { x: '20', y: '74', w: '60', size: '12', line: '1.6' })]).map((box) => box.text).join('|')")
    check("Weekly reading session" in foot, f"a cover line that only ends in 'session' should stay: {foot}")
    check("May 2027 session" not in foot and "{session}" in foot, f"the session should show once: {foot}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_designer_keeps_your_zoom_when_reopened(app):
    app.fresh()
    app.js("flowShow(false)")
    app.wait("!FLOW.on && document.querySelectorAll('#pages > .page img').length > 1", 15, "the pages view")
    app.js("setZoom(1.2)")
    time.sleep(0.8)
    app.js("openCoverFree()")
    app.wait("CV.mode === 'page' && !!document.querySelector('.cover-tools')", 15, "the cover designer")
    time.sleep(0.8)
    app.js("cvEnterPage()")
    time.sleep(0.8)
    app.js("cvExitPage()")
    time.sleep(0.8)
    check(app.js("S.zoom") == 1.2, f"opening the cover again should still bring back your zoom: {app.js('S.zoom')}")
    app.js("flowShow(true)")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_leaving_the_designer_never_flashes_the_fitted_zoom(app):
    app.fresh()
    app.js("setZoom(1.2)")
    time.sleep(1)
    app.js("openCoverFree()")
    app.wait("CV.mode === 'page' && !!document.querySelector('.cover-tools')", 15, "the cover designer")
    time.sleep(1.2)
    check(app.js("S.zoom") == "page", "the designer should fit the whole cover")
    app.js("""window.__frames = []; requestAnimationFrame(function tick() {
      __frames.push(getComputedStyle(FLOW.zoomer).transform);
      if (__frames.length < 12) requestAnimationFrame(tick);
    }); cvExitPage()""")
    time.sleep(1.2)
    frames = app.js("__frames")
    want = app.js("`matrix(${flowZoom()}, 0, 0, ${flowZoom()}, 0, 0)`")
    check(app.js("FLOW.on") and app.js("S.zoom") == 1.2, "leaving the designer should return to Write at your zoom")
    check(frames and all(frame == want for frame in frames), f"Write should come back at your zoom from the first frame: {frames}")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_page_navigator_clears_the_page_after_scrolling(app):
    app.fresh()
    app.js("flowShow(false)")
    app.wait("!FLOW.on && document.querySelectorAll('#pages > .page img').length > 1", 15, "the pages view")
    time.sleep(0.8)
    app.js("window.__ended = 0; document.querySelector('#scroll').addEventListener('scrollend', () => { window.__ended = performance.now(); }, { once: true }); document.querySelector('#scroll').scrollTop += 500")
    app.wait("document.querySelector('#pageNav') && document.querySelector('#pageNav').classList.contains('on') && window.__ended > 0", 5, "the page navigator")
    time.sleep(0.9)
    check(not app.js("document.querySelector('#pageNav').classList.contains('on')"), "the page navigator should tuck away soon after scrolling stops")
    app.js("flowShow(true)")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


def test_pager_draws_no_focus_rings_of_its_own():
    css = (STUDIO / "pager.css").read_text(encoding="utf-8")
    bad = [selector.strip() for selector, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css) if ":focus-visible" in selector and ("--b-line" in body or "outline" in body or "box-shadow" in body)]
    check(not bad, f"page arrows and the page navigator should not draw focus rings: {bad}")


def test_page_navigator_stays_while_it_has_focus(app):
    app.fresh()
    app.js("flowShow(false)")
    app.wait("!FLOW.on && document.querySelectorAll('#pages > .page img').length > 1", 15, "the pages view")
    time.sleep(0.8)
    app.js("pageNavShow(0); document.querySelector('#pageNav .pg-step.next').focus()")
    time.sleep(2.4)
    check(app.js("document.querySelector('#pageNav').classList.contains('on')"), "the page navigator should not vanish from under the keyboard")
    app.js("document.activeElement.blur()")
    time.sleep(2.4)
    check(not app.js("document.querySelector('#pageNav').classList.contains('on')"), "the page navigator should tuck away once focus leaves")
    app.js("flowShow(true)")
    check(app.errors() == "[]", f"page errors: {app.errors()}")


STATIC = [test_cover_text_wraps_alike_in_designer_and_pdf, test_reduced_motion_outranks_every_state, test_classic_layout_title_matches_the_classic_cover, test_insert_points_and_grips_never_snap, test_pager_draws_no_focus_rings_of_its_own]
LIVE = [test_view_switch_dissolves_but_opening_does_not, test_designer_title_wraps_like_the_cover, test_designer_shows_the_whole_cover_clear_of_its_tools, test_page_navigator_stays_while_it_has_focus, test_classic_cover_clears_any_title, test_designer_title_follows_a_font_that_loads_late, test_classic_foot_fits_every_field, test_cover_lines_drop_only_the_repeated_session, test_designer_keeps_your_zoom_when_reopened, test_leaving_the_designer_never_flashes_the_fitted_zoom, test_page_navigator_clears_the_page_after_scrolling]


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

import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import ROOT, App, check

KEYS = {"'": (222, "Quote", 0), ".": (190, "Period", 0), ",": (188, "Comma", 0), " ": (32, "Space", 0)}

LONG_WORDS = 6000

BLOCK_DRIFT = """(() => {
  const base = FLOW.sheet.getBoundingClientRect().top;
  const zoom = flowSeenZoom();
  const blocks = [];
  let k = 0;
  FLOW.editor.state.doc.forEach((node, offset) => {
    if (!flowNodeLines(node).length) return;
    const rects = FLOW.lastRects ? FLOW.lastRects[k] || [] : [];
    k += 1;
    const dom = FLOW.editor.view.nodeDOM(offset);
    if (!dom || dom.nodeType !== 1 || !rects.length) return;
    blocks.push({ text: node.textContent.slice(0, 40), page: rects[0].page, pdf: flowPageTop(rects[0].page) + rects[0].y0 * FLOW_L * flowPageK(rects[0].page), top: (dom.getBoundingClientRect().top - base) / zoom, lh: parseFloat(getComputedStyle(dom).lineHeight) || 16, split: rects.length > 1, fb: dom.classList.contains('fb') });
  });
  const start = {};
  blocks.forEach((item) => {
    if (!(item.page in start)) start[item.page] = Math.abs(item.top - item.pdf) <= 3;
  });
  const off = [];
  for (let i = 0; i + 1 < blocks.length; i += 1) {
    const a = blocks[i];
    const b = blocks[i + 1];
    if (a.page !== b.page || a.split || a.fb || b.fb || !start[a.page] || Math.abs(a.top - a.pdf) > a.lh) continue;
    const delta = (b.top - a.top) - (b.pdf - a.pdf);
    if (Math.abs(delta) > a.lh * 0.5) off.push([a.text, Math.round(delta)]);
  }
  return off;
})()"""

LINE_ENDS = """(() => {
  const out = [];
  FLOW.editor.state.doc.descendants((node, pos) => {
    if (node.type.name === 'heading' || node.type.name === 'figureBlock') return false;
    if (node.type.name !== 'paragraph') return true;
    const dom = FLOW.editor.view.nodeDOM(pos);
    if (!dom) return false;
    const walker = document.createTreeWalker(dom, NodeFilter.SHOW_TEXT);
    const range = document.createRange();
    let text;
    let line = null;
    while ((text = walker.nextNode())) {
      if (text.parentElement.closest('[contenteditable=false]') && !text.parentElement.closest('.fchip')) continue;
      for (let i = 0; i < text.length; i += 1) {
        range.setStart(text, i);
        range.setEnd(text, i + 1);
        const rect = range.getClientRects()[0];
        if (!rect || !rect.height) continue;
        if (!line || rect.top > line.top + rect.height * 0.6) {
          line = { top: rect.top, text: '' };
          out.push(line);
        }
        line.text += text.data[i];
      }
    }
    return false;
  });
  return out.map((item) => item.text);
})()"""

OVERLAPS = """(() => {
  const out = [];
  let last = null;
  FLOW.editor.state.doc.forEach((node, offset) => {
    const dom = FLOW.editor.view.nodeDOM(offset);
    if (!dom || dom.nodeType !== 1 || dom.classList.contains('fb')) return;
    const box = dom.getBoundingClientRect();
    if (!box.height) return;
    if (last && box.top < last.bottom - 1) out.push([last.text, node.textContent.slice(0, 30), Math.round(last.bottom - box.top)]);
    last = { bottom: box.bottom, text: node.textContent.slice(0, 30) };
  });
  return out;
})()"""

TAIL = re.compile(r"\w+")


def tail(text):
    words = TAIL.findall(re.sub(r"[\u2018\u2019\u201c\u201d\ufffd'\u00ad]", "", text))
    return " ".join(words[-2:])


def key(app, char):
    vk, code, mods = KEYS.get(char, (ord(char.upper()) if char.isalpha() else 0, ("Key" + char.upper()) if char.isalpha() else "", 0))
    base = {"key": char, "code": code, "modifiers": mods, "windowsVirtualKeyCode": vk, "nativeVirtualKeyCode": vk}
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyDown", text=char))
    app.browser.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))


def type_text(app, text, gap=0.09):
    for char in text:
        key(app, char)
        time.sleep(gap)


def lengthen(essay, words):
    source = essay.read_text(encoding="utf-8")
    head, body = source.split("\n---\n", 1)
    paras = [p for p in body.split("\n\n") if p and p[0].isalpha() and len(p.split()) > 30]
    extra = []
    count = 0
    i = 0
    while count < words:
        if i % 6 == 0:
            extra.append(f"# Added section {i // 6 + 1}")
        extra.append(paras[i % len(paras)])
        count += len(paras[i % len(paras)].split())
        i += 1
    essay.write_text(head + "\n---\n" + body.rstrip() + "\n\n" + "\n\n".join(extra) + "\n", encoding="utf-8")


def trace(app, run):
    browser = app.browser
    browser.send("Tracing.start", {"categories": "devtools.timeline,disabled-by-default-devtools.timeline", "transferMode": "ReportEvents"})
    run()
    browser.socket.send(json.dumps({"id": 991001, "method": "Tracing.end", "sessionId": browser.target}))
    events = []
    while True:
        message = json.loads(browser.socket.recv(timeout=60))
        if message.get("method") == "Tracing.dataCollected":
            events.extend(message["params"]["value"])
        elif message.get("method") == "Tracing.tracingComplete":
            return events


def pump(app, seconds, rule):
    browser = app.browser
    end = time.time() + seconds
    seen = []
    while time.time() < end:
        try:
            message = json.loads(browser.socket.recv(timeout=0.2))
        except Exception:
            continue
        method = message.get("method")
        if method == "Fetch.requestPaused":
            ident = message["params"]["requestId"]
            seen.append(message["params"]["request"]["url"])
            command = rule(message["params"]["request"]["url"], ident)
            if command:
                browser.socket.send(json.dumps({"id": 992000 + len(seen), "sessionId": browser.target, **command}))
        elif method == "Page.javascriptDialogOpening":
            seen.append("dialog:" + message["params"].get("type", ""))
            browser.socket.send(json.dumps({"id": 993000 + len(seen), "method": "Page.handleJavaScriptDialog", "params": {"accept": True}, "sessionId": browser.target}))
    return seen


def open_long(app):
    app.fresh()
    lengthen(app.essay, LONG_WORDS)
    app.js(f"openPath({json.dumps(str(app.essay))})")
    app.wait("FLOW.on && !!FLOW.editor && FLOW.editor.state.doc.textContent.split(/\\s+/).length > 5000", 60, "the long essay to open")
    app.settled(120)
    app.caret_to_paragraph("Early mechanised")
    time.sleep(0.5)


def keydown_spans(events):
    main = max({e.get("tid") for e in events if e.get("name") == "EventDispatch"}, key=lambda tid: sum(1 for e in events if e.get("tid") == tid))
    tasks = sorted((e for e in events if e.get("tid") == main and e.get("ph") == "X" and e.get("name") == "RunTask"), key=lambda e: e["ts"])
    downs = sorted(e["ts"] for e in events if e.get("tid") == main and e.get("name") == "EventDispatch" and e.get("args", {}).get("data", {}).get("type") == "keydown")
    work = []
    for i, start in enumerate(downs):
        stop = downs[i + 1] if i + 1 < len(downs) else start + 80000
        work.append(sum(t.get("dur", 0) for t in tasks if start - 500 <= t["ts"] < min(stop, start + 40000)) / 1000)
    return main, work


def test_typing_work_stays_near_the_edit(app):
    open_long(app)
    events = trace(app, lambda: type_text(app, " Steam engines let mills move to the towns."))
    main, _ = keydown_spans(events)
    styled = sorted(e.get("args", {}).get("elementCount", 0) or 0 for e in events if e.get("tid") == main and e.get("name") == "UpdateLayoutTree" and e.get("ph") == "X")
    p90 = styled[int(len(styled) * 0.9)] if styled else 0
    check(p90 < 100, f"typing restyles {p90} elements per frame (p90); one key should only restyle what changed")
    reach = app.js("""(() => {
      const at = FLOW.editor.state.selection.from;
      FLOW.spillRange = { from: at, to: at };
      flowSpill(FLOW.spillRange);
      return FLOW.spillDone;
    })()""")
    check(reach <= 12, f"one keystroke re-measured {reach} blocks; it should stop a few blocks after the edit")


def test_typing_main_thread_fits_a_frame(app):
    open_long(app)
    type_text(app, " Warm up.")
    time.sleep(1)
    events = trace(app, lambda: type_text(app, " Steam engines let mills move to the towns where workers lived."))
    _, work = keydown_spans(events)
    work = sorted(work)
    p90 = work[int(len(work) * 0.9)]
    check(p90 < 16, f"main-thread work per key at {LONG_WORDS} words is {p90:.1f} ms (p90); it must fit one 16 ms frame")


def test_typing_runs_no_think_or_home_work(app):
    app.fresh()
    app.js("""(() => {
      window.__calls = {};
      Object.getOwnPropertyNames(window).filter((n) => /^(think|home|tk)[A-Z]/.test(n) && typeof window[n] === 'function' && n !== 'thinkOn').forEach((n) => {
        const f = window[n];
        window[n] = function () { __calls[n] = (__calls[n] || 0) + 1; return f.apply(this, arguments); };
      });
      return 1;
    })()""")
    app.caret_to_paragraph("Early mechanised")
    time.sleep(0.5)
    app.js("__calls = {}; 0")
    type_text(app, " Steam engines let mills move to the towns.", 0.06)
    time.sleep(0.4)
    calls = app.js("__calls")
    busy = {name: count for name, count in calls.items() if name != "thinkFitTitle" and not name.startswith("homeStore") and not name.startswith("homeKeep") and not name.startswith("homeOnce")}
    check(not busy, f"Think or Home code ran while typing in Write: {busy}")
    check(calls.get("thinkFitTitle", 0) <= 4, f"the title was refitted {calls.get('thinkFitTitle')} times for one sentence; it should only refit when the status changes")


def test_status_text_change_does_not_restyle_the_page(app):
    app.fresh()
    cost = app.js("""(() => {
      const s = document.querySelector('#status');
      document.body.offsetHeight;
      let worst = 0;
      for (let i = 0; i < 6; i += 1) {
        s.textContent = i % 2 ? 'Saving' : 'Saved';
        const t = performance.now();
        document.body.offsetHeight;
        worst = Math.max(worst, performance.now() - t);
      }
      return worst;
    })()""")
    events = trace(app, lambda: app.js("document.querySelector('#status').textContent = 'Saving'; document.body.offsetHeight; document.querySelector('#status').textContent = 'Saved'; document.body.offsetHeight; 0"))
    styled = [e.get("args", {}).get("elementCount", 0) or 0 for e in events if e.get("name") == "UpdateLayoutTree" and e.get("ph") == "X"]
    check(max(styled or [0]) < 200, f"changing the status text restyled {max(styled or [0])} elements; a :has() or :not(:has()) rule is invalidating the whole page (worst {cost:.1f} ms)")


def copy_example(app):
    target = app.essays / "Example"
    target.mkdir(exist_ok=True)
    shutil.copy(ROOT / "examples" / "Example Essay.txt", target / "Example Essay.txt")
    for extra in ("images", "data", "code"):
        if (ROOT / "examples" / extra).exists():
            shutil.copytree(ROOT / "examples" / extra, target / extra, dirs_exist_ok=True)
    return target / "Example Essay.txt"


def pdf_tails(essay):
    import pymupdf

    out = essay.with_suffix(".check.pdf")
    subprocess.run([sys.executable, str(ROOT / "engine" / "build.py"), str(essay), str(out)], capture_output=True, timeout=600)
    tails = set()
    with pymupdf.open(out) as doc:
        for page in doc:
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    text = "".join(span["text"] for span in line["spans"])
                    if text.strip():
                        tails.add(tail(text))
    out.unlink(missing_ok=True)
    return tails


def line_mismatches(app, essay):
    tails = pdf_tails(essay)
    app.js(f"openPath({json.dumps(str(essay))})")
    app.wait(f"S.path && S.path.endsWith({json.dumps(essay.name)}) && FLOW.on && !!FLOW.editor", 90, f"{essay.name} to open")
    app.settled(240)
    time.sleep(0.8)
    lines = [line for line in app.js(LINE_ENDS) if tail(line)]
    return [line for line in lines if tail(line) not in tails], len(lines)


def test_write_lines_end_where_the_pdf_lines_end(app):
    app.fresh()
    for width, height, scale in ((1707, 1000, 1), (1440, 900, 1.25)):
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": width, "height": height, "deviceScaleFactor": scale, "mobile": False})
        bad, total = line_mismatches(app, app.essay)
        check(total > 40 and not bad, f"at {width}x{height}@{scale}, {len(bad)} of {total} Write lines end differently from the PDF: {bad[:4]}")
        drift = app.js(BLOCK_DRIFT)
        check(not drift, f"at {width}x{height}@{scale}, blocks sit off their PDF place: {drift[:4]}")


def test_hyphenated_documents_hyphenate_in_write_too(app):
    app.fresh()
    source = app.essay.read_text(encoding="utf-8")
    app.essay.write_text(source.replace("\n---\n", "\nhyphenation: yes\n---\n", 1), encoding="utf-8")
    bad, total = line_mismatches(app, app.essay)
    check(app.js("document.querySelectorAll('.flow-doc .shy').length") > 20, "hyphenation points are not marked in Write")
    check(len(bad) <= total * 0.05, f"{len(bad)} of {total} hyphenated Write lines end differently from the PDF: {bad[:4]}")


def test_spacing_blocks_match_the_pdf(app):
    app.fresh()
    essay = copy_example(app)
    app.js(f"openPath({json.dumps(str(essay))})")
    app.wait(f"S.path && S.path.endsWith({json.dumps(essay.name)}) && FLOW.on && !!FLOW.editor", 90, "the example to open")
    app.settled(240)
    drift = app.js(BLOCK_DRIFT)
    check(not drift, f"equations, notes or headings shift the text away from the PDF: {drift[:5]}")
    starts = app.js("""(() => { const out = []; const base = FLOW.sheet.getBoundingClientRect().top; const zoom = flowSeenZoom(); let k = 0; const seen = new Set();
      FLOW.editor.state.doc.forEach((node, offset) => { if (!flowNodeLines(node).length) return; const rects = FLOW.lastRects[k] || []; k += 1; const dom = FLOW.editor.view.nodeDOM(offset);
        if (!dom || !rects.length || seen.has(rects[0].page)) return; seen.add(rects[0].page);
        out.push([rects[0].page, Math.round(((dom.getBoundingClientRect().top - base) / zoom - flowPageTop(rects[0].page) - rects[0].y0 * FLOW_L * flowPageK(rects[0].page)) * 10) / 10]); });
      return out.filter((item) => Math.abs(item[1]) > 3); })()""")
    check(not starts, f"pages start in the wrong place (page, px): {starts}")
    app.caret_to_paragraph("The logistic map")
    type_text(app, " These extra words make this paragraph wrap onto at least one more line than before.", 0.02)
    time.sleep(0.6)
    overlaps = app.js(OVERLAPS)
    check(not overlaps, f"typed text pushed into the block below: {overlaps[:3]}")


WRAPPED = """

::: figure
src: images/bifurcation.png
caption: Beside on the {side}
wrap: {side}
width: 40%
:::

{first}

{second}

### After the {side} picture

A closing line after the {side} picture.
"""

BESIDE = """(() => { const zoom = flowSeenZoom(); const base = FLOW.sheet.getBoundingClientRect().top; const out = []; let k = 0;
  FLOW.editor.state.doc.forEach((node, offset) => { if (!flowNodeLines(node).length) return; const rects = FLOW.lastRects[k] || []; k += 1; const dom = FLOW.editor.view.nodeDOM(offset); const text = node.textContent;
    const wraps = dom.classList && dom.classList.contains('wraps'); if (!wraps && !/^(First beside|Second beside|After the|A closing line)/.test(text)) return; const box = dom.getBoundingClientRect(); const crop = wraps && dom.querySelector('.fb-crop').getBoundingClientRect(); const doc = FLOW.editor.view.dom.getBoundingClientRect();
    out.push({ name: wraps ? `picture ${dom.classList.contains('wraps-left') ? 'left' : 'right'}` : text.slice(0, 24), off: rects.length ? Math.round((box.top - base) / zoom - flowPageTop(rects[0].page) - rects[0].y0 * FLOW_L) : null, share: crop ? Math.round(crop.width / doc.width * 100) : 0, edge: crop ? Math.round(dom.classList.contains('wraps-left') ? crop.left - doc.left : doc.right - crop.right) : 0, tall: crop ? Math.round(crop.height / zoom / FLOW_L - (rects[0].y1 - rects[0].y0)) : 0 }); });
  return out; })()"""


def test_text_flows_beside_a_wrapped_picture_like_the_pdf(app):
    app.fresh()
    essay = copy_example(app)
    words = "beside the picture the text keeps its own column and never shows twice on the page "
    first, second = f"First beside {words * 2}".strip() + ".", f"Second beside {words * 7}".strip() + "."
    added = "".join(WRAPPED.format(side=side, first=first, second=second) for side in ("right", "left"))
    source = essay.read_text(encoding="utf-8")
    cut = source.index("\n## ", source.index("\n---\n"))
    essay.write_text(source[:cut] + "\n\n## Beside" + added + source[cut:], encoding="utf-8")
    app.js(f"openPath({json.dumps(str(essay))})")
    app.wait(f"S.path && S.path.endsWith({json.dumps(essay.name)}) && FLOW.on && document.querySelectorAll('.fb.wraps .fb-crop').length >= 3", 90, "the wrapped pictures to show")
    app.settled(240)
    seen = app.js(BESIDE)
    check(len([item for item in seen if item["name"].startswith("picture")]) >= 3 and len(seen) >= 11, f"every block beside a picture should be found: {seen}")
    pictures = [item for item in seen if item["share"]]
    check(all(36 <= item["share"] <= 42 and abs(item["edge"]) <= 2 and 0 <= item["tall"] <= 6 for item in pictures), f"only the picture itself should be cut out, at its own side: {pictures}")
    off = [item for item in seen if item["off"] is None or abs(item["off"]) > 6]
    check(not off, f"blocks beside or after a picture sit away from the PDF: {off}")
    app.js("[...document.querySelectorAll('.view-opt')].find((b) => b.textContent.includes('Print view')).click(); 0")
    app.wait("!FLOW.on && document.querySelectorAll('.hit').length > 8", 30, "Print view")
    picked = app.js("""(() => S.ranges.filter((range) => range.kind === 'figure' && (S.regions[range.id] || []).some((span) => span.x0 !== undefined)).map((range) => {
      const hit = document.querySelector(`.hit[data-id="${range.id}"]`); hit.scrollIntoView({ block: 'center' }); const box = hit.getBoundingClientRect(); const page = hit.parentElement.getBoundingClientRect();
      const at = (x) => { const el = document.elementFromPoint(x, box.top + 40); const own = el && el.closest('.hit'); return own ? own.dataset.id : ''; };
      const side = box.left + box.width / 2 > page.left + page.width / 2 ? box.left - 60 : box.right + 60;
      return [at(box.left + box.width / 2) === String(range.id), at(side) !== '' && at(side) !== String(range.id)];
    }))()""")
    check(len(picked) >= 3 and all(item == [True, True] for item in picked), f"in Print view the picture and the text beside it are clicked separately: {picked}")
    app.js("[...document.querySelectorAll('.view-opt')].find((b) => b.textContent.includes('Edit')).click(); 0")
    app.wait("FLOW.on", 20, "Edit again")
    time.sleep(0.6)
    browser = app.browser
    try:
        browser.send("Emulation.setDeviceMetricsOverride", {"width": 390, "height": 844, "deviceScaleFactor": 2, "mobile": True})
        browser.send("Emulation.setTouchEmulationEnabled", {"enabled": True, "maxTouchPoints": 5})
        browser.go(app.url)
        app.wait("document.readyState === 'complete' && typeof flowLoad === 'function'", 20, "the app on a phone")
        app.js(f"openPath({json.dumps(str(essay))})")
        app.wait("typeof FLOW !== 'undefined' && !!FLOW.editor && document.documentElement.classList.contains('phone') && document.querySelectorAll('.fb.wraps .fb-crop').length >= 3", 90, "the wrapped pictures on a phone")
        phone = app.js("[...document.querySelectorAll('.fb.wraps')].map((el) => [getComputedStyle(el).float, el.querySelector('.fb-crop').getBoundingClientRect().right <= innerWidth + 1, el.querySelector('.fb-crop').getBoundingClientRect().width > innerWidth * 0.45])")
        check(all(item == ["none", True, True] for item in phone), f"on a phone the picture sits on its own line, readable and inside the screen: {phone}")
    finally:
        browser.send("Emulation.setTouchEmulationEnabled", {"enabled": False, "maxTouchPoints": 1})
        browser.send("Emulation.clearDeviceMetricsOverride")
        browser.go(app.url)


def test_note_definitions_take_no_room_in_write(app):
    app.fresh()
    source = app.essay.read_text(encoding="utf-8")
    first = re.search(r"\n\n([A-Z][^\n#|>!\[]{120,})\n\n", source.split("\n---\n", 1)[1])
    para = first.group(1)
    app.essay.write_text(source.replace(para, para + "[^side]\n\n[^side]: A note kept out of the running text.\n\n// A private remark", 1), encoding="utf-8")
    app.js(f"openPath({json.dumps(str(app.essay))})")
    app.wait("FLOW.on && !!FLOW.editor && !!document.querySelector('.fb[data-kind=notedef]')", 60, "the note definition to show")
    app.settled(240)
    heights = app.js("[...document.querySelectorAll('.flow-doc .fb:is([data-kind=notedef], [data-kind=raw])')].map((el) => [el.dataset.kind, el.getBoundingClientRect().height, el.querySelector('.fb-view').getBoundingClientRect().width > 20])")
    check(heights and all(h < 1 and shown for _, h, shown in heights), f"note and comment lines should take no room and show as a margin tag: {heights}")
    drift = app.js(BLOCK_DRIFT)
    check(not drift, f"text after a note definition drifts from the PDF: {drift[:4]}")


def test_unsaved_writing_survives_a_lost_connection(app):
    app.fresh()
    app.caret_to_paragraph("Early mechanised")
    browser = app.browser
    browser.send("Fetch.enable", {"patterns": [{"urlPattern": "*/api/save*"}, {"urlPattern": "*/api/render*"}]})
    refuse = lambda url, ident: {"method": "Fetch.failRequest", "params": {"requestId": ident, "errorReason": "ConnectionRefused"}}
    try:
        type_text(app, " Written while offline.", 0.03)
        pump(app, 3, refuse)
        state = app.js("[document.querySelector('#status').textContent, (document.querySelector('#statusPill') || {}).textContent || '', S.saveFailed]")
        check(state[0] == "Not saved" and state[1].startswith("Not saved") and state[2], f"a failed save must say Not saved, not {state}")
        kept = app.js("Object.keys(localStorage).filter((k) => k.startsWith('manicule.unsaved:')).some((k) => JSON.parse(localStorage.getItem(k)).source.includes('Written while offline'))")
        check(kept, "unsaved text must be kept on this device while saving fails")
        browser.socket.send(json.dumps({"id": 994001, "method": "Page.navigate", "params": {"url": "about:blank"}, "sessionId": browser.target}))
        seen = pump(app, 3, refuse)
        check("dialog:beforeunload" in seen, f"closing with unsaved text should ask first: {seen[-3:]}")
    finally:
        browser.send("Fetch.disable")
    check("Written while offline" not in app.essay.read_text(encoding="utf-8"), "the test should have kept the text off disk")
    browser.send("Page.navigate", {"url": app.url})
    app.wait("document.readyState === 'complete' && typeof openPath === 'function'", 20)
    app.js(f"openPath({json.dumps(str(app.essay))})")
    app.wait("FLOW.on && !!FLOW.editor && document.querySelector('#toast') && /Unsaved writing/.test(document.querySelector('#toast').textContent)", 20, "the offer to restore unsaved writing")
    app.js("[...document.querySelectorAll('#toast button')].find((x) => x.textContent === 'Restore').click(); 0")
    app.wait("S.source.includes('Written while offline') && FLOW.editor.state.doc.textContent.includes('Written while offline')", 10, "the restored text")
    app.settled(60)
    time.sleep(1.5)
    check("Written while offline" in app.essay.read_text(encoding="utf-8"), "restored text should be saved to the file")
    check(app.js("Object.keys(localStorage).filter((k) => k.startsWith('manicule.unsaved:')).length") == 0, "the device copy should be cleared once saved")


def test_opening_shows_the_text_before_pages_arrive(app):
    app.fresh()
    essay = copy_example(app)
    app.js("goHome(); 0")
    app.wait("document.documentElement.classList.contains('home')", 20)
    time.sleep(1)
    browser = app.browser
    browser.send("Fetch.enable", {"patterns": [{"urlPattern": "*/api/render*"}]})
    held = []
    hold = lambda url, ident: held.append(ident)
    try:
        app.js(f"window.__t0 = performance.now(); window.__shown = null; (function watch() {{ const mine = S.name === {json.dumps(essay.name)} && !document.documentElement.classList.contains('home'); if (mine && !document.documentElement.classList.contains('flow-holding') && FLOW.on && FLOW.editor && FLOW.editor.state.doc.textContent.length > 50) window.__shown = performance.now() - __t0; else requestAnimationFrame(watch); }})(); openPath({json.dumps(str(essay))}); 0")
        pump(app, 2.5, hold)
        shown = app.js("window.__shown")
        paper = app.js("getComputedStyle(FLOW.sheet).backgroundColor")
    finally:
        for ident in held:
            browser.send("Fetch.continueRequest", {"requestId": ident})
        browser.send("Fetch.disable")
    check(shown is not None and shown < 900, f"the text should show while pages are still drawing, but took {shown} ms")
    check(paper in ("rgb(255, 255, 255)", "#fff", "white"), f"text must sit on white paper before pages arrive, got {paper}")
    app.settled(240)
    check(app.errors() == "[]", f"page errors: {app.errors()}")


PASTE = """(async (text) => {
  const data = new DataTransfer();
  data.setData('text/plain', text);
  document.activeElement.blur();
  const lost = !FLOW.editor.view.hasFocus();
  document.body.dispatchEvent(new ClipboardEvent('paste', { clipboardData: data, bubbles: true, cancelable: true }));
  await new Promise((done) => setTimeout(done, 300));
  return { lost, source: S.source.split('---').pop().trim(), focus: FLOW.editor.view.hasFocus(), found: FLOW.find ? FLOW.find.input.value : null };
})(%s)"""


def test_a_paste_with_the_cursor_lost_lands_at_the_last_place(app):
    app.fresh()
    app.essay.write_text("title: Rivers\ncover: no\ncontents: no\n---\n\nFirst words here.\n\nLast words here.\n", encoding="utf-8")
    app.js(f"openPath({json.dumps(str(app.essay))}); 0")
    app.wait("FLOW.on && FLOW.editor && S.source.includes('Last words here')", 30, "the short page")
    app.settled(60)
    app.js("(() => { FLOW.editor.commands.setTextSelection(FLOW.editor.state.doc.content.size - 1); FLOW.editor.view.focus(); return 1; })()")
    app.js("flowFindOpen(false); 0")
    time.sleep(0.4)
    before = app.js("S.source.split('---').pop().trim()")
    found = app.js(PASTE % json.dumps("words here"))
    check(found["lost"] and found["found"] == "words here", f"with Find open the words belong in its box: {found}")
    check(found["source"] == before, f"with Find open a paste must not change the document: {found}")
    app.js("flowFindClose(); 0")
    time.sleep(0.4)
    app.js("(() => { FLOW.editor.commands.setTextSelection(FLOW.editor.state.doc.content.size - 1); return 1; })()")
    pasted = app.js(PASTE % json.dumps(" and more"))
    check(pasted["lost"] and pasted["source"] == before + " and more", f"a paste with the cursor lost should land at the last place: {pasted}")
    check(pasted["focus"], "the cursor should be back in the text after the paste")
    kept = pasted["source"]
    cut = app.js("(() => { S.sel = S.ranges[0] || null; document.activeElement.blur(); document.body.dispatchEvent(new ClipboardEvent('cut', { clipboardData: new DataTransfer(), bubbles: true, cancelable: true })); S.sel = null; return S.source.split('---').pop().trim(); })()")
    check(cut == kept, f"Ctrl+X with the cursor lost must not remove a paragraph: {cut!r}")


TESTS = [
    test_a_paste_with_the_cursor_lost_lands_at_the_last_place,
    test_typing_work_stays_near_the_edit,
    test_typing_main_thread_fits_a_frame,
    test_typing_runs_no_think_or_home_work,
    test_status_text_change_does_not_restyle_the_page,
    test_write_lines_end_where_the_pdf_lines_end,
    test_hyphenated_documents_hyphenate_in_write_too,
    test_spacing_blocks_match_the_pdf,
    test_text_flows_beside_a_wrapped_picture_like_the_pdf,
    test_note_definitions_take_no_room_in_write,
    test_unsaved_writing_survives_a_lost_connection,
    test_opening_shows_the_text_before_pages_arrive,
]


def main():
    words = sys.argv[1:]
    app = App()
    failed = 0
    ran = 0
    try:
        for test in TESTS:
            if words and not any(word in test.__name__ for word in words):
                continue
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
    print(f"{ran - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

import json
import sys
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from e2e import App, record_lines  # noqa: E402

import ebfile  # noqa: E402
import record  # noqa: E402

WORDS = ("verified", "verify", "prove", "proves", "proof of")


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def open_proof(app):
    app.js("closeProof(); modeSet('proof'); 0")
    app.wait("!!document.querySelector('#proof .pf-sheet') && !!document.querySelector('#proof .pf-share')", 15, "the Proof view")
    time.sleep(0.4)


def leave_proof(app):
    app.js("closeProof(); modeSet('write'); 0")
    time.sleep(0.6)


def written(app):
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" Mills could now follow the coal.")
    app.wait("!PR.dirty && !PR.idle", 15, "the typing to be sent")


def stamps_shown(app, stamps):
    app.js(
        "window.__api = window.__api || api; api = (p, b) => p === '/api/record' ? window.__api(p, b).then((d) => ({ ...d, stamps: "
        + json.dumps(stamps)
        + " })) : window.__api(p, b); 0"
    )
    try:
        open_proof(app)
        return app.js(
            "({ line: (document.querySelector('#proof .pf-stamp') || {}).textContent || '', tone: (document.querySelector('#proof .pf-stamp') || { className: '' }).className,"
            " facts: [...document.querySelectorAll('#proof .pf-stamp-fact')].map((n) => n.textContent), text: document.querySelector('#proof').innerText })"
        )
    finally:
        app.js("api = window.__api; 0")


def honest_words(text):
    low = text.lower()
    return [word for word in WORDS if word in low]


def test_new_document_raises_nothing(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    app.settled()
    opened = [event for event in record_lines(app) if event["kind"] == "open"][-1]
    shown = app.js("S.wordsOf === S.source ? S.words : null")
    check(opened["words"] == shown, f"the record must start from the same word count the page shows: {opened['words']} vs {shown}")
    open_proof(app)
    seen = app.js(
        "({ rows: document.querySelectorAll('#proof .pf-row').length, plot: !!document.querySelector('#proof .pf-plot'), ledger: document.querySelector('#proof .pf-ledger').textContent,"
        " warn: document.querySelectorAll('#proof .pf-stamp.fail, #proof .pf-stamp-fact, #proof .pf-broken').length, text: document.querySelector('#proof').innerText })"
    )
    check(seen["rows"] == 0 and not seen["plot"], f"a document that was only opened has no sessions and no chart: {seen}")
    check("record started" in seen["ledger"].lower() and "words so far" in seen["ledger"], f"a new record should say when it began and how long the text is: {seen['ledger']}")
    check(seen["warn"] == 0, f"nothing alarming on a new document: {seen}")
    check(not honest_words(seen["text"]), f"Proof must never claim to verify or prove: {honest_words(seen['text'])}")
    fresh = {"status": "verified", "stamps": 1, "bad": 0, "words": None, "time": None, "flags": [], "jumps": [], "grown": 0, "early": 0, "offset": 0, "first": 1, "last": 1, "by": ["DigiCert"], "pending": False, "offline": False, "off": False}
    shown = stamps_shown(app, fresh)
    check(shown["line"].startswith("Timestamped ") and not shown["facts"] and "fail" not in shown["tone"], f"an imported or new document shows a calm stamp line: {shown}")
    leave_proof(app)


def slow_reopen(app, routes, wait):
    opens = len([event for event in record_lines(app) if event["kind"] == "open"])
    slow = json.dumps(routes)
    app.js(f"window.__api = window.__api || api; api = (p, b) => {slow}.includes(p) ? sleep({wait}).then(() => window.__api(p, b)) : window.__api(p, b); 0")
    app.js(f"openPath({json.dumps(str(app.essay))}); 0")
    app.wait("typeof FLOW !== 'undefined' && !!FLOW.editor && FLOW.editor.state.doc.textContent.includes('Newcomen') && S.wordsOf !== S.source", 30, "the essay to reopen")
    return opens, time.time()


def session_after(app, opens):
    items = record_lines(app)
    at = [index for index, event in enumerate(items) if event["kind"] == "open"]
    return items[at[opens]:] if len(at) > opens else []


def test_slow_first_render_records_the_shown_count(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    app.settled()
    shown = app.js("S.wordsOf === S.source ? S.words : null")
    opens, began = slow_reopen(app, ["/api/render"], 30000)
    end = time.time() + 12
    while time.time() < end and not session_after(app, opens):
        time.sleep(0.2)
    took = time.time() - began
    session = session_after(app, opens)
    check(session and took < 8 and app.js("S.wordsOf !== S.source"), f"the record must start before a slow first render lands: {took:.1f}s")
    check(session[0]["words"] == shown, f"a slow first render must not change the count the record starts from: {session[0]['words']} vs {shown}")
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" Typed during the slow first render.")
    time.sleep(0.8)
    app.browser.go("about:blank")
    end = time.time() + 10
    while time.time() < end and not any(event["kind"] == "close" for event in session_after(app, opens)):
        time.sleep(0.2)
    session = session_after(app, opens)
    typed = "".join(op[2] for event in session for op in ((event.get("detail") or {}).get("ops") or []))
    check([event["kind"] for event in session][-1:] == ["close"], f"leaving during a slow first render must close the session: {[event['kind'] for event in session]}")
    check("Typed during the slow first render." in typed, f"typing during a slow first render must stay in the record: {session}")


def test_leaving_before_the_record_starts_keeps_the_session(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    app.settled()
    opens, began = slow_reopen(app, ["/api/render", "/api/words"], 30000)
    check(app.js("!PR.started"), "the record should still be waiting for a word count")
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" Typed before the record began.")
    time.sleep(0.8)
    app.browser.go("about:blank")
    end = time.time() + 10
    while time.time() < end and not any(event["kind"] == "close" for event in session_after(app, opens)):
        time.sleep(0.2)
    session = session_after(app, opens)
    kinds = [event["kind"] for event in session]
    typed = "".join(op[2] for event in session for op in ((event.get("detail") or {}).get("ops") or []))
    check(kinds[:1] == ["open"] and kinds[-1:] == ["close"], f"leaving before the record starts must still record the session: {kinds}")
    check("Typed before the record began." in typed, f"typing before the record starts must stay in the record: {session}")
    check(record.verify(app.essay.with_name(f"{app.essay.stem}.record.jsonl"))["ok"], "the record chain must stay whole")


def test_idle_leave_before_the_record_starts_adds_no_guess(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    app.settled()
    opens, began = slow_reopen(app, ["/api/render", "/api/words"], 30000)
    check(app.js("!PR.started"), "the record should still be waiting for a word count")
    app.browser.go("about:blank")
    time.sleep(2.5)
    check(session_after(app, opens) == [], f"an untouched document left before its count is known must not add a guessed count: {session_after(app, opens)}")


def test_stamp_states_are_facts(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    written(app)
    base = {"status": "partial", "stamps": 4, "bad": 0, "words": 0.62, "time": 0.7, "flags": ["late", "jump", "clock", "few"], "jumps": [{"words": 1200, "minutes": 4.0}], "grown": 900, "early": 300, "offset": 0, "first": 1, "last": 2, "by": ["DigiCert"], "pending": False, "offline": False, "off": False}
    shown = stamps_shown(app, base)
    check(shown["line"] == "Timestamps cover 62% of the writing", f"coverage is a plain fact: {shown}")
    check(shown["facts"] == ["1,200 words in 4 minutes", "300 words before the first timestamp", "Clock times and timestamps disagree"], f"flags are facts with numbers, and few is not shown: {shown['facts']}")
    check("fail" not in shown["tone"] and not honest_words(shown["text"]), f"partial cover is not an error and never says verified: {shown}")
    offline = dict(base, flags=[], words=1.0, pending=True, offline=True)
    shown = stamps_shown(app, offline)
    check(shown["line"] == "Timestamps cover 100% of the writing" and shown["facts"] == ["Newest part waits for internet"], f"the offline state should be clear: {shown}")
    waiting = dict(base, flags=[], grown=0, stamps=0, words=None, pending=True, offline=True)
    check(stamps_shown(app, waiting)["line"] == "Timestamps wait for internet", "nothing stamped and offline")
    failed = dict(base, status="failed", bad=1)
    shown = stamps_shown(app, failed)
    check(shown["line"] == "A timestamp does not check out" and "fail" in shown["tone"], f"a broken timestamp is the one red state: {shown}")
    off = dict(base, status="none", stamps=0, off=True, flags=[])
    check(stamps_shown(app, off)["line"] == "Timestamps off", "timestamps turned off")
    leave_proof(app)


def test_rows_and_chart_open_playback_there(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    written(app)
    open_proof(app)
    row = app.js("(() => { const r = document.querySelector('#proof .pf-row').getBoundingClientRect(); return [r.left + 60, r.top + r.height / 2]; })()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": row[0], "y": row[1]})
    time.sleep(0.4)
    lit = app.js("({ band: document.querySelectorAll('#proof .pf-band.on').length, row: document.querySelector('#proof .pf-row').matches(':hover') })")
    check(lit["band"] == 1 and lit["row"], f"hovering a session row should light its span on the chart: {lit}")
    start = app.js("PROOF.data.sessions[0].start")
    app.browser.click(*row)
    app.wait("!!PB.root && !!PB.axis", 10, "Playback from the row")
    time.sleep(0.2)
    at = app.js("PB.seek ? PB.seek.exact : PB.T")
    check(abs(at - max(start, app.js("PB.axis.start"))) < 2000, f"Playback should open at the session: {at} vs {start}")
    app.js("pbClose(); 0")
    time.sleep(0.6)
    spot = app.js("(() => { const svg = document.querySelector('#proof .pf-plot'); const r = svg.getBoundingClientRect(); return [r.left + r.width * 0.9, r.top + r.height / 2]; })()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 5, "y": 5})
    app.wait("!document.querySelector('#proof .pf-tip.on')", 5, "the chart tooltip to hide")
    time.sleep(0.4)
    app.js("window.__tip = []; (() => { const tip = document.querySelector('#proof .pf-tip'); new MutationObserver(() => { if (tip.classList.contains('on')) window.__tip.push([parseFloat(getComputedStyle(tip).opacity), parseFloat(getComputedStyle(tip).scale), tip.getAnimations().map((a) => a.transitionProperty)]); }).observe(tip, { attributes: true, attributeFilter: ['class'] }); })(); 0")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0], "y": spot[1]})
    app.wait("window.__tip.length > 0", 5, "the chart tooltip to show")
    grows = app.js("window.__tip[0]")
    check(grows[0] < 1 and grows[1] < 1 and {"opacity", "scale"} <= set(grows[2]), f"the chart tooltip must fade and grow in, not appear at once: {grows}")
    app.browser.click(*spot)
    app.wait("!!PB.root", 10, "Playback from the chart")
    check(app.js("PB.T > PB.axis.start"), "clicking late on the chart should open Playback late in the record")
    app.js("pbClose(); 0")
    leave_proof(app)


def test_playback_keeps_focus_and_rests(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    written(app)
    open_proof(app)
    app.js("document.querySelector('#proof .pb-go').click(); 0")
    app.wait("!!PB.root", 10, "Playback")
    time.sleep(0.9)
    check(app.js("PB.playing && PB.raf !== 0"), "Playback should be playing and drawing")
    app.js("pbPlay(false); 0")
    end = time.time() + 6
    while time.time() < end and app.js("PB.raf !== 0"):
        time.sleep(0.2)
    check(app.js("PB.raf === 0"), "a paused, settled Playback must stop drawing frames")
    app.js("PB.playEl.focus(); 0")
    app.browser.key(" ")
    time.sleep(0.3)
    state = app.js("({ focus: document.activeElement === PB.playEl, playing: PB.playing, raf: PB.raf !== 0 })")
    check(state["focus"], f"keyboard focus must stay on the button it pressed: {state}")
    check(state["playing"] and state["raf"], f"Space on the play button plays once and wakes the frames: {state}")
    track = app.js("({ role: PB.track.getAttribute('role'), text: PB.track.getAttribute('aria-valuetext'), tab: PB.track.tabIndex })")
    check(track["role"] == "slider" and track["tab"] == 0 and "word" in (track["text"] or ""), f"the track is a slider for keyboards and screen readers: {track}")
    classes = app.js("({ play: PB.playEl.className, big: (document.querySelector('#proof .pf-big') || { className: '' }).className })")
    check({"round", "large", "solid"} <= set(classes["play"].split()), f"the play button uses the shared round button: {classes}")
    app.js("pbClose(); 0")
    time.sleep(0.4)
    big = app.js("document.querySelector('#proof .pf-big').className")
    check({"pill", "solid", "wide"} <= set(big.split()), f"Share uses the shared solid pill: {big}")
    leave_proof(app)


def test_no_handwriting_or_tilt_in_proof(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    written(app)
    open_proof(app)
    app.js("document.querySelector('#proof .pb-go').click(); 0")
    app.wait("!!PB.root", 10, "Playback")
    time.sleep(1.0)
    hand = app.js(
        "(() => { const probe = document.createElement('span'); probe.style.fontFamily = 'var(--f-hand)'; document.body.append(probe); const family = getComputedStyle(probe).fontFamily.split(',')[0].trim(); probe.remove();"
        " return [...document.querySelectorAll('#proof *')].filter((n) => n.closest('.pb-sheet') === null && getComputedStyle(n).fontFamily.split(',')[0].trim() === family && n.textContent.trim()).map((n) => n.className || n.tagName).slice(0, 6); })()"
    )
    check(not hand, f"handwriting is only for margin notes, not Proof labels: {hand}")
    app.js("pbClose(); 0")
    time.sleep(0.5)
    tilt = app.js("Object.keys(FEEL_TILT).some((key) => key.includes('#proof'))")
    check(not tilt, "nothing in Proof that cannot be clicked may tilt")
    leave_proof(app)


def test_received_file_shows_the_seal_and_records_nothing(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    written(app)
    app.settled()
    good = app.temp / "From a friend.manicule"
    ebfile.pack(app.essay, good)
    bent = app.temp / "Bent.manicule"
    with zipfile.ZipFile(good) as source, zipfile.ZipFile(bent, "w") as copy:
        for info in source.infolist():
            data = source.read(info.filename)
            copy.writestr(info, data.replace(b"steam", b"STEAM", 1) if info.filename == "essay.txt" else data)
    landed = []
    try:
        app.js(f"openPath({json.dumps(str(good))}); 0")
        app.wait("(S.path || '').includes('From a friend') && typeof FLOW !== 'undefined' && !!FLOW.editor", 20, "the received file")
        landed.append(Path(app.js("S.path")))
        time.sleep(1.5)
        before = record.path_for(landed[0]).read_bytes()
        app.caret_to_paragraph("Newcomen")
        app.browser.type(" A reviewer note.")
        app.wait("!PR.dirty && !PR.idle", 15, "the typing to be sent")
        time.sleep(0.5)
        check(record.path_for(landed[0]).read_bytes() == before, "a reviewer's opening and typing must never write into the writer's record")
        open_proof(app)
        seen = app.js("({ verdict: (document.querySelector('#proof .pf-verdict') || { className: '', textContent: '' }), share: !!document.querySelector('#proof .pf-big') })")
        verdict = app.js("(() => { const v = document.querySelector('#proof .pf-verdict'); return v ? [v.className, v.textContent] : null; })()")
        check(verdict and "good" in verdict[0] and "Seal checks out" in verdict[1] and ebfile.verify(good)["code"] in verdict[1], f"a good received file says its seal checks out, with the code: {verdict}")
        check(not seen["share"], "a received file cannot be sealed again from Proof")
        leave_proof(app)
        app.js(f"openPath({json.dumps(str(bent))}); 0")
        app.wait("(S.path || '').includes('Bent') && typeof FLOW !== 'undefined' && !!FLOW.editor", 20, "the broken file")
        landed.append(Path(app.js("S.path")))
        time.sleep(1.0)
        open_proof(app)
        alarm = app.js("(() => { const a = document.querySelector('#proof .pf-main .pf-broken[role=alert]'); const v = document.querySelector('#proof .pf-verdict.fail'); return [a ? a.textContent : '', v ? v.textContent : '']; })()")
        check("Seal broken" in alarm[0] and "edited after it was sealed" in alarm[0] and "Seal broken" in alarm[1], f"a broken seal must be impossible to miss: {alarm}")
        leave_proof(app)
    finally:
        for folder in {item.parent for item in landed}:
            import shutil

            shutil.rmtree(folder, ignore_errors=True)
        good.unlink(missing_ok=True)
        bent.unlink(missing_ok=True)


def test_timestamp_setting(app):
    app.fresh()
    app.js("openSettings(); 0")
    time.sleep(1.0)
    app.js("(() => { const panel = document.querySelector('#panel'); [...panel.querySelectorAll('.spill button, .sp-tab, [data-part]')].forEach(() => 0); })()")
    found = app.js(
        "(() => { const row = [...document.querySelectorAll('#panel .row')].find((r) => (r.querySelector('label') || {}).textContent === 'Timestamps'); if (!row) return null;"
        " return { note: row.title || row.dataset.tip || '', copy: !!row.querySelector('small, p, .pf-setting-note'), on: (row.querySelector('button.on') || {}).textContent || '' }; })()"
    )
    check(found and found["on"] == "On" and "public timestamp servers" in found["note"] and "only" in found["note"] and not found["copy"], f"Settings should have a plain on/off for timestamps with what leaves in its tooltip, not a sentence: {found}")
    app.js("[...[...document.querySelectorAll('#panel .row')].find((r) => (r.querySelector('label') || {}).textContent === 'Timestamps').querySelectorAll('button')].find((b) => b.textContent === 'Off').click(); 0")
    time.sleep(0.8)
    check(app.js("localStorage.getItem('studio.stamps')") == "off", "turning timestamps off should be remembered")
    app.js("localStorage.setItem('studio.stamps', 'on'); closeSettings(); 0")
    time.sleep(0.5)


def test_record_events_need_the_page(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    count = len(record_lines(app))
    answer = app.js("api('/api/record_event', { kind: 'milestone', words: 5, delta: 0, detail: { sealed: 'f'.repeat(64) }, path: S.path })")
    check(answer.get("ok") is False and len(record_lines(app)) == count, f"the page must not be able to write milestones: {answer}")


NATIVE_CLOSE = """
import ctypes, json, sys, time
sys.path.insert(0, sys.argv[1])
import native
import webview

url, essay, words = sys.argv[2], sys.argv[3], sys.argv[4]
api = native.Api()
window = webview.create_window("Manicule", url, width=1200, height=800, hidden=True, js_api=api)
api._window = window
if hasattr(api, "_closing"):
    window.events.closing += api._closing
    window.events.closed += lambda: setattr(api, "_gone", True)


def run():
    try:
        for _ in range(450):
            try:
                if window.evaluate_js("typeof openPath === 'function' && document.readyState === 'complete'"):
                    break
            except Exception:
                pass
            time.sleep(0.2)
        window.evaluate_js("localStorage.setItem('studio.toured', '1'); localStorage.setItem('studio.themed', '1'); localStorage.setItem('studio.welcomed', '1'); 0")
        window.evaluate_js(f"openPath({json.dumps(essay)}); 0")
        for _ in range(450):
            if window.evaluate_js("typeof FLOW !== 'undefined' && !!FLOW.editor && FLOW.editor.state.doc.textContent.includes('Newcomen') && PR.started && S.pages.length > 0"):
                break
            time.sleep(0.2)
        print(json.dumps({"ready": window.evaluate_js("typeof FLOW !== 'undefined' && !!FLOW.editor && PR.started && S.pages.length > 0")}), flush=True)
        window.evaluate_js("(() => { const ed = FLOW.editor; let at = null; ed.state.doc.descendants((n, p) => { if (at === null && n.type.name === 'paragraph' && n.textContent.startsWith('Newcomen')) at = p + n.nodeSize - 1; }); ed.chain().setTextSelection(at).insertContent(" + json.dumps(words) + ").run(); return 0; })()")
        time.sleep(0.3)
        ctypes.windll.user32.PostMessageW(int(window.native.Handle.ToInt64()), 0x0010, 0, 0)
    except Exception as error:
        print(json.dumps({"error": repr(error)}), flush=True)
        window.destroy()


webview.start(run, private_mode=True)
"""


def test_closing_the_app_window_keeps_the_last_words_in_the_record(app):
    import subprocess

    app.fresh()
    app.browser.go("about:blank")
    time.sleep(0.5)
    words = " Rail came later by the window close"
    script = app.temp / "native_close.py"
    script.write_text(NATIVE_CLOSE, encoding="utf-8")
    ran = subprocess.run([sys.executable, str(script), str(HERE.parent), app.url, str(app.essay), words], timeout=240, check=False, capture_output=True, text=True)
    time.sleep(1)
    lines = record_lines(app)
    kinds = [line.get("kind") for line in lines[-4:]]
    check(words.strip() in app.essay.read_text(encoding="utf-8"), f"the words should be saved before the window closes: {ran.stdout.strip()} {ran.stderr.strip()[-300:]}")
    check(any(line.get("kind") == "type" and words.strip() in json.dumps(line) for line in lines), f"closing the app window must not lose the last words from the record: {kinds}")
    check(kinds and kinds[-1] == "close", f"closing the app window should write close last: {kinds}")


TESTS = [
    test_new_document_raises_nothing,
    test_slow_first_render_records_the_shown_count,
    test_leaving_before_the_record_starts_keeps_the_session,
    test_idle_leave_before_the_record_starts_adds_no_guess,
    test_stamp_states_are_facts,
    test_rows_and_chart_open_playback_there,
    test_playback_keeps_focus_and_rests,
    test_no_handwriting_or_tilt_in_proof,
    test_received_file_shows_the_seal_and_records_nothing,
    test_timestamp_setting,
    test_record_events_need_the_page,
    test_closing_the_app_window_keeps_the_last_words_in_the_record,
]


def main():
    only = sys.argv[1:]
    chosen = [test for test in TESTS if not only or any(word in test.__name__ for word in only)]
    app = App()
    failed = []
    try:
        for test in chosen:
            began = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - began:.1f}s)", flush=True)
            except AssertionError as error:
                failed.append(test.__name__)
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
        errors = app.errors()
        if errors != "[]":
            failed.append("page errors")
            print(f"  FAIL  page errors {errors}")
    finally:
        app.close()
    print(f"{len(chosen) - len([name for name in failed if name != 'page errors'])} passed, {len(failed)} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

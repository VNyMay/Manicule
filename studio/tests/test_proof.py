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
        "({ rows: document.querySelectorAll('#proof .pf-row').length, dots: document.querySelectorAll('#proof .pf-plot .pf-dot').length, line: !!document.querySelector('#proof .pf-line'),"
        " label: document.querySelector('#proof .pf-plot .pf-label').textContent, ticks: [...document.querySelectorAll('#proof .pf-tick')].map((n) => n.textContent), mix: !!document.querySelector('#proof .pf-mix'),"
        " warn: document.querySelectorAll('#proof .pf-stamp.fail, #proof .pf-stamp-fact, #proof .pf-broken').length, text: document.querySelector('#proof').innerText })"
    )
    check(seen["rows"] == 0 and seen["dots"] == 1 and not seen["line"], f"a document that was only opened has no sessions and one true dot, never a made-up curve: {seen}")
    check(seen["label"].startswith(f"{opened['words']:,} words, ") and "Record started" in seen["ticks"], f"the dot should say how long the text was and when the record started: {seen}")
    check(not seen["mix"], "with nothing written yet there is no bar to show")
    check(seen["warn"] == 0, f"nothing alarming on a new document: {seen}")
    check(not honest_words(seen["text"]), f"Proof must never claim to verify or prove: {honest_words(seen['text'])}")
    fresh = {"status": "verified", "stamps": 1, "bad": 0, "words": None, "time": None, "flags": [], "jumps": [], "grown": 0, "early": 0, "offset": 0, "first": 1, "last": 1, "by": ["DigiCert"], "pending": False, "offline": False, "off": False}
    shown = stamps_shown(app, fresh)
    check(shown["line"].startswith("Date confirmed online ") and not shown["facts"] and "fail" not in shown["tone"], f"an imported or new document shows a calm stamp line: {shown}")
    leave_proof(app)


def slow_reopen(app, routes, wait):
    opens = len([event for event in record_lines(app) if event["kind"] == "open"])
    slow = json.dumps([*routes, "/api/drawn"])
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
    check(shown["line"] == "Dates confirmed online for 62% of the writing", f"coverage is a plain fact: {shown}")
    check(shown["facts"] == ["1,200 words in 4 minutes", "300 words before the first confirmed date", "This computer’s clock and the confirmed dates disagree"], f"flags are facts with numbers, and few is not shown: {shown['facts']}")
    check("fail" not in shown["tone"] and not honest_words(shown["text"]), f"partial cover is not an error and never says verified: {shown}")
    offline = dict(base, flags=[], words=1.0, pending=True, offline=True)
    shown = stamps_shown(app, offline)
    check(shown["line"] == "Dates confirmed online for 100% of the writing" and shown["facts"] == ["Newest part waits for internet"], f"the offline state should be clear: {shown}")
    waiting = dict(base, flags=[], grown=0, stamps=0, words=None, pending=True, offline=True)
    check(stamps_shown(app, waiting)["line"] == "Date waits for internet", "nothing stamped and offline")
    failed = dict(base, status="failed", bad=1)
    shown = stamps_shown(app, failed)
    check(shown["line"] == "A date confirmed online does not match" and "fail" in shown["tone"], f"a broken timestamp is the one red state: {shown}")
    off = dict(base, status="none", stamps=0, off=True, flags=[])
    check(stamps_shown(app, off)["line"] == "Date not confirmed online", "timestamps turned off")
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
        check(verdict and "good" in verdict[0] and "Unchanged since it was shared" in verdict[1] and ebfile.verify(good)["code"] in verdict[1], f"a good received file says nothing changed, with the code: {verdict}")
        check(not seen["share"], "a received file cannot be shared again from Proof")
        leave_proof(app)
        app.js(f"openPath({json.dumps(str(bent))}); 0")
        app.wait("(S.path || '').includes('Bent') && typeof FLOW !== 'undefined' && !!FLOW.editor", 20, "the broken file")
        landed.append(Path(app.js("S.path")))
        time.sleep(1.0)
        open_proof(app)
        alarm = app.js("(() => { const a = document.querySelector('#proof .pf-main .pf-broken[role=alert]'); const v = document.querySelector('#proof .pf-verdict.fail'); return [a ? a.textContent : '', v ? v.textContent : '']; })()")
        check("This copy was changed" in alarm[0] and "edited after it was shared" in alarm[0] and "This copy was changed" in alarm[1], f"a changed copy must be impossible to miss: {alarm}")
        leave_proof(app)
    finally:
        for folder in {item.parent for item in landed}:
            import shutil

            shutil.rmtree(folder, ignore_errors=True)
        good.unlink(missing_ok=True)
        bent.unlink(missing_ok=True)


def test_proving_the_date_online_says_what_leaves(app):
    app.fresh()
    app.js("localStorage.removeItem('studio.stamps'); openSettings('record'); 0")
    app.wait("!!document.querySelector('#set-page-record:not([hidden]) .row')", 8, "the Record section")
    time.sleep(0.6)
    found = app.js(
        "(() => { const row = [...document.querySelectorAll('#set-page-record .row')].find((r) => (r.querySelector('label') || {}).textContent === 'Prove the date online'); if (!row) return null;"
        " return { note: row.title || row.dataset.tip || '', copy: !!document.querySelector('#set-page-record :is(small, p, .set-note)'), on: row.querySelector('input').checked }; })()"
    )
    check(found and found["on"] and "public timestamp servers" in found["note"] and "only" in found["note"] and not found["copy"], f"Settings should have one plain switch with what leaves in its tooltip, not a sentence: {found}")
    app.js("[...document.querySelectorAll('#set-page-record .row')].find((r) => (r.querySelector('label') || {}).textContent === 'Prove the date online').querySelector('input').click(); 0")
    time.sleep(0.8)
    check(app.js("localStorage.getItem('studio.stamps')") == "off", "turning it off should be remembered")
    app.js("localStorage.setItem('studio.stamps', 'on'); closeSettings(); 0")
    time.sleep(0.5)


def test_leaving_right_after_typing_keeps_the_order(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    app.settled()
    count = len(record_lines(app))
    app.js("(() => { const send = navigator.sendBeacon.bind(navigator); window.__beacons = []; navigator.sendBeacon = (url, data) => { if (url === '/api/record_event') __beacons.push(data); return send(url, data); }; return 1; })()")
    app.caret_to_paragraph("Newcomen")
    app.browser.type(" Last words before leaving.")
    time.sleep(0.4)
    sent = app.js("(async () => { proofLeave(); return Promise.all(__beacons.map((data) => data.text())); })()")
    kinds = [[item["kind"] for item in json.loads(body).get("list") or [json.loads(body)]] for body in sent]
    check(kinds == [["type", "close"]], f"leaving should send the typing and the close in one message: {kinds}")
    end = time.time() + 10
    while time.time() < end and len(record_lines(app)) < count + 2:
        time.sleep(0.2)
    lines = [event if isinstance(event, dict) else json.loads(event) for event in record_lines(app)[count:]]
    check([event["kind"] for event in lines] == ["type", "close"], f"the record should keep that order: {[event['kind'] for event in lines]}")
    check(record.verify(app.essay.with_name(f"{app.essay.stem}.record.jsonl"))["ok"], "the record chain must stay whole")


def test_record_events_need_the_page(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    count = len(record_lines(app))
    answer = app.js("api('/api/record_event', { kind: 'milestone', words: 5, delta: 0, detail: { sealed: 'f'.repeat(64) }, path: S.path })")
    check(answer.get("ok") is False and len(record_lines(app)) == count, f"the page must not be able to write milestones: {answer}")
    answer = app.js("api('/api/record_event', { path: S.path, list: [{ kind: 'type', words: 5, delta: 0 }, { kind: 'milestone', words: 5, delta: 0, detail: { sealed: 'f'.repeat(64) } }] })")
    check(answer.get("ok") is False and len(record_lines(app)) == count, f"a list must not carry a milestone either: {answer}")


def test_edits_spread_across_the_text_stay_small_in_the_record(app):
    import shutil
    import tempfile

    folder = Path(tempfile.mkdtemp(prefix="manicule-spread-"))
    essay = folder / "Spread.txt"
    wave = chr(0x1F30A)
    lines = [f"citations: apa\n---\n\nLine {index} about tides {wave} and coal.\n" for index in range(60)]
    base = "".join(lines) + "# References\n\n:::sources\n@a\ntitle: A\n:::\n"
    edited = base.replace("apa", "mla", 1).replace("Line 30 about", "Line 30 now about", 1).replace("# References", "# Works Cited", 1) + "width: 100%\n"
    try:
        record.append(essay, {"kind": "open", "words": 10, "detail": {"text": base}})
        fresh = record.append(essay, {"kind": "open", "words": 10, "detail": {"text": edited}})["detail"]
        shown = sum(len(op[2]) for op in fresh["ops"])
        check(
            fresh.get("outside") and len(fresh["ops"]) == 4 and shown < 40,
            f"edits made outside the app at the start, middle and end must stay four small splices: {len(fresh['ops'])} ops, {shown} chars",
        )
        check(bytes(record.final(record.events(record.read(record.path_for(essay))))) == record.units(edited), "the small splices must replay to the saved text")
        state = record.units(edited)
        old = record.cut(state, record.units(base + "x"))
        record.append(essay, {"kind": "type", "words": 10, "detail": {"ops": [old], "sum": record.crc(record.units(base + "x")), "outside": True}})
        check(record.verify(record.path_for(essay))["ok"], "the chain must still verify")
        story = [step for step in record.story(essay)["steps"] if step[5] == "x"]
        check(
            all(len(step[4]) < 40 for step in story) and len(story) >= 8,
            f"an old record with one huge unrecorded splice must show only what changed: {[(step[2], step[3], step[4][:20]) for step in story]}",
        )
        check(record.summary(essay)["outside"] < 80, f"the summary must count only the characters that changed outside the app: {record.summary(essay)['outside']}")
        many = "".join(f"{index}\n" for index in range(600))
        spread = "".join(f"{index}!\n" if index % 2 else f"{index}\n" for index in range(600))
        fallback = record.hunks(record.units(many), record.units(spread))
        check(len(fallback) == 1, "too many changes should fall back to one splice")
        target = bytearray(record.units(many))
        for op in fallback:
            record.put(target, op)
        check(bytes(target) == record.units(spread), "the fallback splice must still replay")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def test_changes_made_outside_the_editor_reach_the_record_when_saved(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    count = len(record_lines(app))
    style = app.js("headerValue('citations') === 'mla' ? 'apa' : 'mla'")
    app.js(f"setCitationStyle({json.dumps(style)}); saveNow().then(() => PR.chain).then(() => 0)")
    app.wait(f"PR.text === S.source && S.source.includes('citations: {style}')", 15, "the style change to be recorded")
    time.sleep(0.5)
    added = record_lines(app)[count:]
    check(
        any(line.get("kind") == "type" and f"citations: {style}" in json.dumps(line) or style in json.dumps(line.get("detail")) for line in added),
        f"a citation style switch must be recorded right after it is saved, not left for the next open: {[line.get('kind') for line in added]}",
    )
    target = app.essay.with_name(f"{app.essay.stem}.record.jsonl")
    check(bytes(record.final(record.events(record.read(target)))) == record.units(record.tidy(app.essay.read_text(encoding="utf-8"))), "the record must replay to the saved text")


def test_words_only_sessions_say_so(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    start = app.js("Date.now() - 3 * 86400000")
    fake = {"sessions": [{"start": start, "minutes": 12, "words": 64, "known": False}], "points": [[start, 0], [start + 720000, 64]], "started": start, "words": 64, "marks": [], "milestones": []}
    app.js(
        "window.__api = window.__api || api; api = (p, b) => p === '/api/record' ? window.__api(p, b).then((d) => ({ ...d, ..."
        + json.dumps(fake)
        + " })) : p === '/api/record_story' ? Promise.resolve({ steps: [], from: null }) : window.__api(p, b); 0"
    )
    try:
        open_proof(app)
        chip = app.js("[...document.querySelectorAll('#proof .pf-chip.plain')].map((n) => n.textContent)")
        check(chip == ["Words only"], f"a session recorded as word counts only must say so on its row: {chip}")
        app.js(f"pbOpen({start + 600000}); 0")
        app.wait("!!PB.root && !!PB.axis", 10, "Playback")
        time.sleep(0.8)
        app.js(f"pbPlay(false); pbSeek({start + 600000}, 1); 0")
        time.sleep(0.8)
        shown = app.js(
            "({ unknown: PB.view.classList.contains('pb-unknown'), lines: PB.lines.children.length, words: pbWords(PB.T), label: document.querySelector('.pb-note b').textContent,"
            " visible: getComputedStyle(PB.lines).display !== 'none', height: PB.lines.getBoundingClientRect().height })"
        )
        check(shown["unknown"] and shown["label"] == "Words only", f"Playback must name a words-only stretch instead of showing an empty page: {shown}")
        check(shown["visible"] and shown["height"] > 20 and shown["lines"] == -(-shown["words"] // 12), f"the words-only page must grow with the word count: {shown}")
        app.js("pbClose(); 0")
        time.sleep(0.5)
        leave_proof(app)
    finally:
        app.js("api = window.__api; 0")


def click_on(app, selector):
    spot = app.js(f"(() => {{ const r = document.querySelector({json.dumps(selector)}).getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
    app.browser.click(*spot)


def open_process_sheet(app):
    open_proof(app)
    app.wait("!!document.querySelector('#proof .pf-process')", 5, "the How I wrote this button")
    click_on(app, "#proof .pf-process")
    app.wait("!!document.querySelector('.pd-sheet .xp-page img') && !document.querySelector('.pd-sheet .pd-wait')", 60, "the process document preview")
    time.sleep(0.4)


def test_process_document_previews_first_then_exports_or_opens(app):
    app.fresh()
    app.wait("PR.chain.then(() => PR.started)", 15, "the record to start")
    written(app)
    app.js("localStorage.removeItem('studio.process'); 0")
    made = app.essay.with_name(f"{app.essay.stem} - How I wrote this.txt")
    open_process_sheet(app)
    check(app.js("document.querySelector('#proof .pf-process').textContent.trim()") == "How I wrote this", "the button should say what it makes")
    check(not made.exists() and app.js("(S.path || '').endsWith(" + json.dumps(app.essay.name) + ")"), "pressing How I wrote this must only open a preview, never make or open a document")
    sheet = app.js(
        "({ parts: [...document.querySelectorAll('.pd-part .xp-name')].map((n) => n.textContent), pages: document.querySelectorAll('.pd-sheet .xp-page img').length,"
        " buttons: [...document.querySelectorAll('.pd-foot button')].map((b) => b.textContent.trim()), made: !document.querySelector('.pd-made').hidden })"
    )
    check(sheet["parts"] == ["Words over time", "Timeline", "Idea board", "Sources", "Space for reflections"], f"the sheet must say what goes inside: {sheet}")
    check(sheet["pages"] >= 1 and sheet["buttons"] == ["Open to add reflections", "Export PDF"] and not sheet["made"], f"the sheet must show a live page preview and the two actions: {sheet}")
    first = app.js("PD.info.pages.map((page) => page.url).join()")
    click_on(app, ".pd-part[data-part=sources] .xp-name")
    app.wait(f"PD.info && PD.info.pages && PD.info.pages.map((page) => page.url).join() !== {json.dumps(first)} && !document.querySelector('.pd-sheet .pd-wait')", 60, "the preview to redraw without sources")
    check(app.js("PD.parts.sources === false && JSON.parse(localStorage.getItem('studio.process')).sources === false"), "a part switched off must stay off next time")
    exported = app.js("api('/api/process_export', { parts: PD.parts, path: '' })")
    check(exported.get("name", "").endswith("How I wrote this.pdf"), f"Export PDF must build the PDF straight from the preview: {exported}")
    check(not made.exists(), "exporting must not leave a document behind")
    click_on(app, ".pd-open")
    app.wait("/ - How I wrote this\\.txt$/.test(S.path || '') && typeof FLOW !== 'undefined' && !!FLOW.editor && S.pages.length > 0", 60, "the process document to open")
    text = made.read_text(encoding="utf-8")
    check("| Date | Time | Words | What changed | Reflection |" in text and "style: ruled" in text, f"the opened document must hold the timeline with room for reflections: {text[:600]}")
    check("# Sources" not in text, "the opened document must follow the parts picked in the sheet")
    check("HOW I WROTE THIS" in text and ":::kpi" in text, "the document must open with a title block and a row of facts")
    check(app.js("FLOW.on && FLOW.editor.state.doc.textContent.includes('Timeline')"), "the process document must open in Write view")
    open_proof(app)
    check(not app.js("!!document.querySelector('#proof .pf-process')"), "a process document must not offer a process document of itself")
    leave_proof(app)
    row = next(line for line in text.splitlines() if line.startswith("| ") and " min" in line)
    made.write_text(text.replace(row, row[: row.rstrip().rfind("|")].rstrip() + " | Wrote the middle first |"), encoding="utf-8")
    app.js(f"openPath({json.dumps(str(app.essay))}); 0")
    app.wait(f"(S.path || '').endsWith({json.dumps(app.essay.name)}) && !!FLOW.editor && S.pages.length > 0", 30, "the essay to open again")
    time.sleep(1)
    open_process_sheet(app)
    again = app.js("({ made: !document.querySelector('.pd-made').hidden, text: document.querySelector('.pd-made').textContent, open: document.querySelector('.pd-open').textContent.trim() })")
    check(again["made"] and "Already made" in again["text"] and again["open"] == "Update it", f"an existing process document must be named, with Update it: {again}")
    click_on(app, ".pd-open")
    app.wait("/ - How I wrote this\\.txt$/.test(S.path || '')", 60, "the process document to open again")
    check("Wrote the middle first" in made.read_text(encoding="utf-8"), "updating the process document must keep the reflections already written")
    app.js("localStorage.removeItem('studio.process'); 0")


def test_process_document_reads_old_records_and_map_history(app):
    import shutil
    import tempfile

    import maphistory
    import process

    folder = Path(tempfile.mkdtemp(prefix="manicule-process-"))
    try:
        essay = folder / "Plan.txt"
        body = "title: Plan\n---\n# Opening\n\nOne two three four five.\n\n:::sources\n@kim2020\ntype: book\nauthor: Kim, Ana\nyear: 2020\ntitle: Maps\n:::\n"
        essay.write_text(body, encoding="utf-8")
        clock = record.CLOCK
        try:
            moment = [time.time() - 5 * 86400]
            record.CLOCK = lambda: moment[0]
            record.append(essay, {"kind": "open", "words": 3})
            moment[0] += 60
            record.append(essay, {"kind": "type", "words": 5, "delta": 10})
            moment[0] = time.time() - 86400
            record.append(essay, {"kind": "open", "words": 5, "detail": {"text": body}})
            moment[0] += 120
            grown = body.replace("five.", "five. Six seven eight nine ten.\n\n# Closing\n\nEnd.")
            record.append(essay, {"kind": "type", "words": 12, "delta": 30, "detail": {"text": grown}})
            moment[0] += 30
            record.append(essay, {"kind": "cite", "words": 12, "detail": {"ref": "kim2020"}})
        finally:
            record.CLOCK = clock
        board = {"nodes": [{"id": "thesis", "kind": "thesis", "text": "Main", "x": 0, "y": 0, "parent": None}, {"id": "a", "kind": "claim", "text": "First idea", "x": 0, "y": 200, "parent": "thesis"}], "inbox": []}
        maphistory.save(essay, board, force=True)
        board["nodes"][1]["text"] = "Sharper idea"
        board["nodes"].append({"id": "b", "kind": "claim", "text": "Second idea", "x": 300, "y": 200, "parent": "thesis"})
        maphistory.save(essay, board)
        text = process.build(essay)
        check("Word counts only" in text, f"days with word counts only must say so: {text}")
        check("New section: Closing" in text, "a new heading must show as a new section")
        check("First cited: Kim, 2020" in text, "the day a source was first cited must be in the timeline")
        check("# Idea board" in text and "Added “Second idea”" in text and "Reworded “First idea” to “Sharper idea”" in text, f"map versions must list their changes: {text}")
        check("| Kim, 2020, *Maps* |" in text, "sources must be listed with a short label")
        bare = process.build(essay, parts={"chart": False, "map": False, "sources": False, "reflect": False})
        check("# Idea board" not in bare and "# Sources" not in bare and "Reflection" not in bare and "# Looking back" not in bare and ":::chart" not in bare, f"parts switched off must be left out: {bare}")
        made = process.make(essay, {"reflect": False})
        check("| Reflection |" in made.read_text(encoding="utf-8"), "an opened process document always has room for reflections")
        check(made.name == "Plan - How I wrote this.txt" and process.is_process(made), "the process document must be named after the document")
        older = made.with_name("Plan - How this developed.txt")
        made.replace(older)
        check(process.is_process(older) and process.info(essay)["name"] == older.name and process.make(essay) == older and not made.exists(), "a document made under the old name must be found and updated, not made twice")
        try:
            process.make(made)
            check(False, "a process document must not make one of itself")
        except ValueError:
            pass
        check(record.verify(record.path_for(essay))["ok"], "making a process document must never touch the record")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def seeded(app, name="Why the sea keeps time.txt"):
    from e2e import playback_seed

    path = app.essay.parent / name
    playback_seed(path)
    app.js(f"openPath({json.dumps(str(path))}); 0")
    app.wait("(S.path || '').includes('Why the sea') && typeof FLOW !== 'undefined' && !!FLOW.editor && FLOW.editor.state.doc.textContent.includes('harbour') && PR.started", 30, "the seeded document")
    return path


def proof_still(app):
    app.wait("document.querySelector('#proof').getAnimations({ subtree: true }).every((move) => move.playState !== 'running')", 8, "the chart to finish drawing")


def mix_shown(app):
    return app.js(
        "({ title: document.querySelector('#proof .pf-mix h3').textContent, names: [...document.querySelectorAll('#proof .pf-mix-name')].map((n) => [n.dataset.kind, n.querySelector('span').textContent, n.querySelector('b').textContent]),"
        " widths: [...document.querySelectorAll('#proof .pf-mix-bar i')].map((n) => n.offsetWidth) })"
    )


def test_the_bar_says_where_the_words_came_from(app):
    app.fresh()
    path = seeded(app)
    try:
        open_proof(app)
        proof_still(app)
        data = record.summary(path)
        seen = mix_shown(app)
        check(seen["title"] == "New text", f"the bar is about new text and nothing else: {seen}")
        check([row[:2] for row in seen["names"]] == [["typed", "Typed"], ["cited", "Pasted and cited"], ["loose", "Pasted"], ["outside", "Outside Manicule"]], f"every kind of text in the record gets its own named part: {seen}")
        cited = sum(mark["chars"] for mark in data["marks"] if mark["cited"])
        chars = [data["typed"], cited, data["pasted"] - cited, data["outside"]]
        total = sum(chars)
        shares = [int(row[2].strip("%")) for row in seen["names"]]
        check(sum(shares) == 100 and all(abs(share - count / total * 100) < 1 for share, count in zip(shares, chars)), f"the shares are characters of the record and add up to 100: {shares} from {chars}")
        whole = sum(seen["widths"])
        check(all(abs(width / whole - count / total) < 0.02 for width, count in zip(seen["widths"], chars)), f"each part is as wide as its share: {seen['widths']}")
        facts = app.js("[...document.querySelectorAll('#proof .pf-ledger .pf-fact small')].map((n) => n.textContent.trim())")
        rest = app.js("[...document.querySelectorAll('#proof .pf-rest span')].map((n) => n.textContent)")
        check(len(facts) == 3 and facts[0].startswith("writing") and facts[1] == "sessions" and facts[2].endswith("cited"), f"three big facts, no more: {facts}")
        check(rest == ["2 pastes, 1 cited", "3 words added outside Manicule"], f"the smaller facts share one quiet line: {rest}")
        spot = app.js("(() => { const r = document.querySelector('#proof .pf-mix-name.loose').getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": spot[0], "y": spot[1]})
        time.sleep(0.5)
        seen = "(() => { const o = (s) => parseFloat(getComputedStyle(document.querySelector('#proof .pf-plot ' + s)).opacity); return { loose: o('.pf-paste.loose'), cited: o('.pf-paste.cited'), outside: o('.pf-paste.outside'), line: o('.pf-line') }; })()"
        lit = app.js(seen)
        check(lit["loose"] == 1 and max(lit["cited"], lit["outside"], lit["line"]) < 0.5, f"pointing at a part should light its marks on the chart: {lit}")
        app.browser.click(*spot)
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 5, "y": 400})
        time.sleep(0.5)
        held = app.js(seen)
        check(held["loose"] == 1 and held["cited"] < 0.5, f"a click should keep the light on: {held}")
        app.browser.click(*spot)
        app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 5, "y": 400})
        time.sleep(0.5)
        check(min(app.js(seen).values()) == 1, "a second click should let go")
    finally:
        leave_proof(app)


def test_an_ai_draft_never_reads_as_all_typed(app):
    app.fresh()
    draft = "title: Tides\n---\n\n# Tides\n\n" + "The moon pulls the near water towards it and the shore feels it twice a day. " * 24
    app.js("api('/api/ai_open', { text: " + json.dumps(draft) + " }).then((s) => (load(s), s.path))")
    app.wait("(S.path || '').endsWith('Tides.txt') && typeof FLOW !== 'undefined' && !!FLOW.editor && FLOW.editor.state.doc.textContent.includes('moon') && PR.started", 30, "the AI draft")
    app.js("FLOW.editor.commands.focus('end'); 0")
    time.sleep(0.4)
    app.browser.type("Yes it does.")
    app.wait("!PR.dirty && !PR.idle", 15, "the typing to be sent")
    app.wait("PR.chain.then(() => true)", 10, "the record to settle")
    open_proof(app)
    names = {row[0]: row[2] for row in mix_shown(app)["names"]}
    check(set(names) == {"typed", "ai"}, f"an AI draft with a few typed characters has two parts: {names}")
    check(names["typed"] in ("<1%", "1%") and names["ai"] == "99%", f"a few typed characters after an AI draft must never read as all typed: {names}")
    check("100%" not in app.js("document.querySelector('#proof .pf-sheet').innerText"), "nothing in Proof may say 100% here")
    sums = app.js(
        "[{ typed: 9999, ai_chars: 1 }, { typed: 1, ai_chars: 9999 }, { typed: 4 }, { typed: 5 }, { typed: 1, outside: 1, ai_chars: 1, pasted: 3, marks: [{ cited: true, chars: 2 }] }]"
        ".map((data) => proofMix(data).map((part) => [part.key, part.text]))"
    )
    check(sums[0] == [["typed", "99%"], ["ai", "<1%"]] and sums[1] == [["typed", "<1%"], ["ai", "99%"]], f"rounding must never hide a part: {sums}")
    check(sums[2] == [] and sums[3] == [["typed", "100%"]], f"under five characters there is nothing to say: {sums}")
    check(sum(int(part[1].strip("%")) for part in sums[4]) == 100, f"the shares must add up to 100: {sums[4]}")
    leave_proof(app)


def test_proof_fills_the_window_and_has_no_close_cross(app):
    app.fresh()
    size = {"deviceScaleFactor": 1, "mobile": False}
    try:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1707, "height": 1000, **size})
        open_proof(app)
        proof_still(app)
        look = (
            "(() => { const at = (s) => document.querySelector('#proof ' + s).getBoundingClientRect(); const sheet = at('.pf-sheet'); const share = at('.pf-share'); const main = document.querySelector('#proof .pf-main');"
            " return { plot: at('.pf-plot').height / UI.size, left: sheet.left, between: share.left - sheet.right, right: innerWidth - share.right, titles: [at('.pf-ch h2').top, at('.pf-head h3').top], rail: [at('.pf-ch h2').left - sheet.left, at('.pf-head h3').left - share.left, at('.pf-rec').left - share.left, at('.pf-file').left - share.left],"
            " cross: !!document.querySelector('#proof .pf-close'), over: main.scrollHeight - main.clientHeight }; })()"
        )
        tall = app.js(look)
        check(tall["plot"] > 380, f"the chart should use the free height, with a new record too: {tall}")
        check(max(tall["left"], tall["between"], tall["right"]) - min(tall["left"], tall["between"], tall["right"]) < 2, f"the gaps around the two cards should be equal: {tall}")
        check(abs(tall["titles"][0] - tall["titles"][1]) < 1 and max(tall["rail"]) - min(tall["rail"]) < 1, f"both titles sit on one line and everything starts at one edge: {tall}")
        check(not tall["cross"], "a cross on Share looked like it closed Share but closed all of Proof")
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, **size})
        time.sleep(0.6)
        low = app.js(look)
        check(220 <= low["plot"] < tall["plot"] and low["over"] <= 1, f"a smaller window should make the chart lower, not add a scroll: {low}")
        app.browser.key("Escape")
        app.wait("!document.querySelector('#proof')", 5, "Escape to leave Proof")
    finally:
        app.browser.send("Emulation.setDeviceMetricsOverride", {"width": 1280, "height": 760, **size})
        leave_proof(app)


def test_opening_later_does_not_squash_the_chart(app):
    app.fresh()
    drawn = app.js(
        "(() => { const day = 86400000; const start = Date.now() - 5 * day; const points = [[start, 0], [start + 60000, 20], [start + 120000, 50], [start + 4 * day, 50]];"
        " const data = { sessions: [{ start, minutes: 2, words: 50, known: true }], spans: [start], points, marks: [], milestones: [], words: 50, started: start };"
        " const xs = proofChart(data, 900, 300).points.map((point) => point.x); return { xs, wide: xs[xs.length - 1] - xs[0] }; })()"
    )
    check(len(drawn["xs"]) == 3 and drawn["wide"] > 700 and abs(drawn["xs"][1] - drawn["xs"][0] - drawn["wide"] / 2) < 2, f"opening a document days later must not press the writing into a thin line: {drawn}")


NATIVE_CLOSE = """
import ctypes, json, sys, time
sys.path.insert(0, sys.argv[1])
import native
import webview

url, essay, words = sys.argv[2], sys.argv[3], sys.argv[4]
api = native.Api()
window = webview.create_window("Manicule", url, width=1200, height=800, x=-32000, y=-32000, hidden=True, focus=False, js_api=api)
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
        handle = int(window.native.Handle.ToInt64())
        print(json.dumps({"visible": bool(ctypes.windll.user32.IsWindowVisible(handle))}), flush=True)
        ctypes.windll.user32.PostMessageW(handle, 0x0010, 0, 0)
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
    check('"visible": false' in ran.stdout, f"the test window must stay hidden from the screen: {ran.stdout.strip()}")


TESTS = [
    test_new_document_raises_nothing,
    test_the_bar_says_where_the_words_came_from,
    test_an_ai_draft_never_reads_as_all_typed,
    test_proof_fills_the_window_and_has_no_close_cross,
    test_opening_later_does_not_squash_the_chart,
    test_slow_first_render_records_the_shown_count,
    test_leaving_before_the_record_starts_keeps_the_session,
    test_idle_leave_before_the_record_starts_adds_no_guess,
    test_stamp_states_are_facts,
    test_rows_and_chart_open_playback_there,
    test_playback_keeps_focus_and_rests,
    test_no_handwriting_or_tilt_in_proof,
    test_received_file_shows_the_seal_and_records_nothing,
    test_proving_the_date_online_says_what_leaves,
    test_leaving_right_after_typing_keeps_the_order,
    test_record_events_need_the_page,
    test_closing_the_app_window_keeps_the_last_words_in_the_record,
    test_edits_spread_across_the_text_stay_small_in_the_record,
    test_changes_made_outside_the_editor_reach_the_record_when_saved,
    test_words_only_sessions_say_so,
    test_process_document_previews_first_then_exports_or_opens,
    test_process_document_reads_old_records_and_map_history,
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

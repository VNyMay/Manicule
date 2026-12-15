import json
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check

KEPT = Path(__file__).resolve().parent / "motion_412.json"

READ = r"""((selector, pseudo) => {
  const split = (v) => (v || '').split(/,(?![^(]*\))/).map((s) => s.trim()).filter(Boolean);
  const ms = (s) => (s.endsWith('ms') ? parseFloat(s) : parseFloat(s) * 1000);
  const el = [...document.querySelectorAll(selector)].find((n) => n.getClientRects().length && !n.closest('.leaving'));
  if (!el) return null;
  const cs = getComputedStyle(el, pseudo || null);
  const p = split(cs.transitionProperty);
  const d = split(cs.transitionDuration);
  const t = split(cs.transitionTimingFunction);
  const dl = split(cs.transitionDelay);
  const moves = {};
  p.forEach((prop, i) => {
    const dur = ms(d[i % d.length] || '0s');
    const del = ms(dl[i % dl.length] || '0s');
    delete moves[prop];
    if (dur || del) moves[prop] = `${Math.round(dur)}ms ${t[i % t.length]}${del ? ' +' + Math.round(del) + 'ms' : ''}`;
  });
  const names = split(cs.animationName);
  const plays = names[0] === 'none' ? '' : names.map((name, i) => `${name} ${Math.round(ms(split(cs.animationDuration)[i] || '0s'))}ms ${split(cs.animationTimingFunction)[i]} +${Math.round(ms(split(cs.animationDelay)[i] || '0s'))}ms ${split(cs.animationFillMode)[i]}`).join(', ');
  return { moves, plays };
})"""

OPEN_SOURCES = """(() => { const ed = FLOW.editor; let at = null;
  ed.state.doc.descendants((n, p) => { if (at === null && n.type.name === 'figureBlock' && /^:::\\s*sources/.test(n.attrs.src)) at = p; });
  FLOW.openNext = true; ed.commands.setNodeSelection(at); return at; })()"""

SPOTS = [
    ("write", "toolbar Style button", "#fbar .fpick.style", ""),
    ("write", "block bar", ".fb .fb-bar", ""),
    ("write", "block outline", ".fb", "::before"),
    ("write", "caption", ".fb-cap", ""),
    ("write", "block resize handle", ".fb-size", ""),
    ("write", "paragraph handle", ".flow-handle", ""),
    ("write", "page tag", ".flow-page-tag", ""),
    ("write", "mode switch thumb", "#modeSwitch .mode-thumb", ""),
    ("menu", "menu", ".fmenu.has-hl", ""),
    ("menu", "menu row", ".fmenu.has-hl .frow", ""),
    ("menu", "menu glide highlight", ".fmenu.has-hl > .menu-hl", ""),
    ("insert", "insert gallery sheet", "#palette .iv-card .iv-sheet", ""),
    ("settings", "settings tab", ".set-tab.list-row", ""),
    ("settings", "settings tab icon", ".set-tab.list-row svg", ""),
    ("settings", "segment button", "#panel .segments button", ""),
    ("settings", "segment thumb", "#panel .segments.ready .seg-thumb", ""),
    ("settings", "theme card", "#panel .theme", ""),
    ("settings", "toggle", "#panel .field input.nf-toggle", ""),
    ("settings", "toggle knob", "#panel .field input.nf-toggle", "::before"),
    ("think", "think rail thumb", "#think .tk-rail .spill.vert .mode-thumb", ""),
    ("think", "think rail tool", "#think .tk-rail .spill.vert .tk-tool", ""),
    ("think", "think rail icon", "#think .tk-rail .spill.vert .tk-tool svg", ""),
    ("think", "think inbox", "#think .tk-inbox", ""),
    ("think", "think inbox item", "#think .tk-item", ""),
    ("shape", "shape format pill", "#shape .sh-format-mark", ""),
    ("shape", "shape format row", "#shape .sh-format", ""),
    ("shape", "shape strip mark", "#shape .sh-strip-mark", ""),
    ("shape", "shape swatch", "#shape .sh-swatch", ""),
    ("proof", "proof sheet", "#proof .pf-sheet", ""),
    ("proof", "proof share icon", "#proof .pf-big svg", ""),
    ("panel", "block panel", "#panel", ""),
    ("panel", "source card", "#panel .srcs-card", ""),
    ("home", "home greeting", "#homeHello", ""),
    ("home", "home hero text", "#homeHero .home-info", ""),
    ("home", "home start tile", "#startTiles .home-tile", ""),
]


def norm(text):
    return re.sub(r"\s+", " ", text or "").strip()


def go(app, place):
    app.js("try { flowPopClose(); } catch (e) {} try { closeMenu(); } catch (e) {} 0")
    if place == "write":
        app.caret_to_paragraph("Newcomen")
        time.sleep(0.8)
    elif place == "menu":
        app.caret_to_paragraph("Newcomen")
        time.sleep(0.6)
        app.js("document.querySelector('#fbar .fpick.style').dispatchEvent(new MouseEvent('mousedown', { bubbles: true, cancelable: true })); 0")
        time.sleep(0.6)
        spots = app.js("[...document.querySelectorAll('.fmenu.has-hl .frow')].slice(0, 3).map((row) => { const b = row.getBoundingClientRect(); return [b.left + 20, b.top + b.height / 2]; })")
        for x, y in spots:
            app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
            time.sleep(0.15)
        time.sleep(0.2)
    elif place == "insert":
        app.js("flowAddMenu(document.querySelector('#fbar .fbtn')); 0")
        time.sleep(1.2)
    elif place == "settings":
        app.js("conceal(document.getElementById('palette')); openSettings(); 0")
        time.sleep(1.4)
    elif place in ("think", "shape", "proof"):
        app.js("try { closeSettings(); } catch (e) {} 0")
        app.js(f"modeSet('{place}'); 0")
        ready = {"think": "#think .tk-card", "shape": "#shape .sh-strip-mark", "proof": "#proof .pf-sheet"}[place]
        app.wait(f"!!document.querySelector({json.dumps(ready)})", 20, f"the {place} view")
        time.sleep(0.3 if place == "proof" else 1.6)
    elif place == "panel":
        app.js("modeSet('write'); 0")
        time.sleep(1.5)
        app.caret_to_paragraph("Newcomen")
        time.sleep(0.4)
        app.js(OPEN_SOURCES)
        app.wait("!!document.querySelector('#panel .srcs-card')", 15, "the sources panel")
        time.sleep(0.2)
    elif place == "home":
        app.js("closePanel(); goHome(); 0")
        app.wait("document.documentElement.classList.contains('home') && !document.getElementById('start').hidden", 15, "the home screen")
        time.sleep(0.4)


def probe(app):
    app.fresh()
    found = {}
    place = None
    for where, name, selector, pseudo in SPOTS:
        if where != place:
            go(app, where)
            place = where
        found[name] = app.js(f"{READ}({json.dumps(selector)}, {json.dumps(pseudo)})")
    return found


def compare(kept, seen):
    bad = []
    for name, want in kept.items():
        got = seen.get(name)
        if got is None:
            bad.append(f"{name}: not on screen")
            continue
        moves = want.get("expect", want["412"])["moves"]
        extra = set(want.get("extra", []))
        for prop, timing in moves.items():
            if norm(got["moves"].get(prop)) != norm(timing):
                bad.append(f"{name}: {prop} is {got['moves'].get(prop)}, 4.1.2 was {timing}")
        for prop in got["moves"]:
            if prop not in moves and prop not in extra:
                bad.append(f"{name}: {prop} moves now ({got['moves'][prop]}) but did not in 4.1.2")
        plays = want.get("expect", want["412"])["plays"]
        if norm(got["plays"]) != norm(plays):
            bad.append(f"{name}: animation is {got['plays']!r}, 4.1.2 was {plays!r}")
    return bad


def test_key_motion_matches_412(app):
    kept = json.loads(KEPT.read_text(encoding="utf-8"))
    seen = probe(app)
    bad = compare(kept, seen)
    check(not bad, "motion drifted from 4.1.2:\n    " + "\n    ".join(bad))


TESTS = [test_key_motion_matches_412]


def main():
    words = sys.argv[1:]
    app = App()
    failed = 0
    ran = 0
    try:
        for test in TESTS:
            name = test.__name__[5:]
            if words and not any(word in name for word in words):
                continue
            ran += 1
            started = time.time()
            try:
                test(app)
                print(f"  pass  {name}  ({time.time() - started:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {name}  {error}", flush=True)
    finally:
        app.close()
    print(f"{ran - failed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

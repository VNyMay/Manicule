import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App

SETTLE = 0.55
SURFACES = ".menu, .fmenu, .fpop, .cpop, #palette, .fv-sheet"
SKIP = ".set-link, .pg-arrow, .pg-step, .tab-twist, .rw-tool, .hv-fold, .more-head, .layer-head, .nf-cal-nav, .fp-crumb-sep, .view-opt"

FIND = """((scopes, skip) => {
  const chevron = (el) => [...el.querySelectorAll('svg path')].some((p) => p.getAttribute('d') === 'm6 9 6 6 6-6');
  const seen = (el) => {
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && !el.closest('[hidden], .leaving') && getComputedStyle(el).visibility !== 'hidden';
  };
  document.querySelectorAll('[data-pt]').forEach((el) => el.removeAttribute('data-pt'));
  const out = [];
  document.querySelectorAll(scopes).forEach((scope) => {
    scope.querySelectorAll('button').forEach((el) => {
      if (el.closest(skip) || !seen(el) || el.disabled) return;
      if (!chevron(el) && !el.matches('.colour-swatch, .fpick.addmenu, .fbtn.more, .fbtn.fx, .fbtn.align, [aria-haspopup]')) return;
      el.dataset.pt = String(out.length);
      const row = el.closest('.row, .stack-line');
      const label = row && row.querySelector('label') ? row.querySelector('label').textContent.trim() : el.id || el.title || el.textContent.trim();
      out.push(`${label} [${el.className}]`);
    });
  });
  return out;
})"""

SNAP = """((n) => {
  const el = document.querySelector(`[data-pt="${n}"]`);
  if (!el) return null;
  const state = el.closest('.numbox, .fsplit') || el;
  const svg = [...state.querySelectorAll('svg')].find((s) => s.getClientRects().length && [...s.querySelectorAll('path')].some((p) => p.getAttribute('d') === 'm6 9 6 6 6-6'));
  let turn = 0;
  let moving = null;
  for (let node = svg; node && node !== state.parentElement; node = node.parentElement) {
    const style = getComputedStyle(node);
    let here = 0;
    if (style.transform && style.transform !== 'none') {
      const m = new DOMMatrix(style.transform);
      here += Math.atan2(m.b, m.a) * 180 / Math.PI;
    }
    if (style.rotate && style.rotate !== 'none') here += parseFloat(style.rotate) || 0;
    if (Math.abs(here) > 1 && !moving) {
      const parts = style.transitionProperty.split(', ');
      const at = Math.max(0, parts.findIndex((name) => name === 'transform' || name === 'rotate' || name === 'all'));
      const pick = (list) => list[at %% list.length];
      moving = `${parts[at]}|${pick(style.transitionDuration.split(', '))}|${pick(style.transitionTimingFunction.split(/, (?![^(]*\\))/))}`;
    }
    turn += here;
  }
  const open = [...document.querySelectorAll(%s)].filter((node) => !node.hidden && !node.classList.contains('leaving') && node.getBoundingClientRect().height > 0).length;
  return { expanded: state.getAttribute('aria-expanded'), chevron: Boolean(svg), turned: Math.round((((turn %% 360) + 360) %% 360)), moving, open, panel: Boolean(S.settingsOpen) };
})""" % json.dumps(SURFACES)


class Run:
    def __init__(self, app):
        self.app = app
        self.problems = []
        self.flip = {}

    def js(self, code):
        return self.app.js(code)

    def snap(self, n):
        return self.js(f"{SNAP}({n})")

    def click_at(self, n):
        x, y = self.js(f"(() => {{ const el = document.querySelector('[data-pt=\"{n}\"]'); el.scrollIntoView({{ block: 'nearest' }}); const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }})()")
        self.last = (x, y)
        self.app.browser.click(x, y)
        time.sleep(SETTLE)

    def outside(self, panel):
        spot = ".panel-head" if panel else ".flow-doc p, #scroll, .iv-sheet"
        free = self.js(f"""(() => {{
          for (const el of document.querySelectorAll('{spot}')) {{
            const r = el.getBoundingClientRect();
            for (const part of [0.05, 0.5, 0.9, 0.02]) {{
              const at = [r.left + r.width * part, r.top + r.height / 2];
              const hit = document.elementFromPoint(...at);
              if (hit && el.contains(hit)) return at;
            }}
          }}
          return null;
        }})()""")
        assert free, f"no free spot on {spot} to click beside the open menu"
        self.app.browser.click(*free)
        time.sleep(SETTLE)

    def note(self, label, how, problem):
        self.problems.append(f"{label}: {how}: {problem}")

    def expect_open(self, label, n, how):
        s = self.snap(n)
        if s is None:
            return self.note(label, how, "trigger vanished")
        if not s["open"]:
            under = self.js(f"(() => {{ const e = document.elementFromPoint({self.last[0]}, {self.last[1]}); return e ? e.outerHTML.slice(0, 120) : null; }})()")
            self.note(label, how, f"nothing opened (under the pointer: {under})")
        if s["expanded"] != "true":
            self.note(label, how, f"aria-expanded is {s['expanded']} while open")
        if s["chevron"]:
            if s["turned"] != 180:
                self.note(label, how, f"chevron at {s['turned']} deg while open")
            else:
                self.flip[label] = s["moving"]
        return s

    def expect_shut(self, label, n, how, panel):
        s = self.snap(n)
        if s is None:
            return self.note(label, how, "trigger vanished")
        if s["open"]:
            self.note(label, how, "still open")
        if s["expanded"] == "true":
            self.note(label, how, "aria-expanded stayed true")
        if s["chevron"] and s["turned"] != 0:
            self.note(label, how, f"chevron stuck at {s['turned']} deg")
        if panel and not s["panel"]:
            self.note(label, how, "closed the whole settings panel too")

    def pick_current(self):
        return self.js("""(() => {
          const hit = [...document.querySelectorAll('.menu:not(.xp-sheet) button.on, .fmenu .frow.on, .fpop-item.on')].find((b) => b.getBoundingClientRect().height > 0 && !b.closest('.leaving'));
          if (!hit) return null;
          hit.scrollIntoView({ block: 'nearest' });
          const r = hit.getBoundingClientRect();
          return [r.left + r.width / 2, r.top + r.height / 2];
        })()""")

    def covered(self):
        return self.js(f"(() => {{ const e = document.elementFromPoint({self.last[0]}, {self.last[1]}); return Boolean(e && e.closest('[aria-modal=true]')); }})()")

    def trigger(self, label, n, panel):
        self.click_at(n)
        self.expect_open(label, n, "first click")
        modal = self.covered()
        if not modal:
            self.click_at(n)
            self.expect_shut(label, n, "second click on the trigger", panel)
        self.reset(panel)
        self.click_at(n)
        self.expect_open(label, n, "open before Escape")
        self.app.browser.key("Escape")
        time.sleep(SETTLE)
        self.expect_shut(label, n, "Escape", panel)
        self.reset(panel)
        if not modal:
            self.click_at(n)
            self.expect_open(label, n, "open before outside click")
            self.outside(panel)
            self.expect_shut(label, n, "outside click", panel)
            self.reset(panel)
        self.click_at(n)
        spot = self.pick_current()
        if spot:
            self.app.browser.click(*spot)
            time.sleep(SETTLE)
            self.expect_shut(label, n, "picking an item", panel)
        else:
            self.app.browser.key("Escape")
            time.sleep(SETTLE)
        self.reset(panel)

    def reset(self, panel):
        self.js("(() => { closeMenu(); closeFontPop(); closeColourPop(); flowPopClose(); xpClose(); filesClose(); const p = document.getElementById('palette'); if (p && !p.hidden) conceal(p, true); })()")
        time.sleep(0.3)
        if panel and not self.js("Boolean(S.settingsOpen)"):
            self.js(f"openSettings({json.dumps(panel)})")
            time.sleep(0.6)

    def scope(self, scopes, panel=None):
        found = self.js(f"{FIND}({json.dumps(scopes)}, {json.dumps(SKIP)})")
        for n, label in enumerate(found):
            if not self.js(f"!!document.querySelector('[data-pt=\"{n}\"]')"):
                self.js(f"{FIND}({json.dumps(scopes)}, {json.dumps(SKIP)})")
            self.trigger(f"{panel or 'bar'} / {label}", n, panel)
        return found


def test_every_popover_trigger_toggles_and_flips(app):
    app.fresh()
    run = Run(app)
    tried = []
    for part in ("page", "cover", "headings", "contents"):
        app.js(f"openSettings({json.dumps(part)})")
        time.sleep(0.8)
        app.js("document.querySelectorAll('#panel .set-page:not([hidden]) .more-head[aria-expanded=false]').forEach((head) => head.click())")
        time.sleep(0.6)
        tried += run.scope("#panel", part)
    app.js("closeSettings()")
    time.sleep(0.8)
    tried += run.scope("#bar, #fbar, #dock, #statusbar")
    assert len(tried) >= 20, f"expected to find the panel, toolbar and top bar dropdowns, found {len(tried)}: {tried}"
    paper = next((move for label, move in run.flip.items() if label.startswith("page / Paper")), None)
    assert paper, "the Paper dropdown is the reference and its chevron must flip"
    for label, move in run.flip.items():
        if move != paper:
            run.problems.append(f"{label}: chevron animates as {move}, Paper animates as {paper}")
    print(f"     {len(tried)} triggers: " + "; ".join(tried))
    assert not run.problems, "\n        " + "\n        ".join(run.problems)


def main():
    app = App()
    started = time.time()
    try:
        test_every_popover_trigger_toggles_and_flips(app)
        print(f"  pass  every_popover_trigger_toggles_and_flips  ({time.time() - started:.1f}s)")
    except AssertionError as error:
        print(f"  FAIL  every_popover_trigger_toggles_and_flips  {error}")
        sys.exit(1)
    finally:
        app.close()


if __name__ == "__main__":
    main()

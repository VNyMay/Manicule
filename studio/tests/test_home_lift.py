import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check  # noqa: E402

CARDS = "[...document.querySelectorAll('.home-desk, #recent button.stacked')]"
LOOK = """((n) => {
  const card = %s[n];
  const stack = card.querySelector('.home-stack');
  const page = stack.querySelector(':scope > .home-sheet').getBoundingClientRect();
  const under = getComputedStyle(stack, '::before');
  const ribbon = stack.querySelector('.home-ribbon');
  const tail = ribbon && getComputedStyle(ribbon).display !== 'none' ? ribbon.getBoundingClientRect() : null;
  return {
    single: stack.dataset.edges === '0',
    left: under.content !== 'none' && under.boxShadow !== 'none' && Number(under.opacity) > 0,
    lifted: stack.getBoundingClientRect().bottom - page.bottom,
    loose: tail && tail.width ? tail.top - page.bottom : -99,
  };
})(%%d)""" % CARDS


def main():
    app = App()
    failed = 0
    try:
        app.fresh()
        page = app.essays / "One page.txt"
        page.write_text("title: One page\ncontents: no\ncover: no\n---\n# Rivers\n\nWater finds the easiest way down.\n", encoding="utf-8")
        app.js("openPath(" + json.dumps(str(page)) + "); 0")
        app.wait("S.source.includes('easiest way')", 30, "the page")
        app.settled(60)
        app.js("goHome(); 0")
        app.wait("document.documentElement.classList.contains('home') && !!document.querySelector('.home-new .home-sheet')", 30, "Home")
        time.sleep(3)
        singles = 0
        for n in range(app.js(f"{CARDS}.length")):
            x, y = app.js(f"(() => {{ const r = {CARDS}[{n}].querySelector('.home-stack').getBoundingClientRect(); return [r.left + r.width * 0.6, r.top + r.height * 0.4]; }})()")
            app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
            time.sleep(1.4)
            look = app.js(LOOK % n)
            if not look["single"]:
                continue
            singles += 1
            check(look["lifted"] > 4, f"card {n} should lift under the mouse: {look}")
            check(not look["left"], f"card {n} must not leave its outline behind when it lifts: {look}")
            check(look["loose"] < 0, f"card {n} must keep its ribbon when it lifts: {look}")
        check(singles >= 2, f"New document and the one page essay should both be tried: {singles}")
        check(app.errors() == "[]", f"page errors: {app.errors()}")
        print("  pass  a lifted page takes its outline and ribbon with it", flush=True)
    except Exception as error:
        failed = 1
        print(f"  FAIL  a lifted page takes its outline and ribbon with it  {error}", flush=True)
    finally:
        app.close()
    print(f"{failed} failed", flush=True)
    sys.exit(failed)


if __name__ == "__main__":
    main()

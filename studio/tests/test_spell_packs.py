import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from e2e import App, check, right_click  # noqa: E402

STUDIO = Path(__file__).resolve().parent.parent
CACHE = Path(tempfile.gettempdir()) / "manicule-test-dictionaries"
LANGS = ("fr", "es", "de", "nl")
HARNESS = r"""
const fs = require('fs');
const vm = require('vm');
const [worker, file, lang, ...words] = process.argv.slice(2);
const replies = [];
const context = {
  self: { postMessage: (data) => replies.push(data) },
  fetch: async () => {
    const data = fs.readFileSync(file);
    return { ok: true, arrayBuffer: async () => data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength) };
  },
  TextEncoder, TextDecoder, URL, console, Date, setTimeout,
};
vm.createContext(context);
global.gc();
const base = process.memoryUsage().heapUsed + process.memoryUsage().arrayBuffers;
vm.runInContext(fs.readFileSync(worker, 'utf8'), context);
(async () => {
  const started = Date.now();
  await context.self.onmessage({ data: { kind: 'check', id: 1, lang, words: words.slice(0, 1) } });
  const first = Date.now() - started;
  global.gc();
  const memory = (process.memoryUsage().heapUsed + process.memoryUsage().arrayBuffers - base) / 1e6;
  const at = replies.length;
  await context.self.onmessage({ data: { kind: 'check', id: 2, lang, words } });
  const answer = replies[at].words;
  let seen = -1;
  while (seen !== replies.length) {
    seen = replies.length;
    await new Promise((done) => setTimeout(done, 150));
  }
  replies.slice(at + 1).filter((item) => item.kind === 'fixes').forEach((item) => Object.entries(item.words).forEach(([word, list]) => {
    if (answer[word]) answer[word].gb = list;
  }));
  process.stdout.write(JSON.stringify({ first, memory, words: answer }));
})();
"""


def fetched(lang, part):
    CACHE.mkdir(parents=True, exist_ok=True)
    target = CACHE / f"{lang}.{part}"
    if not target.is_file() or not target.stat().st_size:
        request = urllib.request.Request(f"https://cdn.jsdelivr.net/npm/dictionary-{lang}@latest/index.{part}", headers={"User-Agent": "Manicule"})
        with urllib.request.urlopen(request, timeout=30) as response:
            target.write_bytes(response.read())
    return target


def packed(lang):
    target = CACHE / f"{lang}.words"
    packer = STUDIO / "vendor" / "spell-pack.cjs"
    if target.is_file() and target.stat().st_mtime >= packer.stat().st_mtime:
        return target
    aff, dic = fetched(lang, "aff"), fetched(lang, "dic")
    subprocess.run([shutil.which("node"), str(packer), str(aff), str(dic), str(target)], check=True, capture_output=True, timeout=300)
    return target


def run_worker(lang, words):
    script = CACHE / "harness.cjs"
    script.write_text(HARNESS, encoding="utf-8")
    done = subprocess.run(
        [shutil.which("node"), "--expose-gc", str(script), str(STUDIO / "vendor" / "spell.js"), str(packed(lang)), lang, *words],
        check=True,
        capture_output=True,
        timeout=120,
    )
    return json.loads(done.stdout.decode("utf-8"))


def test_every_language_pack_is_small_and_quick(app):
    for lang in LANGS:
        size = packed(lang).stat().st_size / 1e6
        check(size < 12, f"the {lang} word list should stay compact: {size:.1f} MB")
        result = run_worker(lang, ["xqzwv"])
        check(result["memory"] < 60, f"the {lang} checker should use under 60 MB: {result['memory']:.1f} MB")
        check(result["first"] < 1000, f"the first {lang} check should answer within a second: {result['first']} ms")


def test_french_verdicts_and_suggestions_are_right(app):
    words = ["maison", "étaient", "l'école", "L'homme", "qu’il", "cœur", "MAISON", "aujourd’hui", "maisonn", "ecole", "developpement", "grandd"]
    verdicts = run_worker("fr", words)["words"]
    for word in words[:8]:
        check(verdicts[word]["ok"], f"{word} is French and must not be marked: {verdicts[word]}")
    expect = {"maisonn": "maison", "ecole": "école", "developpement": "développement", "grandd": "grand"}
    for word, best in expect.items():
        check(not verdicts[word]["ok"], f"{word} should be marked")
        check((verdicts[word]["gb"] or [None])[0] == best, f"{word} should suggest {best} first: {verdicts[word]['gb']}")


def test_other_languages_suggest_the_obvious_word(app):
    cases = {"es": {"casaa": "casa", "cancion": "canción", "nino": "niño"}, "de": {"Hauss": "Haus", "Strasse": "Straße"}, "nl": {"huiss": "huis", "nederland": "Nederland"}}
    for lang, expect in cases.items():
        verdicts = run_worker(lang, list(expect))["words"]
        for word, best in expect.items():
            check((verdicts[word]["gb"] or [None])[0] == best, f"{lang}: {word} should suggest {best} first: {verdicts[word]['gb']}")
            check(not any(item.startswith("-") or item.endswith("-") for item in verdicts[word]["gb"] or []), f"{lang}: suggestions must be whole words: {verdicts[word]['gb']}")


def worker_heap(app):
    browser = app.browser
    browser.counter += 1
    ident = browser.counter
    browser.socket.send(json.dumps({"id": ident, "method": "Target.setAutoAttach", "params": {"autoAttach": True, "waitForDebuggerOnStart": False, "flatten": True}, "sessionId": browser.target}))
    session = None
    deadline = time.time() + 8
    while time.time() < deadline and not session:
        try:
            reply = json.loads(browser.socket.recv(timeout=2))
        except Exception:
            break
        info = reply.get("params", {}).get("targetInfo", {})
        if reply.get("method") == "Target.attachedToTarget" and "spell.js" in info.get("url", ""):
            session = reply["params"]["sessionId"]
    if not session:
        return None
    page = browser.target
    browser.target = session
    try:
        browser.send("HeapProfiler.collectGarbage")
        usage = browser.send("Runtime.getHeapUsage")
    finally:
        browser.target = page
    return (usage.get("usedSize", 0) + usage.get("backingStorageSize", 0)) / 1e6


def test_a_french_document_is_checked_in_the_app(app):
    folder = app.data / "dictionaries"
    folder.mkdir(parents=True, exist_ok=True)
    for part in ("aff", "dic", "words"):
        source = packed("fr") if part == "words" else fetched("fr", part)
        shutil.copy(source, folder / f"fr.{part}")
    app.fresh()
    app.js("localStorage.setItem('studio.smart', '0'); setHeader('language', 'fr'); 0")
    app.settled(60)
    app.caret_to_paragraph("Newcomen")
    app.browser.key("Enter")
    app.browser.type("La maisonn est belle ")
    time.sleep(0.4)
    started = time.time()
    app.wait("SPELL.lang === 'fr' && !spellBusy() && [...document.querySelectorAll('.flow-doc .sp-miss')].some((el) => el.textContent === 'maisonn')", 30, "the French mark")
    took = time.time() - started
    marks = app.js("[...document.querySelectorAll('.flow-doc .sp-miss')].map((el) => el.textContent)")
    for word in ("La", "est", "belle"):
        check(word not in marks, f"{word} is French and must not be marked: {marks}")
    check(took < 3, f"the French check should answer quickly once the list is on disk: {took:.1f} s")
    at = app.js("(() => { const el = [...document.querySelectorAll('.flow-doc .sp-miss')].find((node) => node.textContent === 'maisonn'); el.scrollIntoView({ block: 'center' }); const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    app.browser.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": at[0], "y": at[1]})
    time.sleep(0.5)
    right_click(app, *at)
    app.wait("!!document.querySelector('.menu.ctx-menu')", 5, "the right-click menu")
    shown = app.js("[...document.querySelectorAll('.menu.ctx-menu .menu-label')].map((el) => el.textContent)")
    check("maison" in shown, f"the menu should offer maison: {shown}")
    app.browser.key("Escape")
    heap = worker_heap(app)
    if heap is not None:
        check(heap < 60, f"the spelling worker should stay under 60 MB with French loaded: {heap:.1f} MB")
        print(f"        worker heap with French: {heap:.1f} MB", flush=True)
    app.js("setHeader('language', ''); 0")
    app.settled(60)


TESTS = [
    test_every_language_pack_is_small_and_quick,
    test_french_verdicts_and_suggestions_are_right,
    test_other_languages_suggest_the_obvious_word,
    test_a_french_document_is_checked_in_the_app,
]


def main():
    app = App()
    failed = 0
    try:
        for test in TESTS:
            began = time.time()
            try:
                test(app)
                print(f"  pass  {test.__name__}  ({time.time() - began:.1f}s)", flush=True)
            except Exception as error:
                failed += 1
                print(f"  FAIL  {test.__name__}  {error}", flush=True)
    finally:
        app.close()
    print(f"{len(TESTS) - failed} passed, {failed} failed", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent

DUMP = r"""
const fs = require('fs');
const vm = require('vm');
const out = [];
const ctx = { console, BLOCKS: {}, ICONS: {}, TEMPLATES: [], PANELS: {}, SHARED: {} };
ctx.window = ctx;
ctx.document = { querySelector: () => null, querySelectorAll: () => [], createElement: () => ({ style: {} }), addEventListener: () => {} };
ctx.addEventListener = () => {};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync('kits.js', 'utf8') + ';this.kitChoiceValue = typeof kitChoiceValue === "function" ? kitChoiceValue : null;', ctx);
const real = ctx.registerKit;
ctx.registerKit = (spec) => {
  spec.kinds.forEach((kit) => {
    const lines = kit.template || [];
    const cut = lines.indexOf('---');
    lines.slice(1, cut < 0 ? 0 : cut).forEach((row) => {
      const at = row.indexOf(':');
      const key = row.slice(0, at).trim();
      const value = row.slice(at + 1).trim();
      const option = (kit.options || []).find((item) => item.key === key && item.type === 'choice');
      if (!option) return;
      const shown = ctx.kitChoiceValue ? ctx.kitChoiceValue(option.choices, value) : value;
      out.push({ kind: kit.kind, key, value, shown, values: option.choices.map((choice) => choice[0]) });
    });
  });
  try { real(spec); } catch (error) {}
};
fs.readdirSync('.').filter((name) => /^kit-.*\.js$/.test(name)).forEach((name) => {
  try { vm.runInContext(fs.readFileSync(name, 'utf8'), ctx, { filename: name }); } catch (error) {}
});
process.stdout.write(JSON.stringify(out));
"""


def check(ok, message):
    if not ok:
        raise AssertionError(message)


def choices():
    done = subprocess.run(
        ["node", "-e", DUMP],
        cwd=ROOT / "studio",
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(done.stdout)


def test_every_starter_choice_lights_a_button():
    rows = choices()
    check(len(rows) > 10, f"expected many starter choices, found {len(rows)}")
    wrong = [f"{row['kind']} {row['key']}: {row['value']}" for row in rows if row["shown"] not in row["values"]]
    check(not wrong, f"a starter sets a choice the options panel cannot show as picked: {wrong[:12]}")


def test_choice_reads_the_default_by_name_and_any_case():
    rows = choices()
    sorting = [row for row in rows if row["kind"] == "sorting" and row["key"] == "algorithm"]
    check(sorting and sorting[0]["shown"] == "", f"'algorithm: bubble' should light Bubble: {sorting}")


TESTS = [test_every_starter_choice_lights_a_button, test_choice_reads_the_default_by_name_and_any_case]


def main():
    failed = 0
    for test in TESTS:
        name = test.__name__.removeprefix("test_")
        try:
            test()
            print(f"  pass  {name}", flush=True)
        except AssertionError as error:
            failed += 1
            print(f"  FAIL  {name}  {error}", flush=True)
    print(f"{'FAILED' if failed else 'OK'}: {failed} failing", flush=True)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

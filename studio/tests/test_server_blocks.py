import json
import subprocess
import sys
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1]

SCRIPT = r"""
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const studio = process.argv[1];
const context = vm.createContext({ console, PANELS: {}, ICON_SET: undefined, S: { labels: {}, source: '' } });
['blocks.js', 'kits.js', 'rowkinds.js', ...fs.readdirSync(studio).filter((name) => /^kit-.*\.js$/.test(name)).sort()].forEach((name) => vm.runInContext(fs.readFileSync(path.join(studio, name), 'utf8'), context, { filename: name }));
const flow = fs.readFileSync(path.join(studio, 'flow-blocks.js'), 'utf8');
const start = flow.indexOf('function flowWithId(');
const end = flow.indexOf('\nfunction ', start + 10);
vm.runInContext(`const FLOW_DIRECTIVE = /^:::\\s*([A-Za-z][\\w-]*)\\s*(.*?)\\s*$/;\n${flow.slice(start, end)}`, context, { filename: 'flow-blocks.js' });
const run = (code) => vm.runInContext(code, context);
const out = {};
const trip = (name, args, key, value) => run(`(() => { const lines = serializeBlock({ kind: 'block', name: '${name}', args: '${args}', rows: [{ key: '${key}', value: '${value}' }], body: [], closed: true }); const back = parseBlock('block', lines); return { lines, rows: back.rows.map((row) => [row.key, row.value]), body: back.body }; })()`);
out.trip = trip('code', 'python', 'numbers', 'yes');
out.tripRun = trip('run', 'Shell', 'caption', 'Output.');
out.parsed = run(`serializeBlock(parseBlock('block', [':::code python', 'numbers: yes', '---', ':::']))`);
out.full = run(`serializeBlock(parseBlock('code', [':::code python', 'numbers: yes', '---', 'print(1)', ':::']))`);
out.codeId = run(`flowWithId([':::code python', 'print(1)', ':::'])`);
out.runId = run(`flowWithId([':::run Shell', '$ ls', ':::'])`);
out.codeOptions = run(`flowWithId([':::code python', 'caption: Hello world.', '---', 'print(1)', ':::'])`);
out.figureId = run(`flowWithId([':::chart', 'caption: Sales by month.', '---', 'A: 1', ':::'])`);
console.log(JSON.stringify(out));
"""


def main():
    done = subprocess.run(["node", "-e", SCRIPT, str(STUDIO)], capture_output=True, text=True, encoding="utf-8")
    if done.returncode:
        print(done.stderr[-2000:])
        sys.exit(1)
    seen = json.loads(done.stdout.strip().splitlines()[-1])
    failures = []
    if seen["trip"]["rows"] != [["numbers", "yes"]] or seen["trip"]["body"]:
        failures.append(f"an empty code block lost its options to the code body: {seen['trip']}")
    if seen["tripRun"]["rows"] != [["caption", "Output."]] or seen["tripRun"]["body"]:
        failures.append(f"an empty terminal block lost its options to the output: {seen['tripRun']}")
    if seen["parsed"] != [":::code python", "numbers: yes", "---", ":::"]:
        failures.append(f"an empty code block read from a file lost the line that keeps its options: {seen['parsed']}")
    if seen["full"] != [":::code python", "numbers: yes", "---", "print(1)", ":::"]:
        failures.append(f"a filled code block changed on a round trip: {seen['full']}")
    for key in ("codeId", "runId"):
        if any(line.startswith("id:") for line in seen[key]):
            failures.append(f"an automatic id landed in a block body, where it prints as text: {seen[key]}")
    ids = [index for index, line in enumerate(seen["codeOptions"]) if line.startswith("id:")]
    if ids and ids[0] > seen["codeOptions"].index("---"):
        failures.append(f"an automatic id must stay with the options: {seen['codeOptions']}")
    if not any(line.startswith("id:") for line in seen["figureId"]):
        failures.append(f"a chart should still get an automatic id: {seen['figureId']}")
    if failures:
        print("\n".join(failures))
        sys.exit(1)
    print("OK: block options survive a round trip and automatic ids stay out of code")


if __name__ == "__main__":
    main()

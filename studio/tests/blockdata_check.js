const fs = require('fs');
const path = require('path');
const vm = require('vm');

const STUDIO = path.resolve(__dirname, '..');
const context = vm.createContext({ console, PANELS: {}, ICON_SET: undefined });
const files = ['blocks.js', 'kits.js', 'rowkinds.js', ...fs.readdirSync(STUDIO).filter((name) => /^kit-.*\.js$/.test(name) && name !== 'kit-bundle.js').sort()];
const load = (name) => vm.runInContext(fs.readFileSync(path.join(STUDIO, name), 'utf8'), context, { filename: name });
files.forEach(load);
vm.runInContext('const CAPTION_HOME = {}; function rowGet(model, key, fallback = "") { const row = model.rows.find((item) => item.key === key); return row ? row.value : fallback; } function rowSet(model, key, value) { const at = model.rows.findIndex((row) => row.key === key); if (value === "" || value === null || value === undefined) { if (at >= 0) model.rows.splice(at, 1); return; } if (at >= 0) model.rows[at].value = String(value); else model.rows.push({ key, value: String(value) }); }', context);
vm.runInContext(fs.readFileSync(path.join(STUDIO, 'controls.js'), 'utf8').match(/^function pipeRule[\s\S]*?^}/m)[0], context);
load('blockdata.js');

const run = (code) => vm.runInContext(code, context);
const report = run(`(() => {
  const out = [];
  const seen = new Set();
  const clone = (lines) => lines.slice();
  TEMPLATES.filter((item) => item.lines && dataKnown(item.kind)).forEach((template) => {
    const kind = template.kind;
    const key = template.lines.join('\\n');
    if (seen.has(key)) return;
    seen.add(key);
    const start = parseBlock(kind, template.lines);
    const before = serializeBlock(parseBlock(kind, template.lines));
    const made = dataOpen(kind, start);
    if (!made) {
      out.push({ kind, view: '', closed: true });
      return;
    }
    const entry = { kind, view: made.editor.view, source: clone(start.body), canon: DATA_ORIGIN.get(made.state).canon };
    dataSave(made, start);
    entry.same = serializeBlock(start).join('\\n') === before.join('\\n');
    entry.raw = made.editor.view === 'list' ? made.state.filter((item) => item.type === 'raw' && !item.quiet).map((item) => item.text) : [];
    const lossy = (lines) => lines.map(lineKey).filter(Boolean).sort().join('|');
    entry.whole = lossy(entry.source) === lossy(entry.canon);
    const target = parseBlock(kind, template.lines);
    const edit = dataOpen(kind, target);
    const words = ['zq'];
    let touched = false;
    const { editor, state } = edit;
    if (editor.view === 'list') {
      const item = [...state].reverse().find((one) => one.type !== 'raw' && editor.spec.types[one.type] && editor.spec.types[one.type].fields.some((field) => field.key && !field.kind));
      if (item) {
        const field = editor.spec.types[item.type].fields.find((one) => one.key && !one.kind);
        item[field.key] = String(item[field.key] || '') + (field.number || /\\d$/.test(item[field.key]) ? '7' : 'zq');
        touched = true;
      }
    } else if (editor.view === 'grid') {
      const row = state.rows[state.rows.length - 1];
      const at = row.findIndex((cell, index) => index && String(cell).trim());
      if (at > 0) {
        row[at] = String(row[at]) + '7';
        touched = true;
      }
    }
    if (touched) {
      const old = clone(target.body);
      dataSave(edit, target);
      entry.changed = target.body.filter((line, index) => line !== old[index]).length;
      entry.length = [old.length, target.body.length];
      entry.edited = clone(target.body);
    }
    out.push(entry);
  });
  return out;
})()`);
process.stdout.write(JSON.stringify(report));

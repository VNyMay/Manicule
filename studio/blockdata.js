const lineKey = (text) => String(text ?? '').replace(/\s+/g, '').toLowerCase();
const lineBlank = (text) => !String(text ?? '').trim();
const cellText = (value) => String(value ?? '').replace(/\s*\n\s*/g, ' ').trim();

function linePairs(a, b, same) {
  const head = [];
  let start = 0;
  while (start < a.length && start < b.length && same(a[start], b[start])) {
    head.push([start, start]);
    start += 1;
  }
  const tail = [];
  let endA = a.length;
  let endB = b.length;
  while (endA > start && endB > start && same(a[endA - 1], b[endB - 1])) {
    endA -= 1;
    endB -= 1;
    tail.unshift([endA, endB]);
  }
  const n = endA - start;
  const m = endB - start;
  if (!n || !m || n * m > 4e6) return head.concat(tail);
  const width = m + 1;
  const best = new Uint32Array((n + 1) * width);
  for (let i = n - 1; i >= 0; i -= 1) {
    for (let j = m - 1; j >= 0; j -= 1) {
      best[i * width + j] = same(a[start + i], b[start + j]) ? best[(i + 1) * width + j + 1] + 1 : Math.max(best[(i + 1) * width + j], best[i * width + j + 1]);
    }
  }
  const middle = [];
  let i = 0;
  let j = 0;
  while (i < n && j < m) {
    if (same(a[start + i], b[start + j])) {
      middle.push([start + i, start + j]);
      i += 1;
      j += 1;
    } else if (best[(i + 1) * width + j] >= best[i * width + j + 1]) i += 1;
    else j += 1;
  }
  return head.concat(middle, tail);
}

function lineGroups(source, canon) {
  const groups = [];
  let atSource = 0;
  let atCanon = 0;
  let lead = [];
  const between = (toSource, toCanon) => {
    const kept = source.slice(atSource, toSource);
    if (toCanon === atCanon) {
      lead = lead.concat(kept);
      return;
    }
    const solid = kept.filter((line) => !lineBlank(line));
    if (solid.length === toCanon - atCanon) {
      let index = atCanon;
      kept.forEach((line) => {
        if (lineBlank(line)) {
          lead.push(line);
          return;
        }
        groups.push({ lead, source: [line], from: index, to: index + 1 });
        lead = [];
        index += 1;
      });
      return;
    }
    groups.push({ lead, source: kept, from: atCanon, to: toCanon });
    lead = [];
  };
  linePairs(source, canon, (a, b) => lineKey(a) === lineKey(b)).forEach(([left, right]) => {
    between(left, right);
    groups.push({ lead, source: [source[left]], from: right, to: right + 1 });
    lead = [];
    atSource = left + 1;
    atCanon = right + 1;
  });
  between(source.length, canon.length);
  return { groups, tail: lead };
}

function linesPatch(source, canon, next) {
  if (canon.length === next.length && canon.every((line, index) => line === next[index])) return source.slice();
  const { groups, tail } = lineGroups(source, canon);
  const pairs = linePairs(canon, next, (a, b) => a === b);
  const toNext = new Map(pairs);
  const start = new Map();
  const inside = new Set();
  groups.forEach((group) => {
    const first = toNext.get(group.from);
    if (first === undefined) return;
    for (let k = group.from; k < group.to; k += 1) if (toNext.get(k) !== first + k - group.from) return;
    start.set(first, group);
    for (let k = group.from + 1; k < group.to; k += 1) inside.add(toNext.get(k));
  });
  const leads = new Map();
  const single = new Map(groups.filter((group) => group.to === group.from + 1).map((group) => [group.from, group]));
  let lastCanon = 0;
  let lastNext = 0;
  [...pairs, [canon.length, next.length]].forEach(([c, n]) => {
    if (c - lastCanon === n - lastNext) {
      for (let k = 0; k < c - lastCanon; k += 1) {
        const group = single.get(lastCanon + k);
        if (group && group.lead.length) leads.set(lastNext + k, group.lead);
      }
    }
    lastCanon = c + 1;
    lastNext = n + 1;
  });
  const out = [];
  next.forEach((line, index) => {
    if (inside.has(index)) return;
    const group = start.get(index);
    if (group) out.push(...group.lead, ...group.source);
    else out.push(...(leads.get(index) || []), line);
  });
  return out.concat(tail);
}

const DATA_KINDS = {};
const DATA_ORIGIN = new WeakMap();

function dataRow(line, spec) {
  const text = line.trim();
  if (spec.lead === '|') {
    const cells = text.replace(/^\|/, '').replace(/(?<!\\)\|$/, '').split(/(?<!\\)\|/).map((cell) => cell.trim());
    return [cells[0], ...cells.slice(1)];
  }
  const at = text.indexOf(':');
  if (at < 0) return spec.nameless ? ['', ...dataCells(text, spec.sep)] : null;
  if (spec.nameless && !/[^\d\s,.\-]/.test(text.slice(0, at))) return null;
  return [text.slice(0, at).trim(), ...dataCells(text.slice(at + 1).trim(), spec.sep)];
}

function dataCells(text, sep) {
  if (!text) return [];
  if (sep === ',' && !text.includes(',') && /^\S+(\s+[-+]?[\d.]+){2,}$/.test(text)) return null;
  return text.split(sep === '|' ? /(?<!\\)\|/ : sep).map((cell) => cell.trim());
}

function dataNames(text) {
  return String(text || '').split(/\s*[,|\u060c]\s*/).map((name) => name.trim()).filter(Boolean);
}

function dataLine(name, cells, spec) {
  const kept = cells.map((cell) => cellText(cell));
  while (kept.length && !kept[kept.length - 1]) kept.pop();
  if (!cellText(name) && !kept.length) return '';
  const filled = kept.map((cell) => cell || spec.gap || '');
  const body = filled.join(spec.join || `${spec.sep} `);
  if (spec.lead === '|') return [cellText(name), ...filled].join(' | ');
  if (!cellText(name) && spec.nameless) return body;
  return `${cellText(name)}: ${body}`.trimEnd();
}

function acrossKind(options) {
  const spec = { across: true, lead: ':', sep: ',', first: '', option: '', names: '', base: 'Column', row: 'Row', col: 'Column', gap: '', lockFirst: !options.firstFrom, ...options };
  return {
    view: 'grid',
    spec,
    read(lines, model) {
      const given = spec.option ? dataNames(model && rowRead(model, spec.option)) : [];
      const fallback = dataNames(spec.names);
      const rows = [];
      for (const line of lines) {
        if (lineBlank(line)) continue;
        if (/^\s*(%%|\/\/)/.test(line)) {
          rows.push(Object.assign([line], { note: true }));
          continue;
        }
        if (spec.sections && !/^\s/.test(line) && /:\s*$/.test(line)) {
          rows.push(Object.assign([line.trim().slice(0, -1).trim()], { section: true }));
          continue;
        }
        if (spec.sections && !rows.some((row) => row.section)) return null;
        const row = dataRow(line, spec);
        if (!row || row.includes(null)) return null;
        rows.push(row);
      }
      const plain = rows.filter((row) => !row.note && !row.section);
      const names = given.length ? given : fallback;
      const width = Math.max(1, names.length, ...plain.map((row) => row.length - 1));
      const lead = (spec.firstFrom && model && rowRead(model, spec.firstFrom)) || spec.first;
      const head = [lead];
      for (let c = 0; c < width; c += 1) head.push(names[c] || (spec.option || spec.names ? '' : `${spec.base} ${c + 1}`));
      plain.forEach((row) => {
        while (row.length < width + 1) row.push('');
      });
      return { rows: [head, ...rows], was: head.slice(1).join('\n'), lead };
    },
    write(state) {
      return state.rows.slice(1).map((row) => {
        if (row.note) return row[0];
        if (row.section) return `${cellText(row[0])}:`;
        const line = dataLine(row[0], row.slice(1), spec);
        return line && spec.sections ? `  ${line}` : line;
      }).filter((line) => line);
    },
    sync(state, model) {
      const head = state.rows[0];
      if (spec.firstFrom && head[0] !== state.lead) {
        state.lead = head[0];
        rowSet(model, spec.firstFrom, cellText(head[0]));
      }
      if (!spec.option) return;
      const names = head.slice(1);
      if (names.join('\n') === state.was) return;
      state.was = names.join('\n');
      const out = names.map((name) => cellText(name).replace(/[,|]/g, ' ').trim());
      while (out.length && !out[out.length - 1]) out.pop();
      rowSet(model, spec.option, out.join(', '));
    },
  };
}

function downKind(options) {
  const spec = { lead: ':', sep: ',', name: 'Group', row: 'Value', col: 'Group', gap: '', first: null, lockFirst: Boolean(options.first), ...options };
  return {
    view: 'grid',
    spec,
    read(lines, model) {
      const columns = [];
      for (const line of lines) {
        if (lineBlank(line)) continue;
        if (/^\s*(%%|\/\/)/.test(line)) return null;
        const row = dataRow(line, spec);
        if (!row || row.includes(null)) return null;
        columns.push(row);
      }
      if (spec.nameless && columns.filter((column) => !column[0]).length > 1) return null;
      if (!columns.length) columns.push(['', '']);
      const points = spec.first ? dataNames(model && rowRead(model, spec.first.option)) : [];
      const height = Math.max(1, points.length, ...columns.map((column) => column.length - 1));
      const rows = [];
      for (let r = 0; r <= height; r += 1) {
        const row = columns.map((column) => (r === 0 ? column[0] : column[r] ?? ''));
        if (spec.first) row.unshift(r === 0 ? spec.first.label : points[r - 1] || '');
        rows.push(row);
      }
      return { rows, was: points.join('\n') };
    },
    write(state) {
      const from = spec.first ? 1 : 0;
      const width = Math.max(0, ...state.rows.map((row) => row.length));
      const out = [];
      for (let c = from; c < width; c += 1) {
        const cells = state.rows.slice(1).map((row) => row[c]);
        const line = dataLine(state.rows[0][c], spec.gap || spec.keep ? cells : cells.filter((cell) => cellText(cell)), spec);
        if (line) out.push(line);
      }
      return out;
    },
    sync(state, model) {
      if (!spec.first) return;
      const names = state.rows.slice(1).map((row) => cellText(row[0]).replace(/[,|]/g, ' ').trim());
      while (names.length && !names[names.length - 1]) names.pop();
      if (names.join('\n') === state.was) return;
      state.was = names.join('\n');
      rowSet(model, spec.first.option, names.join(', '));
    },
  };
}

function rowRead(model, key) {
  const row = model.rows.find((item) => item.key === key);
  return row && row.value !== undefined ? row.value : '';
}

function pipesKind(base, more = {}) {
  return {
    view: 'grid',
    spec: { row: 'Row', col: 'Column', ...more },
    read(lines) {
      const rows = base.read.call(base, lines);
      return rows ? { rows } : null;
    },
    write: (state) => base.write.call(base, state.rows),
  };
}

function lineKind({ types, add, sample, outline = false, unit = 2, blank = null }) {
  const names = Object.keys(types);
  Object.values(types).forEach((type) => {
    if (type.fields) return;
    type.fields = [];
  });
  return {
    outline,
    types,
    add,
    sample,
    blank: (type, prev, items) => {
      const made = blank ? blank(type, prev, items) : null;
      if (made) return made;
      const shape = types[type] || types[names[0]];
      const item = { type, depth: shape.depth || 0 };
      shape.fields.forEach((field) => {
        if (field.key) item[field.key] = field.start !== undefined ? field.start : field.kind === 'check' ? false : field.kind === 'choice' ? field.choices[0][0] : '';
      });
      return item;
    },
    read(lines) {
      const items = [];
      const widths = [];
      const steps = [];
      lines.forEach((line) => {
        if (lineBlank(line)) return;
        let depth = 0;
        if (outline) {
          const indent = rowIndent(line);
          while (widths.length && indent < widths[widths.length - 1]) widths.pop();
          if (!widths.length || indent > widths[widths.length - 1]) {
            if (widths.length) steps.push(indent - widths[widths.length - 1]);
            widths.push(indent);
          }
          depth = widths.length - 1;
        }
        if (rowComment(line)) {
          items.push(rowRaw(outline ? line.trim() : line, depth));
          return;
        }
        const text = line.trim();
        for (const type of names) {
          if (outline && types[type].at !== undefined && types[type].at !== depth) continue;
          const found = types[type].parse(text, line);
          if (!found) continue;
          const item = { type, depth: outline ? depth : types[type].depth || 0, ...found };
          if (lineKey(types[type].build(item)) !== lineKey(text)) continue;
          items.push(item);
          return;
        }
        items.push(rowRaw(outline ? text : line, depth));
      });
      items.meta = { unit: steps.length ? Math.max(1, Math.min(...steps)) : unit };
      return items;
    },
    write(items) {
      const pad = ' '.repeat((items.meta && items.meta.unit) || unit);
      return items.map((item) => {
        const text = types[item.type] ? types[item.type].build(item) : item.text;
        if (outline) return `${pad.repeat(Math.max(0, item.depth || 0))}${String(text).trim()}`;
        const shape = types[item.type];
        return shape && shape.indent ? `${shape.indent}${String(text).trimEnd()}` : String(text).trimEnd();
      });
    },
  };
}

const TEXT = (key, label, more = {}) => ({ key, label, grow: 2, ...more });
const COUNT = (key, label, more = {}) => ({ key, label, size: 's', number: true, ...more });
const PICK = (key, label, choices, more = {}) => ({ key, label, kind: 'choice', choices, size: 'm', ...more });
const ADD = (...pairs) => pairs.map(([type, label]) => ({ type, label }));
const match = (pattern, keys) => (text) => {
  const found = text.match(pattern);
  return found ? Object.fromEntries(keys.map((key, index) => [key, (found[index + 1] ?? '').trim()])) : null;
};
const NUMBER = String.raw`[-+\u2212]?\d*\.?\d+`;

Object.assign(ROW_KINDS, {
  gantt: lineKind({
    types: {
      section: { cls: 'heading', fields: [{ key: 'name', placeholder: 'Section', grow: 1 }], parse: match(/^section\s+(.*)$/i, ['name']), build: (item) => `section ${item.name.trim()}` },
      mark: { fields: [TEXT('name', 'Milestone', { placeholder: 'Milestone', grow: 3 }), { sep: 'at' }, { key: 'at', placeholder: '10', size: 'm' }], parse: match(/^(.+?)\s*:\s*milestone\s+(\S+)$/i, ['name', 'at']), build: (item) => `${item.name.trim()}: milestone ${item.at.trim()}` },
      after: { fields: [TEXT('name', 'Task', { placeholder: 'Task', grow: 3 }), { sep: 'after' }, { key: 'dep', placeholder: 'Task', grow: 2 }, { sep: 'for' }, { key: 'long', placeholder: '1', size: 'xs' }], parse: match(/^(.+?)\s*:\s*after\s+(.+?)\s*,\s*(\d+)$/i, ['name', 'dep', 'long']), build: (item) => `${item.name.trim()}: after ${item.dep.trim()}, ${item.long.trim() || 1}` },
      item: { fields: [TEXT('name', 'Task', { grow: 4 }), { key: 'from', label: 'Start', size: 's' }, { key: 'to', label: 'End', size: 's', optional: true }], parse: match(/^(.+?)\s*:\s*([^\s:,-]+)(?:\s*-\s*([^\s:,-]+))?$/, ['name', 'from', 'to']), build: (item) => `${item.name.trim()}: ${item.from.trim()}${item.to.trim() ? `-${item.to.trim()}` : ''}` },
    },
    add: ADD(['item', 'Task'], ['after', 'Task after another'], ['mark', 'Milestone'], ['section', 'Section']),
    sample: { type: 'item', name: 'Review', from: '10', to: '11' },
  }),
  rangebar: lineKind({
    types: { item: { fields: [TEXT('name', 'Label', { grow: 3 }), COUNT('from', 'From', { size: 'm' }), COUNT('to', 'To', { size: 'm' })], parse: match(new RegExp(`^(.+?)\\s*:\\s*(${NUMBER})\\s*(?:to)\\s*(${NUMBER})$`, 'i'), ['name', 'from', 'to']), build: (item) => `${item.name.trim()}: ${item.from.trim()} to ${item.to.trim()}` } },
    add: ADD(['item', 'Row']),
    sample: { type: 'item', name: 'Year', from: '-2', to: '25' },
  }),
  keyfigures: lineKind({
    types: { item: { fields: [TEXT('name', 'Label'), TEXT('figure', 'Figure'), TEXT('change', 'Change', { optional: true })], parse: match(/^([^:]+):\s*([^|]*?)\s*(?:\|\s*(.*))?$/, ['name', 'figure', 'change']), build: (item) => `${item.name.trim()}: ${item.figure.trim()}${item.change.trim() ? ` | ${item.change.trim()}` : ''}` } },
    add: ADD(['item', 'Figure']),
    sample: { type: 'item', name: 'Shops', figure: '12', change: '' },
  }),
  histogram: lineKind({
    types: { item: { fields: [COUNT('from', 'From', { grow: 1 }), COUNT('to', 'To', { grow: 1 }), COUNT('count', 'Frequency', { grow: 1 })], parse: match(new RegExp(`^(${NUMBER})\\s*(?:-|to)\\s*(${NUMBER})\\s*:\\s*(${NUMBER})$`, 'i'), ['from', 'to', 'count']), build: (item) => `${item.from.trim()}-${item.to.trim()}: ${item.count.trim()}` } },
    add: ADD(['item', 'Class']),
    sample: { type: 'item', from: '50', to: '70', count: '3' },
    blank: (type, prev) => (type === 'item' ? { type: 'item', from: prev && prev.type === 'item' ? prev.to : '', to: '', count: '' } : null),
  }),
  confidence: lineKind({
    types: {
      item: { fields: [TEXT('name', 'Name', { grow: 3, optional: true }), COUNT('mean', 'Mean', { grow: 1 }), COUNT('sd', 'SD', { grow: 1 }), COUNT('n', 'n', { grow: 1 })], parse: match(new RegExp(`^(?:(.+?)\\s*:\\s*)?mean\\s+(${NUMBER})\\s*,\\s*sd\\s+(${NUMBER})\\s*,\\s*n\\s+(\\d+)$`, 'i'), ['name', 'mean', 'sd', 'n']), build: (item) => `${item.name.trim() ? `${item.name.trim()}: ` : ''}mean ${item.mean.trim()}, sd ${item.sd.trim()}, n ${item.n.trim()}` },
      range: { fields: [{ key: 'name', placeholder: 'Name', grow: 3, optional: true }, { sep: 'from' }, { key: 'from', placeholder: '12.1', grow: 1 }, { sep: 'to' }, { key: 'to', placeholder: '15.3', grow: 1 }], parse: match(new RegExp(`^(?:(.+?)\\s*:\\s*)?(${NUMBER})\\s+to\\s+(${NUMBER})$`, 'i'), ['name', 'from', 'to']), build: (item) => `${item.name.trim() ? `${item.name.trim()}: ` : ''}${item.from.trim()} to ${item.to.trim()}` },
    },
    add: ADD(['item', 'Group'], ['range', 'From and to']),
    sample: { type: 'item', name: 'Group C', mean: '51', sd: '4', n: '20' },
  }),
  spectrum: lineKind({
    types: { item: { fields: [{ key: 'at', label: 'Position', size: 'm' }, { key: 'height', label: 'Height', size: 'm' }, TEXT('name', 'Label', { optional: true })], parse: match(/^([^:]+?)\s*:\s*([^,]+?)\s*(?:,\s*(.*))?$/, ['at', 'height', 'name']), build: (item) => `${item.at.trim()}: ${item.height.trim()}${item.name.trim() ? `, ${item.name.trim()}` : ''}` } },
    add: ADD(['item', 'Peak']),
    sample: { type: 'item', at: '27', height: '6', name: '' },
  }),
  energyflow: lineKind({
    types: { item: { fields: [TEXT('name', 'Output', { grow: 3 }), { key: 'amount', label: 'Energy', size: 'm' }, PICK('sort', 'Type', [['useful', 'Useful'], ['wasted', 'Wasted'], ['', 'None']])], parse: match(/^([^:]+?)\s*:\s*(.+?)(?:\s+(useful|wasted))?$/i, ['name', 'amount', 'sort']), build: (item) => `${item.name.trim()}: ${item.amount.trim()}${item.sort ? ` ${item.sort}` : ''}` } },
    add: ADD(['item', 'Output']),
    sample: { type: 'item', name: 'Sound', amount: '5 J', sort: 'wasted' },
  }),
  boxfields: lineKind({ types: { item: { fields: [{ key: 'text', kind: 'boxes', grow: 1 }], parse: (text) => ({ text }), build: (item) => item.text } }, add: ADD(['item', 'Row']), sample: { type: 'item', text: 'Email *2 | Age' } }),
  tickboxes: lineKind({
    types: { item: { fields: [{ key: 'q', placeholder: 'Question', grow: 1, optional: true }, { key: 'opts', kind: 'chips', sep: ';', add: 'Choice', line: true }], parse: (text) => {
      const found = text.match(/^(.*?[:?\uff1a\uff1f\u061f])\s+(.*)$/);
      if (found) return { q: found[1].replace(/:$/, ''), mark: /:$/.test(found[1]) ? ':' : '', opts: found[2] };
      return { q: '', mark: '', opts: text };
    }, build: (item) => {
      const q = item.q.trim();
      return q ? `${q}${/[?:\uff1f\u061f]$/.test(q) ? '' : ':'} ${item.opts.trim()}` : item.opts.trim();
    } } },
    add: ADD(['item', 'Question']),
    sample: { type: 'item', q: 'Lunch', mark: ':', opts: 'Yes; No' },
  }),
  replyslip: lineKind({
    types: {
      ticks: { fields: [{ key: 'opts', kind: 'chips', sep: '[ ]', add: 'Tick box', grow: 1 }], parse: (text) => (/^\[\s?\]\s/.test(text) ? { opts: text } : null), build: (item) => item.opts.trim() },
      lines: { fields: [TEXT('label', '', { placeholder: 'Label' }), { key: 'count', placeholder: '2', size: 'xs' }, { sep: 'lines' }], parse: match(/^(.*?)\s*:\s*(\d+)\s+lines?$/i, ['label', 'count']), build: (item) => `${item.label.trim()}: ${item.count.trim() || 1} lines` },
      item: { fields: [{ key: 'text', kind: 'boxes', grow: 1, under: true }], parse: (text) => (/\|/.test(text) || /:$/.test(text) ? { text } : null), build: (item) => (item.text.includes('|') || /:$/.test(item.text.trim()) ? item.text.trim() : `${item.text.trim()}:`) },
      say: { fields: [{ key: 'text', placeholder: 'Sentence', grow: 1 }], parse: (text) => ({ text }), build: (item) => item.text.trim() },
    },
    add: ADD(['say', 'Sentence'], ['item', 'Boxes'], ['ticks', 'Tick boxes'], ['lines', 'Lines']),
    sample: [{ type: 'say', text: 'Thank you.' }, { type: 'item', text: 'Class | Teacher' }],
  }),
  cards: lineKind({ types: { item: { fields: [{ key: 'text', kind: 'lines', placeholder: 'Card', grow: 1 }], parse: (text) => ({ text }), build: (item) => item.text } }, add: ADD(['item', 'Card']), sample: { type: 'item', text: 'What I still ask' } }),
  letterhead: lineKind({ types: { item: { fields: [{ key: 'text', kind: 'chips', sep: '|', add: 'Detail', grow: 1 }], parse: (text) => ({ text }), build: (item) => item.text } }, add: ADD(['item', 'Line']), sample: { type: 'item', text: 'northernpress.example' } }),
  titleblock: lineKind({
    types: { item: { fields: [TEXT('name', '', { placeholder: 'Name' }), TEXT('mail', '', { placeholder: 'Email', optional: true }), { key: 'places', kind: 'chips', sep: ';', add: 'Affiliation', line: true, optional: true }], parse: (text) => {
      const parts = text.split('|').map((part) => part.trim());
      return parts.length > 3 ? null : { name: parts[0], places: parts[1] || '', mail: parts[2] || '' };
    }, build: (item) => [item.name, item.places, item.mail].map((part) => part.trim()).join(' | ').replace(/(\s*\|\s*)+$/, '') } },
    add: ADD(['item', 'Author']),
    sample: { type: 'item', name: 'Emmy Noether', places: 'University of Göttingen', mail: '' },
  }),
  premises: lineKind({
    types: {
      end: { fields: [{ sep: 'Therefore' }, TEXT('claim', '', { placeholder: 'Conclusion', grow: 3 }), TEXT('why', '', { placeholder: 'Reason', optional: true })], parse: match(/^C\s*:\s*([^|]*?)\s*(?:\|\s*(.*))?$/, ['claim', 'why']), build: (item) => `C: ${item.claim.trim()}${item.why.trim() ? ` | ${item.why.trim()}` : ''}` },
      item: { fields: [TEXT('claim', 'Premise', { grow: 3 }), TEXT('why', 'Reason', { optional: true })], parse: match(/^([^|]*?)\s*(?:\|\s*(.*))?$/, ['claim', 'why']), build: (item) => `${item.claim.trim()}${item.why.trim() ? ` | ${item.why.trim()}` : ''}` },
    },
    add: ADD(['item', 'Premise'], ['end', 'Conclusion']),
    sample: { type: 'item', claim: 'Mortals die.', why: '' },
  }),
  coordplane: lineKind({
    types: {
      point: { fields: [{ key: 'name', placeholder: 'A', size: 's', optional: true }, { sep: 'x' }, { key: 'x', placeholder: '1', grow: 1 }, { sep: 'y' }, { key: 'y', placeholder: '2', grow: 1 }], parse: match(new RegExp(`^([A-Za-z]\\w*)?\\s*\\(\\s*(${NUMBER})\\s*,\\s*(${NUMBER})\\s*\\)$`), ['name', 'x', 'y']), build: (item) => `${item.name.trim()}${item.name.trim() ? ' ' : ''}(${item.x.trim() || 0}, ${item.y.trim() || 0})` },
      join: { fields: [{ sep: 'Line from' }, { key: 'from', placeholder: 'A', grow: 1 }, { sep: 'to' }, { key: 'to', placeholder: 'B', grow: 1 }], parse: match(/^([A-Za-z]\w*)\s+to\s+([A-Za-z]\w*)$/, ['from', 'to']), build: (item) => `${item.from.trim()} to ${item.to.trim()}` },
      curve: { fields: [{ sep: 'y =' }, { key: 'rule', placeholder: '2x + 1', grow: 1 }], parse: match(/^y\s*=\s*([^:]+)$/i, ['rule']), build: (item) => `y = ${item.rule.trim()}` },
    },
    add: ADD(['point', 'Point'], ['curve', 'Curve'], ['join', 'Line']),
    sample: { type: 'point', name: 'C', x: '2', y: '5' },
  }),
  vectors: lineKind({
    types: {
      item: { fields: [{ key: 'name', placeholder: 'a', size: 's' }, { sep: 'x' }, { key: 'x', placeholder: '3', grow: 1 }, { sep: 'y' }, { key: 'y', placeholder: '2', grow: 1 }], parse: match(new RegExp(`^([A-Za-z]\\w*)\\s*=\\s*\\(\\s*(${NUMBER})\\s*,\\s*(${NUMBER})\\s*\\)$`), ['name', 'x', 'y']), build: (item) => `${item.name.trim()} = (${item.x.trim() || 0}, ${item.y.trim() || 0})` },
      sum: { fields: [{ sep: 'Result' }, { key: 'text', placeholder: 'a + b', grow: 1 }], parse: (text) => (/[=()]/.test(text) ? null : { text }), build: (item) => item.text.trim() },
    },
    add: ADD(['item', 'Vector'], ['sum', 'Result']),
    sample: { type: 'sum', text: 'a - b' },
  }),
  bearings: lineKind({
    types: {
      start: { fields: [{ sep: 'Start' }, { key: 'name', placeholder: 'A', size: 's' }, { sep: 'x' }, { key: 'x', placeholder: '0', grow: 1 }, { sep: 'y' }, { key: 'y', placeholder: '0', grow: 1 }], parse: match(new RegExp(`^([A-Za-z]\\w*)\\s*\\(\\s*(${NUMBER})\\s*,\\s*(${NUMBER})\\s*\\)$`), ['name', 'x', 'y']), build: (item) => `${item.name.trim()} (${item.x.trim() || 0}, ${item.y.trim() || 0})` },
      item: { fields: [{ key: 'to', label: 'To', size: 's' }, { key: 'angle', label: 'Bearing', grow: 1 }, { key: 'far', label: 'Distance', grow: 1 }, { key: 'from', label: 'From', size: 's' }], parse: match(/^([A-Za-z]\w*)\s*:\s*(\d+(?:\.\d+)?°?)\s+(.+?)\s+from\s+([A-Za-z]\w*)$/i, ['to', 'angle', 'far', 'from']), build: (item) => `${item.to.trim()}: ${item.angle.trim()}${/°$/.test(item.angle.trim()) ? '' : '°'} ${item.far.trim()} from ${item.from.trim()}` },
    },
    add: ADD(['item', 'Leg']),
    sample: { type: 'item', to: 'D', angle: '200°', far: '2 km', from: 'C' },
  }),
  uncertainty: lineKind({
    types: { item: { fields: [{ key: 'name', label: 'Quantity', size: 'm' }, { key: 'value', label: 'Value', grow: 1 }, { sep: '±' }, { key: 'by', label: 'Uncertainty', grow: 1 }, { key: 'unit', label: 'Unit', size: 'm', optional: true }], parse: match(/^([^=]+?)\s*=\s*([-+\d.eE^×x*10]+?)\s*±\s*([\d.]+%?)\s*(.*)$/, ['name', 'value', 'by', 'unit']), build: (item) => `${item.name.trim()} = ${item.value.trim()} ± ${item.by.trim()}${item.unit.trim() ? ` ${item.unit.trim()}` : ''}` } },
    add: ADD(['item', 'Measurement']),
    sample: { type: 'item', name: 'h', value: '2.00', by: '0.05', unit: 'cm' },
  }),
  fieldlines: lineKind({
    types: { item: { fields: [{ key: 'charge', label: 'Charge', grow: 1 }, { key: 'x', label: 'Across', grow: 1 }, { key: 'y', label: 'Up', grow: 1 }], parse: match(new RegExp(`^(${NUMBER})\\s+at\\s+(${NUMBER})\\s*,\\s*(${NUMBER})$`, 'i'), ['charge', 'x', 'y']), build: (item) => `${item.charge.trim()} at ${item.x.trim() || 0}, ${item.y.trim() || 0}` } },
    add: ADD(['item', 'Charge']),
    sample: { type: 'item', charge: '+1', x: '0', y: '1' },
  }),
  piecewise: lineKind({
    types: { item: { fields: [{ sep: 'y =' }, { key: 'rule', placeholder: 'x^2', grow: 3 }, { sep: 'for' }, { key: 'when', placeholder: 'x < 2', grow: 3 }], parse: match(/^y\s*=\s*(.+?)\s+for\s+(.+)$/i, ['rule', 'when']), build: (item) => `y = ${item.rule.trim()} for ${item.when.trim()}` } },
    add: ADD(['item', 'Piece']),
    sample: { type: 'item', rule: '1', when: 'x > 3' },
  }),
  parametric: lineKind({
    types: { item: { fields: [{ sep: 'x =' }, { key: 'x', placeholder: 'cos(t)', grow: 1 }, { sep: 'y =' }, { key: 'y', placeholder: 'sin(t)', grow: 1 }], parse: match(/^x\s*=\s*(.+?)\s*,\s*y\s*=\s*(.+)$/i, ['x', 'y']), build: (item) => `x = ${item.x.trim()}, y = ${item.y.trim()}` } },
    add: ADD(['item', 'Curve']),
    sample: { type: 'item', x: 'cos(t)', y: 'sin(t)' },
  }),
  slopefield: lineKind({
    types: {
      rule: { fields: [{ sep: 'dy/dx =' }, { key: 'rule', placeholder: 'x - y', grow: 1 }], parse: match(/^dy\/dx\s*=\s*(.+)$/i, ['rule']), build: (item) => `dy/dx = ${item.rule.trim()}` },
      item: { fields: [{ sep: 'Curve through x' }, { key: 'x', placeholder: '0', grow: 1 }, { sep: 'y' }, { key: 'y', placeholder: '1', grow: 1 }], parse: match(new RegExp(`^through\\s*\\(\\s*(${NUMBER})\\s*,\\s*(${NUMBER})\\s*\\)$`, 'i'), ['x', 'y']), build: (item) => `through (${item.x.trim() || 0}, ${item.y.trim() || 0})` },
    },
    add: ADD(['item', 'Curve']),
    sample: { type: 'item', x: '1', y: '1' },
  }),
  bitfield: lineKind({
    types: { item: { fields: [TEXT('name', 'Field', { grow: 3 }), COUNT('bits', 'Bits', { size: 's' }), { key: 'value', label: 'Value', grow: 1, optional: true }], parse: match(/^([^:]+?)\s*:\s*(\d+)\s*(?:=\s*(.+))?$/, ['name', 'bits', 'value']), build: (item) => `${item.name.trim()}: ${item.bits.trim()}${item.value.trim() ? ` = ${item.value.trim()}` : ''}` } },
    add: ADD(['item', 'Field']),
    sample: { type: 'item', name: 'Flags', bits: '3', value: '' },
  }),
  resistor: lineKind({
    types: { item: { fields: [TEXT('value', 'Value', { placeholder: '4.7k' }), PICK('tol', 'Tolerance', [['', 'None'], ['1%', '1%'], ['2%', '2%'], ['5%', '5%'], ['10%', '10%'], ['20%', '20%']])], parse: match(/^(\S+)(?:\s+(\d+(?:\.\d+)?%))?$/, ['value', 'tol']), build: (item) => `${item.value.trim()}${item.tol ? ` ${item.tol}` : ''}` } },
    add: ADD(['item', 'Resistor']),
    sample: { type: 'item', value: '220', tol: '5%' },
  }),
  erd: lineKind({
    types: {
      link: { fields: [{ key: 'from', placeholder: 'Entity', grow: 2 }, PICK('a', '', [['one', 'One'], ['many', 'Many'], ['zero or one', 'None or one'], ['one or many', 'One or more'], ['zero or many', 'Any number']]), { sep: 'to' }, PICK('b', '', [['many', 'Many'], ['one', 'One'], ['zero or one', 'None or one'], ['one or many', 'One or more'], ['zero or many', 'Any number']]), { key: 'to', placeholder: 'Entity', grow: 2 }, { key: 'label', placeholder: 'What the link means', grow: 1, line: true, optional: true }], parse: match(/^(\w[\w ]*?)\s+(one or many|zero or many|zero or one|one|many)\s*--\s*(one or many|zero or many|zero or one|one|many)\s+(\w[\w ]*?)(?:\s*:\s*(.+))?$/i, ['from', 'a', 'b', 'to', 'label']), build: (item) => `${item.from.trim()} ${item.a} -- ${item.b} ${item.to.trim()}${item.label.trim() ? ` : ${item.label.trim()}` : ''}` },
      item: { fields: [{ key: 'name', placeholder: 'Entity', grow: 1 }, { key: 'attrs', kind: 'chips', sep: ',', add: 'Field', line: true }], parse: match(/^(\w[\w ]*?)\s*:\s*(.+)$/, ['name', 'attrs']), build: (item) => `${item.name.trim()}: ${item.attrs.trim()}` },
    },
    add: ADD(['item', 'Entity'], ['link', 'Link']),
    sample: [{ type: 'item', name: 'Product', attrs: 'id PK, title' }, { type: 'link', from: 'Order', a: 'many', b: 'many', to: 'Product', label: 'lists' }],
  }),
  usecase: lineKind({
    types: {
      item: { fields: [{ key: 'name', placeholder: 'Actor', grow: 1 }, { key: 'cases', kind: 'chips', sep: ',', add: 'Use case', line: true }], parse: match(/^([^:]+?)\s*:\s*(.+)$/, ['name', 'cases']), build: (item) => `${item.name.trim()}: ${item.cases.trim()}` },
      link: { fields: [{ key: 'a', placeholder: 'Use case', grow: 2 }, PICK('how', '', [['includes', 'Includes'], ['extends', 'Extends']]), { key: 'b', placeholder: 'Use case', grow: 2 }], parse: match(/^(.+?)\s+(includes|extends)\s+(.+)$/i, ['a', 'how', 'b']), build: (item) => `${item.a.trim()} ${item.how} ${item.b.trim()}` },
    },
    add: ADD(['item', 'Actor'], ['link', 'Link']),
    sample: [{ type: 'item', name: 'Visitor', cases: 'Search the catalogue' }, { type: 'link', a: 'Pay a fine', how: 'extends', b: 'Return a book' }],
  }),
  uml: lineKind({
    outline: true,
    types: {
      box: { cls: 'box', at: 0, fields: [{ key: 'name', placeholder: 'Class', grow: 1 }], enter: 'item', parse: match(/^class\s+(.+)$/i, ['name']), build: (item) => `class ${item.name.trim()}` },
      link: { at: 0, fields: [{ key: 'a', placeholder: 'Class', grow: 2 }, PICK('how', '', [['extends', 'Extends'], ['implements', 'Implements'], ['contains', 'Contains'], ['uses', 'Uses'], ['has many', 'Has many'], ['has one', 'Has one']]), { key: 'b', placeholder: 'Class', grow: 2 }], parse: match(/^(\w[\w ]*?)\s+(extends|implements|contains|uses|has many|has one)\s+(\w[\w ]*)$/i, ['a', 'how', 'b']), build: (item) => `${item.a.trim()} ${item.how} ${item.b.trim()}` },
      item: { depth: 1, fields: [PICK('sight', '', [['+', 'Public'], ['-', 'Private'], ['#', 'Protected'], ['', 'Plain']]), { key: 'text', placeholder: 'name or action()', grow: 3 }, { key: 'kind', placeholder: 'Type', grow: 1, optional: true }], parse: match(/^([+\-#]?)\s*([^:]+?)\s*(?::\s*(.+))?$/, ['sight', 'text', 'kind']), build: (item) => `${item.sight}${item.sight ? ' ' : ''}${item.text.trim()}${item.kind.trim() ? `: ${item.kind.trim()}` : ''}` },
    },
    add: ADD(['box', 'Class'], ['item', 'Member'], ['link', 'Link']),
    sample: { type: 'box', depth: 0, name: 'Cat' },
  }),
  network: lineKind({
    outline: true,
    types: {
      many: { fields: [PICK('word', 'Device', DEVICES.map((word) => [word, ROW_WORDS[word] || word.charAt(0).toUpperCase() + word.slice(1)])), { sep: '×' }, { key: 'count', placeholder: '3', size: 's' }], parse: match(/^(\w+)\s+x\s*(\d+)$/i, ['word', 'count']), build: (item) => `${item.word} x${item.count.trim() || 1}` },
      item: { fields: [PICK('word', 'Device', DEVICES.map((word) => [word, ROW_WORDS[word] || word.charAt(0).toUpperCase() + word.slice(1)])), { key: 'rest', label: 'Name', grow: 1, optional: true }], parse: (text) => {
        const found = text.match(/^(\S+)\s*(.*)$/);
        return found && DEVICES.includes(found[1].toLowerCase()) ? { word: found[1].toLowerCase(), rest: found[2] } : null;
      }, build: (item) => `${item.word}${item.rest.trim() ? ` ${item.rest.trim()}` : ''}` },
    },
    add: ADD(['item', 'Device'], ['many', 'Several devices']),
    sample: { type: 'item', depth: 0, word: 'laptop', rest: '' },
  }),
  filetree: lineKind({
    outline: true,
    types: { item: { fields: [TEXT('name', 'Name'), TEXT('note', 'Note', { optional: true })], parse: match(/^(.+?)(?:\s+#\s+(.*))?$/, ['name', 'note']), build: (item) => `${item.name.trim()}${item.note.trim() ? `  # ${item.note.trim()}` : ''}` } },
    add: ADD(['item', 'File or folder']),
    sample: { type: 'item', depth: 1, name: 'LICENSE', note: '' },
  }),
  flowchart: lineKind({
    outline: true,
    types: {
      way: { under: 'item', fields: [{ key: 'answer', placeholder: 'Answer', size: 'm' }, { sep: '→' }, { key: 'text', placeholder: 'Step', grow: 3, optional: true }], parse: match(/^([^:?]{1,24}):\s*(.*)$/, ['answer', 'text']), build: (item) => `${item.answer.trim()}: ${item.text.trim()}` },
      item: { fields: [{ key: 'text', placeholder: 'Step or question', grow: 1 }], parse: (text) => ({ text }), build: (item) => item.text },
    },
    add: ADD(['item', 'Step'], ['way', 'Answer']),
    sample: { type: 'item', depth: 0, text: 'Lock the door' },
  }),
  motifs: lineKind({
    types: {
      section: { cls: 'heading', fields: [{ key: 'name', placeholder: 'Group', grow: 1 }], parse: match(/^#+\s*(.*)$/, ['name']), build: (item) => `# ${item.name.trim()}` },
      item: { fields: [{ key: 'name', placeholder: 'Theme', grow: 1 }, { key: 'where', kind: 'dots', option: 'parts', line: true, optional: true }, { key: 'note', placeholder: 'Note', grow: 1, line: true, optional: true }], parse: match(/^([^:]+?)\s*:\s*([^|]*?)\s*(?:\|\s*(.*))?$/, ['name', 'where', 'note']), build: (item) => `${item.name.trim()}: ${item.where.trim()}${item.note.trim() ? ` | ${item.note.trim()}` : ''}`.trimEnd() },
    },
    add: ADD(['item', 'Theme'], ['section', 'Group']),
    sample: { type: 'item', name: 'Blood', where: '2, 5', note: '' },
  }),
  userstory: lineKind({
    types: { item: { fields: [PICK('word', '', [['As a', 'As a'], ['As an', 'As an'], ['I want', 'I want'], ['So that', 'So that'], ['Given', 'Given'], ['When', 'When'], ['Then', 'Then'], ['And', 'And'], ['But', 'But']]), { key: 'text', placeholder: 'to do something', grow: 1 }], parse: (text) => {
      const found = text.match(/^(as an|as a|i want|so that|given|when|then|and|but)\s+(.*)$/i);
      if (!found) return null;
      const word = ['As a', 'As an', 'I want', 'So that', 'Given', 'When', 'Then', 'And', 'But'].find((name) => name.toLowerCase() === found[1].toLowerCase());
      return { word, text: found[2] };
    }, build: (item) => `${item.word} ${item.text.trim()}` } },
    add: ADD(['item', 'Line']),
    sample: { type: 'item', word: 'And', text: 'the link works once' },
    blank: (type, prev) => {
      const order = ['As a', 'I want', 'So that', 'Given', 'When', 'Then'];
      const at = prev && prev.type === 'item' ? order.indexOf(prev.word === 'As an' ? 'As a' : prev.word) : -1;
      return type === 'item' ? { type, word: prev && prev.word === 'Then' ? 'And' : order[Math.min(at + 1, 5)], text: '' } : null;
    },
  }),
});

ROW_KINDS.cumfreq = ROW_KINDS.histogram;
ROW_KINDS.officeuse = ROW_KINDS.boxfields;

function bagKind(add, empty = '') {
  const plain = (word) => (empty && word === '-' ? empty : word);
  const raw = (word) => (empty && word.toLowerCase() === empty.toLowerCase() ? '-' : word);
  return {
    view: 'bag',
    spec: { add },
    read(lines) {
      const sizes = [];
      const words = [];
      for (const line of lines) {
        if (lineBlank(line)) continue;
        if (/[;|:\t\u060c\u061b]/.test(line) || rowComment(line)) return null;
        const found = line.split(',').map((word) => word.trim()).filter(Boolean);
        sizes.push(found.length);
        words.push(...found);
      }
      return { value: words.map(plain).join(', '), sizes };
    },
    write(state) {
      const words = state.value.split(',').map((word) => word.trim()).filter(Boolean).map(raw);
      const alone = state.sizes.length > 1 && state.sizes.every((size) => size === 1);
      if (alone) return words;
      const out = [];
      state.sizes.forEach((size, index) => {
        const part = words.splice(0, index === state.sizes.length - 1 ? words.length : size);
        if (part.length) out.push(part.join(', '));
      });
      if (words.length) out.push(words.join(', '));
      return out;
    },
  };
}

const DIFF_MARKS = { ' ': 'Same', '+': 'New', '-': 'Removed' };

Object.assign(DATA_KINDS, {
  bingo: bagKind('Word'),
  wordsearch: bagKind('Word'),
  seating: bagKind('Name', 'Empty'),
  cashflow: acrossKind({ sections: true, option: 'months', gap: '0', first: '', row: 'Item', col: 'Month', section: 'Heading' }),
  results: acrossKind({ first: 'Value', base: 'Trial', row: 'Row', col: 'Trial', lockHead: true, firstFrom: 'independent' }),
  twoway: acrossKind({ option: 'columns', row: 'Row' }),
  chitest: acrossKind({ option: 'columns', row: 'Row' }),
  windrose: acrossKind({ option: 'bands', first: 'Direction', row: 'Direction', col: 'Speed band', gap: '0' }),
  journeymap: acrossKind({ option: 'stages', sep: ';', join: '; ', row: 'Row', col: 'Stage', wide: 128 }),
  rubric: acrossKind({ option: 'levels', sep: ';', join: '; ', names: 'Level 1, Level 2, Level 3', first: 'Criterion', row: 'Criterion', col: 'Level', wide: 128 }),
  comparison: acrossKind({ option: 'columns', lead: '|', first: 'Feature', row: 'Feature', gap: '' }),
  pricing: acrossKind({ option: 'plans', lead: '|', row: 'Row', col: 'Plan' }),
  raci: acrossKind({ option: 'roles', lead: '|', first: 'Task', row: 'Task', col: 'Role' }),
  decisionmatrix: acrossKind({ option: 'options', lead: '|', first: 'Criterion', fixed: ['Weight'], row: 'Criterion', col: 'Option' }),
  declension: acrossKind({ option: 'columns', sep: '|', join: ' | ', names: 'Singular, Plural', first: 'Case', row: 'Case' }),
  bullet: acrossKind({ first: 'Measure', lockHead: true, row: 'Measure', col: '' }),
  boxplot: downKind({ name: 'Group', row: 'Value', col: 'Group' }),
  summarystats: downKind({ name: 'Group', row: 'Value', col: 'Group', nameless: true }),
  stemleaf: downKind({ name: 'Numbers', row: 'Value', col: 'Group', nameless: true }),
  lorenz: downKind({ name: 'Place', row: 'Share', col: 'Place' }),
  sparklines: downKind({ name: 'Name', row: 'Value', col: 'Line' }),
  probdist: downKind({ name: 'Row', row: 'Value', col: '' }),
  chromatogram: downKind({ name: 'Lane', row: 'Spot', col: 'Lane' }),
  gel: downKind({ name: 'Lane', row: 'Band', col: 'Lane' }),
  kite: downKind({ name: 'Species', row: 'Point', col: 'Species', gap: '0', first: { option: 'at', label: 'Point' } }),
  confusion: pipesKind(ROW_KINDS.trace, { row: 'Class', col: 'Class', square: true }),
});

DATA_KINDS.decisionmatrix.read = ((read) => function (lines, model) {
  const state = read.call(this, lines, model);
  if (!state) return null;
  const head = state.rows[0];
  const names = head.slice(1).filter(Boolean);
  head.splice(1, head.length - 1, 'Weight', ...names);
  const width = Math.max(head.length, ...state.rows.slice(1).map((row) => row.length));
  while (head.length < width) head.push('');
  state.rows.slice(1).forEach((row) => {
    if (row.note) return;
    while (row.length < width) row.push('');
    row.length = width;
  });
  state.was = head.slice(2).join('\n');
  return state;
})(DATA_KINDS.decisionmatrix.read);
DATA_KINDS.decisionmatrix.sync = (state, model) => {
  const names = state.rows[0].slice(2).map((name) => cellText(name).replace(/[,|]/g, ' ').trim());
  if (names.join('\n') === state.was) return;
  state.was = names.join('\n');
  rowSet(model, 'options', names.filter(Boolean).join(', '));
};

const BULLET_LINE = /^([^:]+?)\s*:\s*([^,]+?)(?:\s*,\s*target\s+([^,]+?))?(?:\s*,\s*ranges\s+(\S+)(?:\s+(\S+))?(?:\s+(\S+))?)?$/i;
DATA_KINDS.bullet.read = (lines) => {
  const rows = [['Measure', 'Value', 'Target', 'Low', 'Middle', 'Top']];
  for (const line of lines) {
    if (lineBlank(line)) continue;
    const found = line.trim().match(BULLET_LINE);
    if (!found) return null;
    rows.push([1, 2, 3, 4, 5, 6].map((index) => (found[index] || '').trim()));
  }
  return { rows };
};
DATA_KINDS.bullet.write = (state) => state.rows.slice(1).map((row) => {
  const [name, value, target, ...bands] = row.map(cellText);
  if (!name && !value) return '';
  const ranges = bands.filter(Boolean);
  return `${name}: ${value}${target ? `, target ${target}` : ''}${ranges.length ? `, ranges ${ranges.join(' ')}` : ''}`;
}).filter(Boolean);

function sheetKind(names) {
  return {
    view: 'grid',
    spec: { row: 'Row', col: 'Column', share: true },
    read(lines, model) {
      const given = String(rowRead(model || { rows: [] }, 'columns') || names).split(/\s*[,\u060c]\s*/).map((name) => name.trim()).filter(Boolean);
      const shares = given.map((name) => (name.match(/\*\s*(\d+(?:\.\d+)?)\s*$/) || [])[1] || '');
      const head = given.map((name) => name.replace(/\s*\*\s*\d+(\.\d+)?\s*$/, ''));
      const rows = lines.filter((line) => !lineBlank(line)).map((line) => line.split('|').map((cell) => cell.trim()));
      const width = Math.max(1, head.length, ...rows.map((row) => row.length));
      while (head.length < width) head.push('');
      rows.forEach((row) => {
        while (row.length < width) row.push('');
      });
      head.shares = shares;
      if (!rows.length) rows.push(Array(width).fill(''));
      return { rows: [head, ...rows], was: head.map((name, index) => `${name}*${shares[index] || ''}`).join('\n') };
    },
    write: (state) => state.rows.slice(1).map((row) => {
      const cells = row.map((cell) => cellText(cell).replace(/\|/g, '/'));
      while (cells.length && !cells[cells.length - 1]) cells.pop();
      return cells.join(' | ');
    }).filter(Boolean),
    sync(state, model) {
      const head = state.rows[0];
      const shares = head.shares || [];
      const now = head.map((name, index) => `${name}*${shares[index] || ''}`).join('\n');
      if (now === state.was) return;
      state.was = now;
      rowSet(model, 'columns', head.map((name, index) => `${cellText(name).replace(/[,|]/g, ' ').trim()}${shares[index] ? ` *${shares[index]}` : ''}`).filter(Boolean).join(', '));
    },
  };
}

DATA_KINDS.filltable = sheetKind('');
DATA_KINDS.signin = sheetKind('Name *3, Signature *2, Time');

function splitKind({ names, options = [], wide = false }) {
  return {
    view: 'pair',
    wide,
    names,
    options,
    read(lines) {
      const cuts = lines.map((line, index) => (/^\s*={3,}\s*$/.test(line) ? index : -1)).filter((index) => index >= 0);
      if (cuts.length > 1) return null;
      const at = cuts.length ? cuts[0] : lines.length;
      return { cut: cuts.length ? lines[at] : '===', whole: Boolean(cuts.length), parts: [lines.slice(0, at).join('\n'), lines.slice(at + 1).join('\n')] };
    },
    write: (state) => {
      const [left, right] = state.parts.map((part) => part.split('\n'));
      if (!state.whole && !state.parts[1].trim()) return left;
      return [...left, state.cut, ...right];
    },
  };
}

Object.assign(DATA_KINDS, {
  parallel: splitKind({ names: ['Left', 'Right'], options: ['left', 'right'] }),
  codecompare: splitKind({ names: ['Before', 'After'], options: ['before', 'after'] }),
});

DATA_KINDS.diff = {
  view: 'list',
  spec: {
    types: { item: { fields: [PICK('mark', '', Object.entries(DIFF_MARKS), { size: 'm' }), { key: 'text', placeholder: '', grow: 1, exact: true, optional: true }] } },
    add: ADD(['item', 'Line']),
    blank: (type, prev) => ({ type: 'item', mark: prev && prev.mark ? prev.mark : ' ', text: '' }),
    enter: 'item',
  },
  read(lines) {
    if (lines.some((line) => /^\s*={3,}\s*$/.test(line))) return null;
    return lines.map((line) => {
      if (/^(@@|diff |index |---|\+\+\+)/.test(line)) return { ...rowRaw(line), quiet: true };
      const mark = line.charAt(0);
      if (mark in DIFF_MARKS) return { type: 'item', mark, text: line.slice(1) };
      return { type: 'item', mark: ' ', text: line, bare: true };
    });
  },
  write: (items) => items.map((item) => (item.type === 'raw' ? item.text : item.bare && item.mark === ' ' ? item.text : `${item.mark}${item.text}`)),
};
DATA_KINDS.diff.other = splitKind({ names: ['Before', 'After'] });

const NOTED_MARK = /(\s*(?:#|\/\/|--|;|%)\s*)\((\d+)\)\s*$/;
const NOTED_LINE = /^(\s*)(\d+)([.)])(\s+)(.*)$/;

DATA_KINDS.annotated = {
  view: 'list',
  spec: {
    types: { item: { fields: [{ key: 'text', label: 'Code', grow: 3, exact: true, optional: true }, { key: 'note', label: 'Note', grow: 2, optional: true }] } },
    add: ADD(['item', 'Line']),
    blank: () => ({ type: 'item', text: '', note: '' }),
    keep: true,
  },
  read(lines) {
    const at = lines.findIndex((line) => /^\s*={3,}\s*$/.test(line));
    const code = at < 0 ? lines : lines.slice(0, at);
    const notes = new Map();
    for (const line of at < 0 ? [] : lines.slice(at + 1)) {
      if (lineBlank(line)) continue;
      const found = line.match(NOTED_LINE);
      if (!found || notes.has(found[2])) return null;
      notes.set(found[2], found[5]);
    }
    const used = new Set();
    const items = [];
    let lead = '';
    for (const line of code) {
      const found = line.match(NOTED_MARK);
      if (/\(\d+\)\s*\(\d+\)\s*$/.test(line)) return null;
      if (!found) {
        items.push({ type: 'item', text: line, note: '', lead: '' });
        continue;
      }
      if (used.has(found[2]) || !notes.has(found[2])) return null;
      used.add(found[2]);
      lead = lead || found[1];
      items.push({ type: 'item', text: line.slice(0, found.index), note: notes.get(found[2]), lead: found[1] });
    }
    if (used.size !== notes.size) return null;
    items.lead = lead || '  # ';
    return items;
  },
  write(items) {
    const notes = [];
    const code = items.map((item) => {
      if (!cellText(item.note)) return item.text;
      notes.push(`${notes.length + 1}. ${cellText(item.note)}`);
      return `${item.text.trimEnd()}${item.lead || items.lead || '  # '}(${notes.length})`;
    });
    while (code.length && lineBlank(code[code.length - 1])) code.pop();
    return notes.length ? [...code, '===', ...notes] : code;
  },
};

DATA_KINDS.closereading = {
  view: 'list',
  spec: {
    types: {
      item: { fields: [{ key: 'text', label: 'Line', grow: 3 }, { key: 'note', label: 'Note', grow: 2, optional: true }] },
      gap: { cls: 'gap', fields: [{ sep: 'Space' }] },
    },
    add: ADD(['item', 'Line'], ['gap', 'Space']),
    blank: (type) => (type === 'gap' ? { type } : { type: 'item', text: '', note: '' }),
  },
  read: (lines) => lines.map((line) => {
    if (lineBlank(line)) return { type: 'gap' };
    const at = line.indexOf('||');
    return at < 0 ? { type: 'item', text: line.trimEnd(), note: '' } : { type: 'item', text: line.slice(0, at).trimEnd(), note: line.slice(at + 2).trim() };
  }),
  write: (items) => items.map((item) => (item.type === 'gap' ? '' : `${item.text.trimEnd()}${cellText(item.note) ? ` || ${cellText(item.note)}` : ''}`)),
};

const SCENE_START = /^(?:INT|EXT|EST|INT\.\/EXT|INT\/EXT|I\/E)[.\s]/i;

function scriptParse(lines) {
  const items = [];
  let talking = false;
  for (let k = 0; k < lines.length; k += 1) {
    const text = lines[k].trim();
    const before = k === 0 || lineBlank(lines[k - 1]);
    const after = k + 1 < lines.length && !lineBlank(lines[k + 1]);
    if (!text) {
      talking = false;
      continue;
    }
    if (/\/\*|\*\/|\[\[|\]\]/.test(text) || (/^[#=]/.test(text) && text !== '===')) return null;
    if (text === '===') {
      items.push({ type: 'page' });
      continue;
    }
    if (talking) {
      if (/^\(.*\)$/.test(text)) items.push({ type: 'aside', text: text.slice(1, -1) });
      else if (items[items.length - 1].type === 'say') items[items.length - 1].text += `\n${text}`;
      else items.push({ type: 'say', text });
      continue;
    }
    if (/^>.*<$/.test(text)) return null;
    const core = text.replace(/^@/, '').replace(/\(.*?\)/g, '').trim().replace(/\^$/, '').trim();
    if (/^>/.test(text)) items.push({ type: 'cut', text: text.slice(1).trim() });
    else if (/^\.[^.]/.test(text)) items.push({ type: 'scene', text: text.slice(1).trim() });
    else if (/^!/.test(text)) items.push({ type: 'act', text: text.slice(1) });
    else if (before && SCENE_START.test(text)) items.push({ type: 'scene', text });
    else if (before && !after && text === text.toUpperCase() && /[A-Z]/.test(text) && /TO:$/.test(text)) items.push({ type: 'cut', text });
    else if (before && after && (/^@/.test(text) || (core && core === core.toUpperCase() && /[A-Z]/.test(core)))) {
      items.push({ type: 'who', text: text.replace(/^@/, '') });
      talking = true;
    } else if (items.length && items[items.length - 1].type === 'act' && !before) items[items.length - 1].text += `\n${text}`;
    else items.push({ type: 'act', text });
  }
  return items;
}

DATA_KINDS.screenplay = {
  view: 'script',
  kinds: [['scene', 'Scene'], ['act', 'Action'], ['who', 'Character'], ['aside', 'Tone'], ['say', 'Line'], ['cut', 'Cut'], ['page', 'New page']],
  buttons: ['scene', 'act', 'who', 'say'],
  next: { scene: 'act', act: 'who', who: 'say', aside: 'say', say: 'who', cut: 'scene', page: 'scene' },
  read: scriptParse,
  write(items) {
    const out = [];
    items.forEach((item, index) => {
      if (item.type !== 'page' && lineBlank(item.text)) return;
      const last = items[index - 1];
      const tight = ['say', 'aside'].includes(item.type) && last && ['who', 'aside', 'say'].includes(last.type);
      if (out.length && !tight) out.push('');
      const rows = String(item.text || '').split('\n').map((row) => row.trim()).filter(Boolean);
      const text = rows.join(' ');
      if (item.type === 'page') out.push('===');
      else if (item.type === 'scene') out.push(SCENE_START.test(text) ? text : `.${text}`);
      else if (item.type === 'cut') out.push(text === text.toUpperCase() && /TO:$/.test(text) ? text : `> ${text}`);
      else if (item.type === 'who') out.push(/[A-Za-z]/.test(text) && text.replace(/\(.*?\)/g, '') === text.replace(/\(.*?\)/g, '').toUpperCase() ? text : `@${text}`);
      else if (item.type === 'aside') out.push(`(${text})`);
      else if (item.type === 'act') out.push(...rows.map((row, k) => (k === 0 && (/^[.!>@#=]/.test(row) || SCENE_START.test(row) || (rows.length > 1 && row === row.toUpperCase()) || (row === row.toUpperCase() && /TO:$/.test(row))) ? `!${row}` : row)));
      else out.push(...rows);
    });
    return out;
  },
};

DATA_KINDS.play = {
  view: 'script',
  kinds: [['head', 'Scene'], ['act', 'Action'], ['line', 'Line']],
  buttons: ['head', 'act', 'line'],
  next: { head: 'act', act: 'line', line: 'line' },
  read(lines) {
    const items = [];
    for (const line of lines) {
      const text = line.trim();
      if (!text) continue;
      const head = text.match(/^(#{1,2})\s+(.*)$/);
      const said = text.match(/^([^:()[\]]{1,40}?):\s+(.*)$/);
      if (head) items.push({ type: 'head', level: head[1], text: head[2] });
      else if (/^\(.*\)$/.test(text)) items.push({ type: 'act', text: text.slice(1, -1) });
      else if (said && said[1].trim().split(/\s+/).length <= 4) items.push({ type: 'line', who: said[1].trim(), text: said[2] });
      else return null;
    }
    return items;
  },
  write: (items) => items.filter((item) => cellText(item.text) || cellText(item.who)).map((item) => {
    if (item.type === 'head') return `${item.level || '##'} ${cellText(item.text)}`;
    if (item.type === 'act') return `(${cellText(item.text)})`;
    return `${cellText(item.who) || 'Name'}: ${cellText(item.text)}`;
  }),
};

function chordSplit(line) {
  const chords = [];
  let text = '';
  let last = 0;
  for (const found of line.matchAll(/\[([^\]]*)\]/g)) {
    text += line.slice(last, found.index);
    chords.push({ at: text.length, name: found[1] });
    last = found.index + found[0].length;
  }
  return { text: text + line.slice(last), chords };
}

function chordJoin(item) {
  let out = '';
  let last = 0;
  item.chords.filter((chord) => chord.name.trim()).sort((a, b) => a.at - b.at).forEach((chord) => {
    const at = Math.min(chord.at, item.text.length);
    out += `${item.text.slice(last, at)}[${chord.name.trim()}]`;
    last = at;
  });
  return out + item.text.slice(last);
}

DATA_KINDS.chordsheet = {
  view: 'chords',
  read: (lines) => lines.map((line) => {
    if (lineBlank(line)) return { type: 'gap' };
    const head = line.match(/^\s*#\s*(.*)$/);
    return head ? { type: 'head', text: head[1] } : { type: 'line', ...chordSplit(line) };
  }),
  write: (items) => items.map((item) => (item.type === 'gap' ? '' : item.type === 'head' ? `# ${item.text.trim()}` : chordJoin(item).trimEnd())),
};

DATA_KINDS.interlinear = {
  view: 'records',
  add: 'Example',
  fields: [['language', 'Language'], ['words', 'Words'], ['gloss', 'Under each word'], ['meaning', 'Meaning']],
  read(lines) {
    const groups = [];
    let current = null;
    for (const line of lines) {
      if (lineBlank(line)) {
        current = null;
        continue;
      }
      if (!current) groups.push(current = []);
      current.push(line.trim());
    }
    const items = [];
    for (const group of groups) {
      const language = /^\[[^\]]+\]$/.test(group[0]) ? group.shift().slice(1, -1) : '';
      if (group.length > 3 || group.length === 2) return null;
      items.push({ language, words: group[0] || '', gloss: group[1] || '', meaning: group[2] || '' });
    }
    return items;
  },
  write(items) {
    const out = [];
    items.forEach((item) => {
      const rows = [cellText(item.language) ? `[${cellText(item.language)}]` : '', cellText(item.words), cellText(item.gloss), cellText(item.meaning)];
      if (!rows[1]) return;
      if (rows[3] && !rows[2]) rows[2] = rows[1].split(/\s+/).map(() => '-').join(' ');
      if (rows[2] && !rows[3]) rows[3] = rows[1];
      if (out.length) out.push('');
      out.push(...rows.filter(Boolean));
    });
    return out;
  },
};

const PARAM_NAMES = ['Name', 'In', 'Type', 'Required', 'Description'];

DATA_KINDS.endpoint = {
  view: 'parts',
  add: [['Parameters', 'table'], ['Request', 'text'], ['Response 200', 'text']],
  read(lines) {
    const parts = [{ title: '', kind: 'text', label: 'What it does', lines: [] }];
    lines.forEach((line) => {
      const head = line.match(/^\s*(#{1,3})\s+(.*)$/);
      if (head) parts.push({ mark: head[1], title: head[2].trim(), kind: /^(param|parameters|query|path|headers?|fields?|body fields|arguments|form)/i.test(head[2].trim()) ? 'table' : 'text', lines: [] });
      else parts[parts.length - 1].lines.push(line);
    });
    return parts.map((part) => {
      const lined = part.lines;
      if (part.kind !== 'table') return { ...part, text: lined.join('\n'), lines: undefined };
      const rows = lined.filter((line) => !lineBlank(line)).map((line) => line.split('|').map((cell) => cell.trim()));
      const width = Math.max(1, ...rows.map((row) => row.length));
      if (width > 5) return { ...part, kind: 'text', text: lined.join('\n'), lines: undefined };
      const heads = { 1: ['Name'], 2: ['Name', 'Description'], 3: ['Name', 'Type', 'Description'], 4: ['Name', 'Type', 'Required', 'Description'], 5: PARAM_NAMES }[width];
      rows.forEach((row) => {
        while (row.length < width) row.push('');
      });
      return { ...part, rows: [heads, ...(rows.length ? rows : [Array(width).fill('')])], lines: undefined };
    });
  },
  blank: (title, kind) => (kind === 'table' ? { mark: '#', title, kind, rows: [PARAM_NAMES.slice(), ['', '', '', '', '']] } : { mark: '#', title, kind, text: '' }),
  write: (parts) => parts.flatMap((part) => {
    const head = part.title || part.mark ? [`${part.mark || '#'} ${part.title}`] : [];
    if (part.rows) return [...head, ...part.rows.slice(1).map((row) => row.map(cellText).join(' | ').replace(/(\s*\|\s*)+$/, '')).filter(Boolean)];
    return part.text ? [...head, ...part.text.split('\n')] : head;
  }),
};

DATA_KINDS.sql = {
  view: 'parts',
  add: [['Table', 'table']],
  read(lines) {
    const parts = [];
    let query = null;
    lines.forEach((line) => {
      const head = line.match(/^\s*(#)\s+(.*)$/);
      const last = parts[parts.length - 1];
      if (head && !query) parts.push({ mark: '#', title: head[2].trim(), named: true, kind: 'table', rows: [] });
      else if (!query && last && last.kind === 'table' && line.includes('|')) {
        const cells = line.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map((cell) => cell.trim());
        if (!(last.rows.length === 1 && cells.every((cell) => /^:?-+:?$/.test(cell)))) last.rows.push(cells);
      } else if (query) query.lines.push(line);
      else if (!lineBlank(line)) parts.push(query = { title: '', label: 'Query', kind: 'text', lines: [line] });
    });
    if (!query) parts.push(query = { title: '', label: 'Query', kind: 'text', lines: [] });
    if (parts.some((part) => part.rows && !part.rows.length)) return null;
    parts.forEach((part) => {
      if (part.rows) {
        const width = Math.max(...part.rows.map((row) => row.length));
        part.rows.forEach((row) => {
          while (row.length < width) row.push('');
        });
        return;
      }
      part.text = part.lines.join('\n').trimEnd();
      delete part.lines;
    });
    return parts;
  },
  blank: (title, kind) => ({ mark: '#', title: 'table', named: true, kind, rows: [['name', 'value'], ['', '']] }),
  place: (parts) => Math.max(0, parts.findIndex((part) => part.kind === 'text')),
  write: (parts) => parts.flatMap((part) => {
    if (part.rows) return [`# ${part.title}`, ...part.rows.map((row) => `| ${row.map(cellText).join(' | ')} |`).filter((line) => /[^|\s]/.test(line)), ''];
    return part.text ? part.text.split('\n') : [];
  }),
};

const landscapeBase = {
  read(lines) {
    const used = rowUsed(lines);
    if (!used.length || !used.every((line) => /^\s*\|.*\|\s*$/.test(line))) return null;
    const rows = used.map((line) => dataRow(line, { lead: '|' }));
    if (rows.length < 2 || !rows[1].every((cell) => /^:?-{2,}:?$/.test(cell))) return null;
    rows.splice(1, 1);
    const width = Math.max(...rows.map((row) => row.length));
    rows.forEach((row) => {
      while (row.length < width) row.push('');
    });
    return rows;
  },
  write: (rows) => {
    const width = Math.max(1, ...rows.map((row) => row.length));
    const line = (row) => `| ${[...row, ...Array(width - row.length).fill('')].map(cellText).join(' | ')} |`;
    return [line(rows[0]), `| ${Array(width).fill('---').join(' | ')} |`, ...rows.slice(1).map(line)];
  },
};
DATA_KINDS.landscape = pipesKind(landscapeBase);

function textKind(more = {}) {
  return {
    view: 'text',
    ...more,
    read: (lines) => ({ text: lines.join('\n') }),
    write: (state) => state.text.split('\n'),
  };
}

const TEXT_PICKS = {
  regex: [['Email address', '^[\\w.+-]+@[\\w-]+\\.[a-z]{2,}$'], ['Whole number', '^-?\\d+$'], ['Decimal number', '^-?\\d+(\\.\\d+)?$'], ['Date like 2027-03-14', '^\\d{4}-\\d{2}-\\d{2}$'], ['Time like 09:30', '^([01]\\d|2[0-3]):[0-5]\\d$'], ['Web address', '^https?://[^\\s/]+(/\\S*)?$'], ['Phone number', '^\\+?[\\d ]{7,15}$']],
  grammar: [['Number', 'number = [ "-" ] digits [ "." digits ] ;\ndigits = digit { digit } ;\ndigit = "0" .. "9" ;'], ['List of names', 'list = name { "," name } ;\nname = letter { letter } ;\nletter = "a" .. "z" ;'], ['Sum', 'sum = term { ( "+" | "-" ) term } ;\nterm = "a" | "b" | "c" ;']],
  pseudocode: [['Add up numbers', 'total <- 0\nFOR i <- 1 TO 10\n    total <- total + i\nEND FOR\nOUTPUT total'], ['Find the largest', 'max <- A[0]\nFOR i <- 1 TO n - 1\n    IF A[i] > max THEN\n        max <- A[i]\n    END IF\nEND FOR\nOUTPUT max'], ['Repeat until correct', 'REPEAT\n    INPUT guess\nUNTIL guess = secret\nOUTPUT "Correct"']],
  mermaid: [['Branches of work', 'gitGraph\n  commit id: "Outline"\n  branch draft\n  commit id: "First draft"\n  checkout main\n  merge draft id: "Final"'], ['Pie chart', 'pie\n  "Yes" : 60\n  "No" : 40'], ['Messages between people', 'sequenceDiagram\n  Ana->>Ben: Hello\n  Ben-->>Ana: Hi'], ['Steps with a choice', 'flowchart TD\n  A[Start] --> B{Ready?}\n  B -- yes --> C[Go]\n  B -- no --> A'], ['User journey', 'journey\n  title Morning\n  section Home\n    Wake up: 3: Me\n    Breakfast: 5: Me'], ['Topics over time', 'timeline\n  title Milestones\n  2020 : Start\n  2024 : Launch']],
  music: [['Scale of C', 'X:1\nM:4/4\nL:1/4\nK:C\nCDEF|GABc|'], ['Twinkle, Twinkle', 'X:1\nM:4/4\nL:1/4\nK:C\nCCGG|AAG2|FFEE|DDC2|'], ['Ode to Joy', 'X:1\nM:4/4\nL:1/4\nK:G\nBBcd|dcBA|GGAB|B3/2A/2A2|'], ['Chords', 'X:1\nM:4/4\nL:1\nK:C\n[CEG]|[FAc]|[GBd]|[CEG]|'], ['Simple rhythm', 'X:1\nM:4/4\nL:1/8\nK:C\nB2B2 BBB2|B4 B4|']],
  molecule: [['Water', 'O'], ['Ethanol', 'CCO'], ['Ethanoic acid', 'CC(=O)O'], ['Benzene', 'c1ccccc1'], ['Glucose', 'OCC1OC(O)C(O)C(O)C1O'], ['Aspirin', 'CC(=O)Oc1ccccc1C(=O)O'], ['Caffeine', 'Cn1cnc2c1c(=O)n(C)c(=O)n2C'], ['Paracetamol', 'CC(=O)Nc1ccc(O)cc1']],
  binarith: [['Add', '0110 + 0111'], ['Subtract', '1010 - 0011'], ['Multiply', '101 x 11']],
};

Object.assign(DATA_KINDS, {
  regex: textKind({ label: 'Pattern', picks: TEXT_PICKS.regex, exact: true }),
  grammar: textKind({ label: 'Rules', picks: TEXT_PICKS.grammar, exact: true }),
  pseudocode: textKind({ label: 'Steps', picks: TEXT_PICKS.pseudocode, exact: true }),
  mermaid: textKind({ label: 'Diagram', picks: TEXT_PICKS.mermaid, exact: true }),
  binarith: textKind({ label: 'Sum', picks: TEXT_PICKS.binarith }),
  ieee754: textKind({ label: 'Number' }),
  huffman: textKind({ label: 'Message' }),
  cryptogram: textKind({ label: 'Message' }),
  scansion: textKind({ label: 'Lines' }),
});

const GEOMETRY_PARTS = [['triangle', 'Triangle'], ['polygon', 'Polygon'], ['quadrilateral', 'Quadrilateral'], ['shade', 'Shaded'], ['segment', 'Segment'], ['line', 'Line'], ['ray', 'Ray'], ['dashed', 'Dashed line'], ['angle', 'Angle'], ['right angle', 'Right angle'], ['equal', 'Equal sides'], ['parallel', 'Parallel'], ['label', 'Length'], ['circle', 'Circle'], ['tangent at', 'Tangent at']];
const GEOMETRY_JOIN = { angle: ': ', 'right angle': ': ', label: ': ', circle: ' ' };

function geometryPart(text) {
  const lower = text.toLowerCase();
  const sort = GEOMETRY_PARTS.map(([word]) => word).find((word) => lower.startsWith(`${word} `));
  if (!sort) return null;
  const rest = text.slice(sort.length).trim();
  if (sort === 'circle') {
    const found = rest.match(/^([A-Z]\w*)\s+([\d.]+)$/);
    return found ? { sort, names: found[1], size: found[2] } : null;
  }
  const at = GEOMETRY_JOIN[sort] ? rest.indexOf(':') : -1;
  return { sort, names: at < 0 ? rest : rest.slice(0, at).trim(), size: at < 0 ? '' : rest.slice(at + 1).trim() };
}

const PERSON = String.raw`([^()+=&]+?)\s*(?:\(([^()]*)\))?`;
const personText = (name, note) => `${name.trim()}${note.trim() ? ` (${note.trim()})` : ''}`;
const SEXES = [['male', 'Male'], ['female', 'Female'], ['unknown', 'Unknown']];
const TRAITS = [['', 'None'], ['affected', 'Affected'], ['carrier', 'Carrier'], ['deceased', 'Deceased']];

function personTraits(text) {
  const words = String(text || '').split(',').map((word) => word.trim()).filter(Boolean);
  const sex = words.length && SEXES.some(([word]) => word === words[0].toLowerCase()) ? words.shift().toLowerCase() : '';
  return [sex, words.join(', ')];
}

const traitsText = (sex, state) => [sex, state].filter(Boolean).join(', ');
const FREE = (placeholder) => ({ fields: [{ key: 'text', placeholder, grow: 1 }], parse: (text) => ({ text }), build: (item) => item.text });

Object.assign(ROW_KINDS, {
  familytree: lineKind({
    outline: true,
    types: {
      item: { fields: [TEXT('name', 'Name', { grow: 3 }), TEXT('years', 'Years', { optional: true })], parse: match(new RegExp(`^${PERSON}$`), ['name', 'years']), build: (item) => personText(item.name, item.years) },
      couple: { fields: [TEXT('name', 'Name', { grow: 3 }), TEXT('years', 'Years', { optional: true }), TEXT('partner', 'Partner', { grow: 3, line: 2, optional: true, as: 'name' }), TEXT('born', 'Years', { line: 2, optional: true, as: 'years' })], parse: match(new RegExp(`^${PERSON}\\s+\\+\\s+${PERSON}$`), ['name', 'years', 'partner', 'born']), build: (item) => [personText(item.name, item.years), item.partner.trim() ? personText(item.partner, item.born) : ''].filter(Boolean).join(' + ') },
    },
    add: [{ type: 'item', label: 'Person' }, { type: 'couple', label: 'Partner', turn: (item) => (item.type === 'item' ? Object.assign(item, { type: 'couple', partner: '', born: '' }) : null) }],
    sample: { type: 'item', depth: 1, name: 'Ron', years: '1980' },
  }),
  pedigree: lineKind({
    outline: true,
    types: {
      item: { fields: [TEXT('name', 'Name', { grow: 3 }), PICK('sex', 'Sex', SEXES), PICK('trait', 'Trait', TRAITS)], parse: (text) => {
        const found = text.match(new RegExp(`^${PERSON}$`));
        const [sex, trait] = personTraits(found && found[2]);
        return found && { name: found[1], sex, trait };
      }, build: (item) => personText(item.name, traitsText(item.sex, item.trait)) },
      couple: { fields: [TEXT('name', 'Name', { grow: 3 }), PICK('sex', 'Sex', SEXES), PICK('trait', 'Trait', TRAITS), TEXT('partner', 'Partner', { grow: 3, line: 2, optional: true, as: 'name' }), PICK('sex2', 'Sex', SEXES, { line: 2, as: 'sex' }), PICK('trait2', 'Trait', TRAITS, { line: 2, as: 'trait' })], parse: (text) => {
        const found = text.match(new RegExp(`^${PERSON}\\s+\\+\\s+${PERSON}$`));
        if (!found) return null;
        const [sex, trait] = personTraits(found[2]);
        const [sex2, trait2] = personTraits(found[4]);
        return { name: found[1], sex, trait, partner: found[3], sex2, trait2 };
      }, build: (item) => [personText(item.name, traitsText(item.sex, item.trait)), item.partner.trim() ? personText(item.partner, traitsText(item.sex2, item.trait2)) : ''].filter(Boolean).join(' + ') },
    },
    add: [{ type: 'item', label: 'Person' }, { type: 'couple', label: 'Partner', turn: (item) => (item.type === 'item' ? Object.assign(item, { type: 'couple', partner: '', sex2: item.sex === 'male' ? 'female' : 'male', trait2: '' }) : null) }],
    sample: { type: 'item', depth: 1, name: 'Hal', sex: 'male', trait: '' },
  }),
  geometry: lineKind({
    types: {
      point: { fields: [{ key: 'name', placeholder: 'A', grow: 2 }, { sep: 'x' }, { key: 'x', placeholder: '0', grow: 1 }, { sep: 'y' }, { key: 'y', placeholder: '0', grow: 1 }], parse: match(/^([A-Z][\w']*)\s*\(\s*([^(),]+?)\s*,\s*([^(),]+?)\s*\)$/, ['name', 'x', 'y']), build: (item) => `${item.name.trim()} (${item.x.trim()}, ${item.y.trim()})` },
      part: { fields: [PICK('sort', '', GEOMETRY_PARTS), { key: 'names', placeholder: 'A B C', grow: 2 }, { key: 'size', placeholder: 'Value', grow: 1, optional: true, hush: true }], parse: geometryPart, build: (item) => `${item.sort} ${item.names.trim()}${item.size.trim() && GEOMETRY_JOIN[item.sort] ? `${GEOMETRY_JOIN[item.sort]}${item.size.trim()}` : ''}` },
      free: FREE('A B'),
    },
    add: ADD(['point', 'Point'], ['part', 'Shape or mark']),
    sample: { type: 'point', name: 'D', x: '1', y: '1' },
  }),
  transformation: lineKind({
    types: {
      reflect: { fields: [{ sep: 'Reflect in' }, { key: 'at', placeholder: 'the y-axis', grow: 1, suggest: ['the x-axis', 'the y-axis', 'y = x', 'y = -x', 'x = 2', 'y = -1'] }], parse: match(/^reflect in (.+)$/i, ['at']), build: (item) => `reflect in ${item.at.trim()}` },
      rotate: { fields: [{ sep: 'Rotate' }, { key: 'angle', placeholder: '90°', grow: 1 }, PICK('way', '', [['clockwise', 'Clockwise'], ['anticlockwise', 'Anticlockwise']]), { sep: 'About', line: 2 }, { key: 'at', placeholder: '(0, 0)', grow: 1, line: 2 }], parse: match(/^rotate (\S+) (clockwise|anticlockwise) about (.+)$/i, ['angle', 'way', 'at']), build: (item) => `rotate ${item.angle.trim()} ${item.way} about ${item.at.trim()}` },
      enlarge: { fields: [{ sep: 'Enlarge by' }, { key: 'by', placeholder: '2', grow: 1 }, { sep: 'about' }, { key: 'at', placeholder: '(0, 0)', grow: 1 }], parse: match(/^enlarge (\S+) about (.+)$/i, ['by', 'at']), build: (item) => `enlarge ${item.by.trim()} about ${item.at.trim()}` },
      move: { fields: [{ sep: 'Move x by' }, { key: 'x', placeholder: '3', grow: 1 }, { sep: 'y by' }, { key: 'y', placeholder: '-2', grow: 1 }], parse: match(/^translate \(\s*([^(),]+?)\s*,\s*([^(),]+?)\s*\)$/i, ['x', 'y']), build: (item) => `translate (${item.x.trim()}, ${item.y.trim()})` },
      free: FREE('Transformation'),
    },
    add: ADD(['reflect', 'Reflect'], ['rotate', 'Rotate'], ['enlarge', 'Enlarge'], ['move', 'Move']),
    sample: { type: 'move', x: '1', y: '1' },
  }),
  motiongraphs: lineKind({
    types: {
      item: { fields: [TEXT('time', 'Time', { placeholder: '4 s' }), PICK('way', 'Motion', [['at', 'Speeding up'], ['steady', 'Steady'], ['braking at', 'Slowing down']]), TEXT('size', 'Acceleration', { placeholder: '2 m/s^2', optional: true })], parse: match(/^(.+?)\s+(at|steady|braking at)(?:\s+(.+))?$/i, ['time', 'way', 'size']), build: (item) => `${item.time.trim()} ${item.way}${item.way !== 'steady' && item.size.trim() ? ` ${item.size.trim()}` : ''}` },
      free: FREE('Stage'),
    },
    add: ADD(['item', 'Stage']),
    sample: { type: 'item', time: '3 s', way: 'steady', size: '' },
  }),
  tape: lineKind({
    types: {
      item: { fields: [TEXT('state', 'State', { placeholder: 'q1', grow: 1, optional: true }), TEXT('cells', 'Cells', { grow: 5 }), COUNT('head', 'Head at', { optional: true })], parse: (text) => {
        const found = text.match(/^(?:([^:\s]+)\s*:\s*)?(.+)$/);
        const cells = found[2].match(/\[[^\]]*\]|\S+/g);
        const head = cells.findIndex((cell) => cell.startsWith('['));
        return { state: found[1] || '', cells: cells.map((cell) => cell.replace(/^\[\s*|\s*\]$/g, '') || '_').join(' '), head: head < 0 ? '' : String(head + 1) };
      }, build: (item) => `${item.state.trim() ? `${item.state.trim()}: ` : ''}${item.cells.trim().split(/\s+/).map((cell, index) => (String(index + 1) === String(item.head).trim() ? `[${cell}]` : cell)).join(' ')}` },
      free: FREE('Step'),
    },
    add: ADD(['item', 'Step']),
    sample: { type: 'item', state: 'q2', cells: '1 1 1 1', head: '3' },
  }),
  kmap: lineKind({
    types: {
      cells: { fields: [PICK('sort', '', [['m', 'Ones'], ['d', "Don't care"], ['zeros', 'Zeros']]), { key: 'cells', kind: 'chips', sep: ',', add: 'Cell', grow: 3 }], parse: match(/^(m|d|zeros)\(\s*(\d[\d,\s]*?)\s*\)$/, ['sort', 'cells']), build: (item) => `${item.sort}(${item.cells.trim()})` },
      rule: { fields: [{ key: 'text', placeholder: 'A AND NOT B', grow: 1 }], parse: (text) => ({ text }), build: (item) => item.text },
    },
    add: ADD(['cells', 'Cells'], ['rule', 'Expression']),
    sample: { type: 'cells', sort: 'd', cells: '9' },
  }),
  matrix: lineKind({
    types: {
      grid: { fields: [{ key: 'name', placeholder: 'A', grow: 1 }, { sep: '=' }, { key: 'cells', kind: 'matrix', grow: 5 }], parse: match(/^([A-Za-z]\w*)\s*=\s*\[\s*([^[\]]+?)\s*\]$/, ['name', 'cells']), build: (item) => `${item.name.trim()} = [${item.cells.trim()}]` },
      sum: { fields: [{ sep: 'Work out' }, { key: 'text', placeholder: 'AB', grow: 1 }], parse: (text) => ({ text }), build: (item) => item.text },
    },
    add: ADD(['grid', 'Matrix'], ['sum', 'Work out']),
    sample: { type: 'grid', name: 'C', cells: '1 0; 0 1' },
    blank: (type, prev, items) => {
      if (type !== 'grid') return null;
      const taken = (items || []).map((item) => item.name);
      return { type, depth: 0, name: [...'ABCDEFGH'].find((name) => !taken.includes(name)) || '', cells: '' };
    },
  }),
});

ROW_KINDS.circuit.types.item.fields[1] = { key: 'b', label: 'Components', kind: 'chips', sep: ',', add: 'Part', grow: 4, suggest: ['switch', 'bulb', 'resistor 10 ohm', 'variable resistor', 'ammeter', 'voltmeter', 'motor', 'capacitor', 'diode', 'cell'] };

DATA_KINDS.freqtable = downKind({ name: 'Values', row: 'Value', col: '', nameless: true, lockHead: true });

['plot', 'piecewise', 'parametric', 'polarplot', 'region', 'slopefield', 'triggraph', 'seqplot', 'riemann', 'matrix', 'simultaneous', 'working', 'valuetable', 'formulas', 'argand', 'coordplane', 'numberline', 'vectors', 'motiongraphs', 'uncertainty', 'variables', 'riskassessment', 'triangle'].forEach((kind) => {
  if (ROW_KINDS[kind]) ROW_KINDS[kind].maths = true;
});

const ROW_LINES = {
  actions: [['action'], ['owner', 'due', 'status']],
  timetable: [['col', 'from', 'to'], ['what', 'note']],
  risks: [['risk'], ['chance', 'impact', 'owner'], ['plan']],
  issues: [['issue', 'priority'], ['owner', 'raised', 'status']],
  versions: [['version', 'date', 'by'], ['changes']],
  decisions: [['date', 'decision'], ['by', 'reason']],
  expenses: [['what', 'amount'], ['date', 'kind']],
  scorecard: [['objective', 'target'], ['measure', 'initiative']],
  interview: [['name', 'weight', 'score'], ['note']],
  pricelist: [['name', 'price'], ['note']],
  transcript: [['time', 'who'], ['text']],
  status: [['name', 'status'], ['owner', 'notes']],
  quotebank: [['quote', 'where'], ['technique', 'effect']],
  team: [['name', 'role'], ['email', 'phone']],
  readinglist: [['title', 'note'], ['link']],
  historiography: [['who', 'view'], ['evidence']],
  perspectives: [['who', 'view'], ['why']],
  keypeople: [['name', 'dates'], ['about']],
  translation: [['original'], ['literal', 'idiomatic']],
  riskassessment: [['hazard', 'risk'], ['control']],
  variables: [['kind', 'name'], ['how']],
  kpi: [['name', 'value'], ['before', 'better']],
  seq: [['from', 'reply', 'to'], ['msg']],
};

const ROW_LINKS = {
  erd: [['from', 'to'], ['a', 'b', 'label']],
};

const ROW_NAMES = {
  timetable: { what: 'Session', note: 'Room or leader' },
  transcript: { time: 'Time', who: 'Speaker', text: 'Words' },
  seq: { msg: 'Message' },
};

function rowShapes(kind) {
  const spec = (DATA_KINDS[kind] && DATA_KINDS[kind].spec) || ROW_KINDS[kind];
  return (spec && spec.types) || {};
}

Object.entries(ROW_LINES).forEach(([kind, lines]) => {
  const spec = { types: rowShapes(kind) };
  if (!spec.types.item) return;
  spec.types.item.fields.forEach((field) => {
    const at = lines.findIndex((keys) => keys.includes(field.key));
    if (at < 0) return;
    field.line = at + 1;
    const named = (ROW_NAMES[kind] || {})[field.key];
    if (named) field.label = named;
  });
});

Object.entries(ROW_LINKS).forEach(([kind, lines]) => {
  let near = 1;
  rowShapes(kind).link.fields.forEach((field) => {
    if (field.key) near = lines.findIndex((keys) => keys.includes(field.key)) + 1;
    field.line = near;
  });
});

function dataList(kind) {
  const spec = ROW_KINDS[kind];
  if (!spec) return null;
  if (spec.grid) return pipesKind(spec, { row: 'Row', col: 'Column' });
  return { view: 'list', spec, read: (lines) => spec.read.call(spec, lines), write: (items) => spec.write.call(spec, items) };
}

function dataMade(editor, kind, model) {
  const state = editor.read.call(editor, model.body, model);
  if (!state) return null;
  if (editor.view === 'list') {
    state.forEach((item) => {
      if (item.type === 'raw' && rowComment(item.text)) item.quiet = true;
      if (editor.spec && !rowComplete(editor.spec, item)) item.kept = true;
    });
  }
  const canon = dataLines(editor, state);
  DATA_ORIGIN.set(state, { source: model.body.slice(), canon });
  return { editor, state };
}

function dataLines(editor, state) {
  if (editor.view !== 'list' || !editor.spec || editor.spec.keep) return editor.write.call(editor, state);
  const kept = state.filter((item) => item.kept || item.type === 'gap' || rowComplete(editor.spec, item));
  return editor.write.call(editor, Object.assign(kept, { meta: state.meta, form: state.form, lead: state.lead }));
}

function dataOpen(kind, model) {
  const list = [DATA_KINDS[kind], DATA_KINDS[kind] && DATA_KINDS[kind].other, dataList(kind)].filter(Boolean);
  for (const editor of list) {
    const made = dataMade(editor, kind, model);
    if (!made) continue;
    const rows = editor.view === 'list' ? made.state.filter((item) => !item.quiet) : [];
    const lost = rows.filter((item) => item.type === 'raw').length;
    if (rows.length && lost * 2 > rows.length) continue;
    return made;
  }
  return null;
}

function dataSave(made, model) {
  const { editor, state } = made;
  const origin = DATA_ORIGIN.get(state);
  if (editor.sync) editor.sync.call(editor, state, model);
  const next = dataLines(editor, state);
  model.body = origin ? linesPatch(origin.source, origin.canon, next) : next;
  return model.body;
}

function dataHeld(kind) {
  const made = DATA_KINDS[kind];
  if (!made) return [];
  const spec = made.spec || {};
  return [spec.option, spec.firstFrom, spec.first && spec.first.option, ...(made.options || []), spec.share ? 'columns' : ''].filter(Boolean);
}

function dataKnown(kind) {
  return Boolean(DATA_KINDS[kind] || ROW_KINDS[kind]);
}

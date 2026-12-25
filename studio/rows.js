let rowsListId = 0;
const ROW_FIELDS = {};

function rowsDepth(spec, item) {
  if (spec.outline) return item.depth || 0;
  const shape = spec.types[item.type];
  return shape && shape.depth ? shape.depth : 0;
}

function rowsShape(spec, item) {
  return spec.types[item.type] || RAW_TYPE;
}

function rowsEnd(spec, items, index) {
  const depth = rowsDepth(spec, items[index]);
  let end = index + 1;
  if (!spec.outline && !rowsShape(spec, items[index]).group) return end;
  while (end < items.length && rowsDepth(spec, items[end]) > depth) end += 1;
  return end;
}

function rowsNest(spec, type, prev) {
  const shape = spec.types[type] || {};
  const depth = prev ? prev.depth || 0 : 0;
  if (shape.at !== undefined) return shape.at;
  if (shape.under && prev && prev.type === shape.under) return depth + 1;
  return Math.max(shape.depth || 0, depth);
}

function rowsHome(spec, items, type, current) {
  const shape = spec.types[type] || {};
  if (!spec.outline || !shape.depth) return items.length;
  let owner = current >= 0 && current < items.length ? current : items.length - 1;
  while (owner >= 0 && (rowsDepth(spec, items[owner]) >= shape.depth || items[owner].type !== 'box')) owner -= 1;
  if (owner < 0) owner = items.map((item) => item.type).lastIndexOf('box');
  return owner < 0 ? items.length : rowsEnd(spec, items, owner);
}

function rowsFilled(item) {
  return Object.entries(item).some(([key, value]) => !['type', 'depth', 'mark', 'style', 'chain', 'way', 'reply', 'word', 'done', 'sight', 'how', 'sort', 'tol', 'lead', 'kept', 'quiet', 'level', 'sex', 'trait', 'sex2', 'trait2', 'a', 'b'].includes(key) && String(value ?? '').trim() !== '') || ['a', 'b'].some((key) => !['one', 'many', 'zero or one', 'one or many', 'zero or many'].includes(item[key]) && String(item[key] ?? '').trim() !== '');
}

const ROWS_ROOM = 318;

function rowsLines(fields, full) {
  if (full) return [fields];
  const groups = new Map();
  fields.forEach((field, index) => {
    const name = field.line === true ? `own ${index}` : `line ${field.line || 1}`;
    if (!groups.has(name)) groups.set(name, []);
    groups.get(name).push(field);
  });
  const place = (field, index) => (field.line === true ? (index ? 10 + index : 0) : field.line || 1);
  return [...groups.values()].sort((a, b) => place(a[0], fields.indexOf(a[0])) - place(b[0], fields.indexOf(b[0])));
}

function rowsMini(field) {
  return field.choices.every(([, label]) => String(label).length < 3);
}

function rowsSize(field, items) {
  if (field.sep && !field.key) return { fixed: 8 + field.sep.length * 7 };
  if (field.kind === 'check') return { fixed: 34 };
  if (field.kind === 'mark') return { fixed: 46 };
  if (field.kind === 'choice' && rowsMini(field)) return { fixed: 40 };
  if (field.kind === 'choice') return { fixed: Math.min(136, Math.max(String(field.label || '').length * 6.3 + 22, 44 + Math.max(...field.choices.map(([, label]) => String(label).length)) * 7)) };
  if (field.kind && field.kind !== 'number' && field.kind !== 'lines') return { least: field.kind === 'file' ? 96 : 110, share: 24 * (field.grow || 1) };
  let longest = String(field.label || '').length;
  let word = longest * 1.15;
  items.forEach((item) => {
    String(item[field.key] ?? '').split(' | ').forEach((text) => {
      longest = Math.max(longest, text.length);
      text.split(/\s+/).forEach((part) => {
        word = Math.max(word, part.length);
      });
    });
  });
  const number = field.kind === 'number' || field.number;
  return { least: Math.min(116, Math.max(number ? 50 : 46, word * 7.2 + 26)), share: number ? Math.min(12, Math.max(5, longest)) : Math.min(44, Math.max(6, longest)) };
}

const ROWS_NUMBER = /^[-+\u2212]?[$\u00a3\u20ac]?[\d.,\s]*\d[\d.,]*\s*(?:%|[x\u00d7*]\s*[\d.,]+)?$/;

function rowsNumeric(field, items) {
  if (!field.key || field.kind && field.kind !== 'number') return false;
  if (field.kind === 'number' || field.number) return true;
  const filled = items.map((item) => String(item[field.key] ?? '').trim()).filter(Boolean);
  return filled.length > 1 && filled.filter((text) => ROWS_NUMBER.test(text)).length * 3 >= filled.length * 2 && ROWS_NUMBER.test(filled[0]);
}

function rowsWiden(size, other) {
  if (size.fixed) return { fixed: Math.max(size.fixed, other.fixed || 0) };
  return { least: Math.max(size.least, other.least || 0), share: Math.max(size.share, other.share || 0) };
}

function rowsColumns(fields, groups, full, depth = 0) {
  if (fields.length === 1) return 'minmax(0, 1fr)';
  const sizes = groups.map((group) => group.fields.map((field) => rowsSize(field, group.items))).reduce((all, next) => all.map((size, at) => rowsWiden(size, next[at])));
  if (sizes[0].fixed) sizes[0].fixed += depth * 18 + (fields[0].key ? 0 : 8);
  else sizes[0].least += depth * 18;
  const fixed = sizes.reduce((total, size) => total + (size.fixed || 0), 0);
  const least = sizes.reduce((total, size) => total + (size.least || 0), 0);
  const scale = full || !least ? 1 : Math.min(1, Math.max(0.3, (ROWS_ROOM - fixed) / least));
  return sizes.map((size) => (size.fixed ? `${Math.round(size.fixed)}px` : `minmax(${Math.floor(size.least * scale)}px, ${size.share}fr)`)).join(' ');
}

function rowsPlan(spec, items, full) {
  const groups = new Map();
  const sign = (shape) => shape.fields.map((field) => `${field.key}${field.line || ''}`).join(' ');
  items.forEach((item) => {
    const shape = rowsShape(spec, item);
    const name = sign(shape);
    if (!groups.has(name)) groups.set(name, { shape, items: [] });
    groups.get(name).items.push(item);
  });
  const alike = (fields) => fields.map((field) => field.as || field.key || field.sep).join(' ');
  const lines = new Map();
  groups.forEach((group) => {
    group.depth = Math.min(4, Math.max(0, ...group.items.map((item) => rowsDepth(spec, item))));
    rowsLines(group.shape.fields, full).forEach((fields) => {
      const name = alike(fields);
      if (!lines.has(name)) lines.set(name, []);
      lines.get(name).push({ fields, items: group.items, depth: group.depth });
    });
  });
  const made = new Map();
  return (shape) => {
    const name = sign(shape);
    if (!made.has(name)) {
      const own = (groups.get(name) || { items: [] }).items;
      made.set(name, rowsLines(shape.fields, full).map((fields) => {
        const near = lines.get(alike(fields)) || [{ fields, items: own, depth: 0 }];
        const beside = fields.some((field) => field.sep && !field.key);
        return {
          fields,
          columns: rowsColumns(fields, near, full, Math.max(...near.map((group) => group.depth))),
          numeric: new Set(fields.filter((field, at) => !beside && (at || field.number || field.kind === 'number') && rowsNumeric(field, own)).map((field) => field.key)),
        };
      }));
    }
    return made.get(name);
  };
}

const ROWS_GROW = typeof CSS !== 'undefined' && CSS.supports && CSS.supports('field-sizing', 'content');

function rowsFit(area) {
  if (ROWS_GROW || !area.isConnected || !area.clientWidth) return;
  area.style.height = 'auto';
  area.style.height = `${area.scrollHeight}px`;
}

function growArea(props, value) {
  const area = h('textarea', { rows: '1', spellcheck: 'false', ...props });
  area.value = value;
  if (!ROWS_GROW) {
    area.addEventListener('input', () => rowsFit(area));
    new ResizeObserver(() => rowsFit(area)).observe(area);
  }
  return area;
}

function rowsChoice(item, field, ctx) {
  const value = item[field.key] ?? '';
  const choices = field.choices.map(([v, label]) => ({ value: v, label }));
  const same = (choice) => choice.value.toLowerCase() === String(value).toLowerCase();
  if (!choices.some(same)) choices.push({ value, label: value || 'None' });
  const pick = dropdown({
    choices,
    value: choices.find(same).value,
    onPick: (picked) => {
      item[field.key] = picked;
      ctx.changed(true);
    },
  });
  pick.dataset.k = field.key;
  pick.classList.toggle('mini', rowsMini(field));
  return pick;
}

function rowsFile(item, field, ctx) {
  const value = item[field.key] ?? '';
  const url = value && typeof fileUrl === 'function' ? fileUrl(value) : '';
  const thumb = h('span', { class: 'rw-thumb' });
  if (url && /\.(png|jpe?g|gif|webp|bmp|svg)$/i.test(value)) thumb.append(h('img', { src: url, alt: '' }));
  else thumb.innerHTML = icon('image', 16);
  const choose = h('button', { type: 'button', class: 'rw-file', title: value || 'Choose image', onclick: async () => {
    const home = S.path;
    const [file] = (await chooseFiles({ accept: field.accept || '', bytes: true })) || [];
    if (!file) return;
    const path = await upload(file);
    if (!path || S.path !== home) return;
    item[field.key] = path;
    ctx.changed(true);
    ctx.render();
  } }, thumb, h('span', { text: value ? value.split(/[\\/]/).pop() : 'Choose image' }));
  return choose;
}

const MATHS_UP = { '-': '\u207b', 0: '\u2070', 1: '\u00b9', 2: '\u00b2', 3: '\u00b3', 4: '\u2074', 5: '\u2075', 6: '\u2076', 7: '\u2077', 8: '\u2078', 9: '\u2079' };
const MATHS_DOWN = Object.fromEntries(Object.entries(MATHS_UP).map(([plain, raised]) => [raised, plain]));

function mathsShow(text) {
  return String(text ?? '')
    .replace(/<=/g, '\u2264')
    .replace(/>=/g, '\u2265')
    .replace(/ \+- /g, ' \u00b1 ')
    .replace(/(?<![A-Za-z])pi(?![A-Za-z])/g, '\u03c0')
    .replace(/(?<![A-Za-z])theta(?![A-Za-z])/g, '\u03b8')
    .replace(/\^(-?\d+)(?!\.?\d)/g, (whole, digits) => [...digits].map((digit) => MATHS_UP[digit]).join(''));
}

function mathsWrite(text) {
  return String(text ?? '')
    .replace(/\u2264/g, '<=')
    .replace(/\u2265/g, '>=')
    .replace(/\u00b1/g, '+-')
    .replace(/(?<=[A-Za-z])(?=[\u03c0\u03b8])|(?<=[\u03c0\u03b8])(?=[A-Za-z])/g, ' ')
    .replace(/\u03c0/g, 'pi')
    .replace(/\u03b8/g, 'theta')
    .replace(/[\u207b\u2070\u00b9\u00b2\u00b3\u2074-\u2079]+/g, (raised) => `^${[...raised].map((digit) => MATHS_DOWN[digit]).join('')}`);
}

function rowsText(item, field, ctx) {
  const lines = field.kind === 'lines';
  const shown = ctx.maths ? mathsShow(item[field.key]) : String(item[field.key] ?? '');
  const area = growArea({ class: 'rw-in', placeholder: ctx.maths ? mathsShow(field.placeholder || field.label) : field.placeholder || field.label || '', 'data-k': field.key, 'aria-label': field.label || field.placeholder || '' }, lines ? shown.split(/\s*\|\s*/).join('\n') : shown);
  area.addEventListener('input', () => {
    if (!lines && /\n/.test(area.value)) area.value = area.value.replace(/\s*\n\s*/g, ' ');
    item[field.key] = lines ? area.value.split('\n').map((part) => part.trim().replace(/\|/g, '/')).join(' | ') : ctx.maths ? mathsWrite(area.value) : area.value;
    ctx.changed(false);
  });
  if (ctx.maths) {
    area.addEventListener('blur', () => {
      const clean = mathsShow(item[field.key]);
      if (area.value !== clean) area.value = clean;
    });
  }
  return area;
}

function rowsNumber(item, field, ctx) {
  const input = h('input', { type: 'text', inputmode: 'decimal', class: 'rw-in rw-num', spellcheck: 'false', placeholder: field.placeholder || field.label || '', 'data-k': field.key, 'aria-label': field.label || field.placeholder || '' });
  input.value = item[field.key] ?? '';
  input.addEventListener('input', () => {
    item[field.key] = input.value;
    ctx.changed(false);
  });
  return input;
}

function rowsLine(item, field, ctx) {
  const input = h('input', { type: 'text', class: 'rw-in', spellcheck: 'false', placeholder: field.placeholder || field.label || '', 'data-k': field.key, 'aria-label': field.label || field.placeholder || '' });
  input.value = item[field.key] ?? '';
  const suggest = typeof field.suggest === 'function' ? field.suggest(ctx.model) : field.suggest;
  if (suggest && suggest.length) {
    rowsListId += 1;
    const list = h('datalist', { id: `rw-list-${rowsListId}` }, suggest.map((text) => h('option', { value: text })));
    input.setAttribute('list', list.id);
    ctx.lists.append(list);
  }
  if (field.size === 'auto') {
    const fit = () => {
      input.style.width = `${Math.max(1.4, input.value.length + 0.4)}ch`;
    };
    fit();
    input.addEventListener('input', fit);
  }
  input.addEventListener('input', () => {
    item[field.key] = input.value;
    ctx.changed(false);
  });
  return input;
}

function rowsInput(item, field, ctx) {
  let control;
  if (field.kind === 'check') {
    control = h('input', { type: 'checkbox', 'data-k': field.key, 'aria-label': 'Done' });
    control.checked = Boolean(item[field.key]);
    control.addEventListener('change', () => {
      item[field.key] = control.checked;
      ctx.changed(true);
    });
  } else if (field.kind === 'choice') control = rowsChoice(item, field, ctx);
  else if (field.kind === 'file') control = rowsFile(item, field, ctx);
  else if (ROW_FIELDS[field.kind]) control = ROW_FIELDS[field.kind](item, field, ctx);
  else if (field.kind === 'number' || field.number) control = rowsNumber(item, field, ctx);
  else if (field.suggest || field.size === 'auto') control = rowsLine(item, field, ctx);
  else control = rowsText(item, field, ctx);
  const names = ['rw-cell'];
  if (field.kind) names.push(`rw-${field.kind}`);
  if (field.line === true && !ctx.full) names.push('rw-line');
  if (!ctx.named.has(field.key) && !field.hush) names.push('rw-say');
  return h('div', { class: names.join(' ') }, control);
}

function rowsCalm() {
  return typeof motionCalm === 'function' && motionCalm();
}

function rowsScale(list) {
  const rect = list.getBoundingClientRect();
  return list.offsetWidth ? rect.width / list.offsetWidth : 1;
}

function rowsSettle(list, before, leaving) {
  const scale = rowsScale(list);
  const ease = typeof MOTION_EASE === 'string' ? MOTION_EASE : 'cubic-bezier(0.16, 1, 0.3, 1)';
  list.querySelectorAll(':scope > .rw-row[data-i]:not(.rw-ghost)').forEach((node) => {
    const was = before.get(node.rowItem);
    if (!was) {
      node.animate([{ opacity: 0, transform: 'translateY(-6px)' }, { opacity: 1, transform: 'none' }], { duration: 240, easing: ease });
      return;
    }
    const now = node.getBoundingClientRect();
    const dx = (was.left - now.left) / scale;
    const dy = (was.top - now.top) / scale;
    if (Math.abs(dx) < 0.5 && Math.abs(dy) < 0.5) return;
    node.animate([{ transform: `translate(${dx}px, ${dy}px)` }, { transform: 'none' }], { duration: 300, easing: ease });
  });
  const frame = list.getBoundingClientRect();
  leaving.forEach(({ node, rect }) => {
    node.classList.add('rw-ghost');
    node.inert = true;
    Object.assign(node.style, { position: 'absolute', left: `${(rect.left - frame.left) / scale}px`, top: `${(rect.top - frame.top) / scale}px`, width: `${rect.width / scale}px`, transform: '' });
    list.append(node);
    node.animate([{ opacity: 1, transform: 'none' }, { opacity: 0, transform: 'translateX(-10px) scale(0.98)' }], { duration: 200, easing: 'cubic-bezier(0.4, 0, 1, 1)', fill: 'forwards' }).finished.then(() => node.remove(), () => node.remove());
  });
}

function rowsEditor({ items, spec, model, onChange, title = '', onWide = null, full = false }) {
  const box = h('div', { class: `rw${spec.inline ? ' rw-inline' : ''}${spec.outline ? ' rw-outline' : ''}${spec.lead ? ' rw-boxes' : ''}` });
  const list = h('div', { class: 'rw-list' });
  const lists = h('div', { hidden: true });
  const foot = h('div', { class: 'rw-foot' });
  const names = h('div', { class: 'rw-names' });
  box.append(names, list, lists);
  const holder = h('div', { class: 'rw-hold' }, box, foot);
  const changed = (structural) => onChange(structural);
  const focusRow = (index, which = 0, atEnd = true) => {
    const row = list.querySelector(`.rw-row[data-i="${index}"]:not(.rw-ghost)`);
    if (!row) return;
    const inputs = [...row.querySelectorAll('.rw-in, button.drop, button.rw-file')];
    const blank = which === 'empty' ? inputs.find((input) => input.matches('.rw-in') && !input.value) : null;
    const target = blank || inputs[which === -1 ? inputs.length - 1 : which === 'empty' ? 0 : Math.min(which, inputs.length - 1)];
    if (!target) return;
    target.focus();
    if (target.setSelectionRange && target.type !== 'number') {
      const at = atEnd ? target.value.length : 0;
      target.setSelectionRange(at, at);
    }
  };
  const insert = (index, type, prev) => {
    const item = rowBlank(spec, type, prev, items);
    if (spec.outline) item.depth = rowsNest(spec, type, prev);
    items.splice(index, 0, item);
    changed(true);
    render();
    focusRow(index, 'empty', false);
  };
  const moveBlock = (start, end, slot) => {
    if (slot >= start && slot <= end) return false;
    const block = items.splice(start, end - start);
    const at = slot > start ? slot - block.length : slot;
    if (spec.outline) {
      const before = at > 0 ? items[at - 1] : null;
      const limit = before ? (before.depth || 0) + 1 : 0;
      const shift = Math.min(0, limit - (block[0].depth || 0));
      if (shift) block.forEach((item) => { item.depth = Math.max(0, (item.depth || 0) + shift); });
    }
    items.splice(at, 0, ...block);
    changed(true);
    render();
    focusRow(at);
    return true;
  };
  const sibling = (index, direction) => {
    const depth = rowsDepth(spec, items[index]);
    if (direction < 0) {
      for (let j = index - 1; j >= 0; j -= 1) {
        const d = rowsDepth(spec, items[j]);
        if (d < depth) return -1;
        if (d === depth) return j;
      }
      return -1;
    }
    const end = rowsEnd(spec, items, index);
    if (end >= items.length || rowsDepth(spec, items[end]) !== depth) return -1;
    return rowsEnd(spec, items, end);
  };
  const paste = (index, key, text) => {
    const table = tableCsvRows(text, '\t');
    if (!table.length) return;
    const shape = rowsShape(spec, items[index]);
    const fields = shape.fields.filter((field) => field.key);
    const from = Math.max(0, fields.findIndex((field) => field.key === key));
    table.forEach((cells, r) => {
      let item = items[index + r];
      if (r > 0 && (!item || item.type !== items[index].type || rowsFilled(item))) {
        item = rowBlank(spec, items[index].type, items[index + r - 1], items);
        if (spec.outline) item.depth = items[index].depth || 0;
        items.splice(index + r, 0, item);
      }
      cells.forEach((value, c) => {
        const field = fields[from + c];
        if (!field) return;
        if (field.kind === 'check') item[field.key] = /^(yes|true|x|1|done)$/i.test(value);
        else if (field.kind === 'choice') {
          const hit = field.choices.find(([v, label]) => [v, label].some((word) => word.toLowerCase() === value.toLowerCase()));
          if (hit) item[field.key] = hit[0];
        } else item[field.key] = value;
      });
    });
    changed(true);
    render();
    focusRow(index + table.length - 1, 0);
  };
  const shiftDepth = (index, delta) => {
    if (!spec.outline) return;
    const item = items[index];
    const depth = item.depth || 0;
    if (delta > 0 && (index === 0 || depth > (items[index - 1].depth || 0))) return;
    if (delta < 0 && depth === 0) return;
    const end = rowsEnd(spec, items, index);
    for (let j = index; j < end; j += 1) items[j].depth = Math.max(0, (items[j].depth || 0) + delta);
    changed(true);
    render();
  };
  const remove = (index) => {
    const end = rowsShape(spec, items[index]).group ? rowsEnd(spec, items, index) : index + 1;
    const leaving = [...list.querySelectorAll(':scope > .rw-row[data-i]:not(.rw-ghost)')].slice(index, end).map((node) => ({ node, rect: node.getBoundingClientRect() }));
    items.splice(index, end - index);
    changed(true);
    render(leaving);
    focusRow(Math.max(0, index - 1), -1);
  };
  const keys = (event, index, which) => {
    const target = event.target;
    const text = target.matches('.rw-in');
    const item = items[index];
    const shape = rowsShape(spec, item);
    if (event.key === 'Enter' && text && !(event.shiftKey && target.closest('.rw-lines')) && !event.isComposing) {
      event.preventDefault();
      const type = shape.enter || item.type;
      insert(index + 1, type === 'raw' ? spec.add[0].type : type, item);
      return;
    }
    const single = shape.fields.filter((field) => field.key).length === 1;
    const nudge = (event.key === 'Tab' && single && text && !event.ctrlKey && !event.altKey) || ((event.key === 'ArrowLeft' || event.key === 'ArrowRight') && event.altKey);
    if (spec.outline && nudge) {
      event.preventDefault();
      shiftDepth(index, event.shiftKey || event.key === 'ArrowLeft' ? -1 : 1);
      focusRow(index, which);
      return;
    }
    if (event.key === 'Tab' && text && !event.shiftKey && !spec.outline && index === items.length - 1 && rowsFilled(item) && target === [...target.closest('.rw-row').querySelectorAll('.rw-in')].pop()) {
      event.preventDefault();
      insert(index + 1, item.type === 'raw' ? spec.add[0].type : shape.enter || item.type, item);
      return;
    }
    if (event.key === 'Backspace' && text && !target.value && !rowsFilled(item)) {
      event.preventDefault();
      remove(index);
      return;
    }
    if ((event.key === 'ArrowUp' || event.key === 'ArrowDown') && event.altKey) {
      event.preventDefault();
      const end = rowsEnd(spec, items, index);
      const slot = event.key === 'ArrowUp' ? sibling(index, -1) : sibling(index, 1);
      if (slot >= 0) moveBlock(index, end, slot);
      return;
    }
    if ((event.key === 'ArrowUp' || event.key === 'ArrowDown') && text && !event.shiftKey && !event.ctrlKey && !spec.inline && !target.closest('.rw-lines')) {
      const up = event.key === 'ArrowUp';
      const tall = target.tagName === 'TEXTAREA' && target.offsetHeight > 44;
      if (tall && target.selectionStart !== (up ? 0 : target.value.length)) return;
      event.preventDefault();
      const next = [...list.querySelectorAll(':scope > .rw-row[data-i]:not(.rw-ghost, [hidden])')];
      const at = next.findIndex((row) => row.contains(target)) + (up ? -1 : 1);
      if (next[at]) focusRow(Number(next[at].dataset.i), which);
    }
  };
  const drag = (event, index) => {
    if (event.button !== 0) return;
    event.preventDefault();
    const grip = event.currentTarget;
    grip.setPointerCapture(event.pointerId);
    const end = rowsEnd(spec, items, index);
    const rows = [...list.querySelectorAll(':scope > .rw-row[data-i]:not(.rw-ghost)')];
    rows.forEach((row) => row.getAnimations().forEach((anim) => anim.finish()));
    const rects = rows.map((row) => row.getBoundingClientRect());
    const scale = rowsScale(list);
    const lifted = rows.slice(index, end);
    const gap = parseFloat(getComputedStyle(list).rowGap) || 0;
    const span = lifted.reduce((total, row) => total + row.offsetHeight + gap, 0);
    const x0 = event.clientX;
    const y0 = event.clientY;
    const top0 = list.getBoundingClientRect().top;
    lifted.forEach((row) => row.classList.add('rw-dragging', 'rw-lifted'));
    box.classList.add('rw-sorting');
    const marker = h('div', { class: `rw-drop${spec.inline ? ' rw-drop-v' : ''}`, hidden: true });
    if (spec.inline) list.append(marker);
    let slot = -1;
    const move = (e) => {
      const y = e.clientY - list.getBoundingClientRect().top + top0;
      slot = items.length;
      for (let j = 0; j < rows.length; j += 1) {
        const rect = rects[j];
        const before = spec.inline ? y < rect.top || (y < rect.bottom && e.clientX < rect.left + rect.width / 2) : y < rect.top + rect.height / 2;
        if (before) {
          slot = j;
          break;
        }
      }
      if (spec.lead && slot === 0 && items[index].type !== spec.lead) slot = 1;
      const still = (slot >= index && slot <= end) || slot < 0;
      const dx = spec.inline ? (e.clientX - x0) / scale : 0;
      const dy = (y - y0) / scale;
      lifted.forEach((row) => {
        row.style.transform = `translate(${dx}px, ${dy}px)`;
      });
      if (spec.inline) {
        marker.hidden = still;
        const ref = rows[slot] || rows[rows.length - 1];
        marker.style.left = `${rows[slot] ? ref.offsetLeft - 4 : ref.offsetLeft + ref.offsetWidth + 2}px`;
        marker.style.top = `${ref.offsetTop}px`;
        marker.style.height = `${ref.offsetHeight}px`;
        return;
      }
      rows.forEach((row, j) => {
        if (j >= index && j < end) return;
        const shift = still ? 0 : slot > end && j >= end && j < slot ? -span : slot < index && j >= slot && j < index ? span : 0;
        row.style.transform = shift ? `translateY(${shift}px)` : '';
      });
    };
    const off = grabFollow(move);
    const up = (e) => {
      off();
      if (slot >= 0 && e.type === 'pointerup') move(e);
      grip.removeEventListener('pointermove', move);
      grip.removeEventListener('pointerup', up);
      grip.removeEventListener('pointercancel', up);
      marker.remove();
      const moving = slot >= 0 && !(slot >= index && slot <= end);
      if (moving) {
        moveBlock(index, end, slot);
        box.classList.remove('rw-sorting');
        return;
      }
      rows.forEach((row) => {
        row.classList.remove('rw-lifted');
        row.style.transform = '';
      });
      setTimeout(() => {
        box.classList.remove('rw-sorting');
        rows.forEach((row) => row.classList.remove('rw-dragging'));
      }, rowsCalm() ? 0 : 220);
    };
    grip.addEventListener('pointermove', move);
    grip.addEventListener('pointerup', up);
    grip.addEventListener('pointercancel', up);
  };
  const ctx = { model, lists, changed, full, maths: Boolean(spec.maths), named: new Set(), render: () => render() };
  const row = (item, index, plan) => {
    const shape = rowsShape(spec, item);
    const depth = rowsDepth(spec, item);
    const node = h('div', { class: `rw-row${shape.cls ? ` rw-${shape.cls}` : ''}${rowsFilled(item) ? '' : ' blank'}`, 'data-i': String(index), style: `--d:${depth}` });
    node.rowItem = item;
    node.hidden = Boolean(item.quiet);
    const grip = h('span', { class: 'rw-grip', title: 'Drag to move', html: icon('grip', 13) });
    grip.addEventListener('pointerdown', (event) => drag(event, index));
    let which = 0;
    const lines = plan(shape).map(({ fields, columns, numeric }) => {
      const cells = h('div', { class: 'rw-cells', style: spec.inline ? '' : `grid-template-columns:${columns}` });
      fields.forEach((field) => add(cells, field, numeric.has(field.key)));
      return cells;
    });
    function add(cells, field, numeric) {
      if (field.sep && !field.key) {
        cells.append(h('span', { class: 'rw-sep', text: field.sep }));
        return;
      }
      const cell = rowsInput(item, field, ctx);
      cell.classList.toggle('rw-figures', numeric);
      const at = which;
      cell.addEventListener('keydown', (event) => {
        if (!event.defaultPrevented) keys(event, index, at);
      });
      cell.addEventListener('input', () => {
        node.classList.toggle('blank', !rowsFilled(item));
        const next = items[index + 1];
        if (field.key !== 'to' || !next || !next.chain) return;
        next.from = item.to;
        const mate = node.nextElementSibling && node.nextElementSibling.querySelector('[data-k="from"]');
        if (mate) mate.value = item.to;
        changed(false);
      });
      cell.addEventListener('paste', (event) => {
        if (!event.target.matches('.rw-in')) return;
        const text = (event.clipboardData || window.clipboardData).getData('text/plain');
        if (!/[\t\n]/.test(text.trim()) || (field.kind === 'lines' && !/\t/.test(text))) return;
        event.preventDefault();
        paste(index, field.key, text);
      });
      cells.append(cell);
      which += 1;
    }
    node.addEventListener('focusin', () => {
      current = index;
    });
    const cut = h('button', { type: 'button', class: 'rw-cut', tabindex: '-1', title: shape.group ? 'Remove with its items' : 'Remove', 'aria-label': 'Remove', html: icon('close', 11), onclick: () => remove(index) });
    node.append(grip, ...lines, cut);
    return node;
  };
  const render = (leaving = []) => {
    const before = rowsCalm() || !list.isConnected ? null : new Map([...list.querySelectorAll(':scope > .rw-row[data-i]:not(.rw-ghost)')].filter((node) => node.rowItem).map((node) => [node.rowItem, node.getBoundingClientRect()]));
    lists.replaceChildren();
    list.replaceChildren();
    if (!items.some((item) => !item.quiet) && spec.add && spec.add.length) items.push(rowBlank(spec, spec.add[0].type, null, items));
    const plan = rowsPlan(spec, items, full);
    ctx.named = rowsNames(names, spec, title, plan, full);
    items.forEach((item, index) => {
      list.append(row(item, index, plan));
      if (!spec.lead) return;
      const owner = rowsOwner(index);
      if (owner < 0) return;
      const shape = rowsShape(spec, items[owner]);
      const end = rowsEnd(spec, items, owner);
      if (!shape.child || index !== end - 1) return;
      list.append(h('button', {
        type: 'button',
        class: 'rw-add rw-addin',
        style: '--d:1',
        html: `${icon('plus', 13)}<span>${shape.childLabel || 'Item'}</span>`,
        onclick: () => insert(end, shape.child, items[end - 1]),
      }));
    });
    if (before && before.size) rowsSettle(list, before, leaving);
  };
  const rowsOwner = (index) => {
    for (let j = index; j >= 0; j -= 1) if (rowsShape(spec, items[j]).group) return j;
    return -1;
  };
  let current = -1;
  if (spec.outline) {
    const nudge = (delta) => {
      const at = current >= 0 && current < items.length ? current : items.length - 1;
      if (at < 0) return;
      shiftDepth(at, delta);
      focusRow(at);
    };
    foot.append(h('span', { class: 'rw-nudge' },
      h('button', { type: 'button', class: 'rw-tool', 'data-dir': 'out', title: 'Move out (Alt+Left)', html: icon('chevron', 14), onmousedown: (event) => event.preventDefault(), onclick: () => nudge(-1) }),
      h('button', { type: 'button', class: 'rw-tool', 'data-dir': 'in', title: 'Move in (Alt+Right)', html: icon('chevron', 14), onmousedown: (event) => event.preventDefault(), onclick: () => nudge(1) }),
    ));
  }
  (spec.add || []).forEach((entry) => {
    foot.append(h('button', {
      type: 'button',
      class: 'rw-add',
      html: `${icon('plus', 14)}<span>${entry.label}</span>`,
      onclick: () => {
        const near = current >= 0 && current < items.length ? current : items.length - 1;
        if (entry.turn && items[near] && entry.turn(items[near])) {
          changed(true);
          render();
          focusRow(near, 'empty', false);
          return;
        }
        const at = rowsHome(spec, items, entry.type, current);
        const last = items[at - 1];
        const under = spec.types[entry.type] && spec.types[entry.type].under;
        insert(at, entry.type, last && (last.type === entry.type || under === last.type) ? last : [...items].reverse().find((item) => item.type === entry.type) || null);
        if (spec.lead && rowsShape(spec, items[items.length - 1]).child) {
          const owner = items.length - 1;
          items.push(rowBlank(spec, rowsShape(spec, items[owner]).child, null, items));
          changed(true);
          render();
          focusRow(owner + 1, 0);
        }
      },
    }));
  });
  if (spec.mark) {
    foot.append(h('button', { type: 'button', class: 'rw-add', text: spec.mark.label, onmousedown: (event) => event.preventDefault(), onclick: () => {
      const area = list.contains(document.activeElement) ? document.activeElement : [...list.querySelectorAll('.rw-in')].pop();
      if (!area || !area.matches('.rw-in')) return;
      const at = area === document.activeElement ? area.selectionStart : area.value.length;
      const from = area.selectionStart === area.selectionEnd ? at - area.value.slice(0, at).match(/[^\s[\]]*$/)[0].length : area.selectionStart;
      const to = area.selectionStart === area.selectionEnd ? at + area.value.slice(at).match(/^[^\s[\].,;:!?]*/)[0].length : area.selectionEnd;
      const [open, close] = spec.mark.pair;
      area.focus();
      if (area.value[from - 1] === open && area.value[to] === close) area.setRangeText(area.value.slice(from, to), from - 1, to + 1, 'end');
      else {
        const word = area.value.slice(from, to).trim();
        area.setRangeText(`${open}${word}${close}`, from, to, 'end');
        if (!word) area.setSelectionRange(from + 1, from + 1);
      }
      area.dispatchEvent(new Event('input', { bubbles: true }));
    } }));
  }
  if (onWide) foot.append(dataWide(onWide));
  render();
  return holder;
}

function rowsNames(head, spec, title, plan, full) {
  const first = spec.types.item;
  const lines = first && !spec.inline && !spec.lead ? plan(first).filter((group, index) => (full || !index || group.fields[0].line !== true) && group.fields.some((field) => field.label)) : [];
  if (!lines.length && !title) {
    head.remove();
    return new Set();
  }
  const made = lines.length
    ? lines.map(({ fields, columns, numeric }) => h('div', { class: 'rw-cells', style: `grid-template-columns:${columns}` }, ...fields.map((field) => (field.sep && !field.key ? h('span', { class: 'rw-sep' }) : h('span', { class: `rw-name${numeric.has(field.key) ? ' rw-num' : ''}`, text: field.label || '' })))))
    : [h('div', { class: 'rw-cells' }, h('span', { class: 'rw-name', text: title }))];
  head.replaceChildren(...made);
  return new Set(lines.flatMap(({ fields }) => fields.filter((field) => field.label).map((field) => field.key)));
}

function rowsForm(spec, items, model, onChange) {
  const values = items.form || (items.form = {});
  return spec.form.map((field) => {
    const input = h('input', { type: field.kind === 'number' ? 'number' : 'text', spellcheck: 'false', placeholder: field.placeholder || '', step: 'any' });
    input.value = values[field.key] ?? '';
    input.addEventListener('input', () => {
      values[field.key] = input.value;
      onChange(false);
    });
    return line(field.label, h('div', { class: 'field' }, input));
  });
}


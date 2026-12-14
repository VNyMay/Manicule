const SHEET = { root: null, grid: null, range: null, anchor: null, picked: new Set(), active: null, timer: 0, watch: null };

const CHART_SHADES = ['#1f4e79', '#c0392b', '#2e7d32', '#d98200', '#6a3d9a', '#141414', '#0e8a8a', '#8c564b'];

if (typeof holdOn === 'function') holdOn('.sheet-table th.row-handle, .sheet-table th.col-handle');

window.addEventListener('resize', () => {
  if (SHEET.root) foldBar(SHEET.root.querySelector('.sheet-bar'));
});

if (typeof ICON_SET !== 'undefined' && !ICON_SET.eraser) ICON_SET.eraser = '<path d="m7 21-4.3-4.3c-1-1-1-2.5 0-3.4l9.6-9.6c1-1 2.5-1 3.4 0l5.6 5.6c1 1 1 2.5 0 3.4L13 21" /> <path d="M22 21H7" /> <path d="m5 11 9 9" />';

function sheetMode(range) {
  if (!range || !S.panel || S.panel.range !== range || rowGet(S.panel.model, 'src')) return null;
  if (['table', 'pipetable'].includes(range.kind)) return 'over';
  if (range.kind === 'chart' && rowGet(S.panel.model, 'type') !== 'function' && S.panel.model.body.some((line) => line.trim())) return 'below';
  return null;
}

function sheetable(range) {
  return Boolean(sheetMode(range));
}

function cellKey(r, c) {
  return `${r},${c}`;
}

function cellAt(r, c) {
  if (!SHEET.root) return null;
  const exact = SHEET.root.querySelector(`td[data-r="${r}"][data-c="${c}"]`);
  if (exact) return exact;
  return [...SHEET.root.querySelectorAll('td[data-r]')].find((td) => {
    const top = Number(td.dataset.r);
    const left = Number(td.dataset.c);
    return r >= top && r < top + td.rowSpan && c >= left && c < left + td.colSpan;
  }) || null;
}

function cellMd(td) {
  return nodesToMd(td).replace(/\\\\\n/g, ' ').replace(/\s+/g, ' ').replace(/(?<!\\)\|/g, '\\|').trim();
}

function cellTokens(text) {
  const whole = text.match(/^\[(.*)\]\{([^{}]*)\}$/);
  return { inner: whole ? whole[1] : text, tokens: whole ? whole[2].match(/[A-Za-z][\w-]*="[^"]*"|\S+/g) || [] : [] };
}

function cellStyle(text, change) {
  const { inner, tokens } = cellTokens(text);
  let kept = tokens;
  if (change.flag) {
    kept = tokens.filter((item) => item !== change.flag);
    if (change.on) kept.push(change.flag);
  } else {
    kept = tokens.filter((item) => !item.startsWith(`${change.key}=`));
    if (change.value) kept.push(`${change.key}=${/\s/.test(change.value) ? `"${change.value}"` : change.value}`);
  }
  if (change.clear) kept = [];
  return kept.length && (inner.trim() || kept.every((item) => item.startsWith('fill='))) ? `[${inner}]{${kept.join(' ')}}` : inner;
}

function splitFill(text) {
  const { inner, tokens } = cellTokens(String(text || ''));
  const fill = tokens.find((item) => item.startsWith('fill='));
  if (!fill) return { text: String(text || ''), fill: '' };
  const rest = tokens.filter((item) => item !== fill);
  return { text: rest.length && inner.trim() ? `[${inner}]{${rest.join(' ')}}` : inner, fill: fill.slice(5) };
}

function joinFill(text, fill) {
  if (!fill) return text;
  const { inner, tokens } = cellTokens(text);
  return `[${inner}]{${[...tokens.filter((item) => !item.startsWith('fill=')), `fill=${fill}`].join(' ')}}`;
}

function readSheet() {
  if (!SHEET.root) return;
  SHEET.root.querySelectorAll('td[data-r]').forEach((td) => {
    if (td.dataset.merged) return;
    SHEET.grid.rows[Number(td.dataset.r)][Number(td.dataset.c)] = joinFill(cellMd(td), td.dataset.fill || '');
  });
}

function plainCell(text) {
  return splitFill(cellTokens(String(text || '')).inner).text.replace(/[*_`\\]/g, '').replace(/[<>&"]/g, '').trim();
}

function colLetter(c) {
  let out = '';
  for (let n = c + 1; n > 0; n = Math.floor((n - 1) / 26)) out = String.fromCharCode(65 + ((n - 1) % 26)) + out;
  return out;
}

function lineSpan(axis) {
  const box = bounds();
  if (!box) return null;
  return axis === 'row' ? { from: box.top, to: box.bottom } : { from: box.left, to: box.right };
}

function lineName(axis) {
  const span = lineSpan(axis);
  if (!span) return axis === 'row' ? 'row' : 'column';
  const count = span.to - span.from + 1;
  if (count > 1) return `${count} ${axis === 'row' ? 'rows' : 'columns'}`;
  const rows = SHEET.grid.rows;
  const text = plainCell(axis === 'row' ? rows[span.from][0] : rows[0][span.from]);
  const short = text.length > 18 ? `${text.slice(0, 17)}…` : text;
  const id = axis === 'row' ? `row ${span.from + 1}` : `column ${colLetter(span.from)}`;
  return short ? `${id} <span class="sheet-what">${short}</span>` : id;
}

function canDelete(axis) {
  const span = lineSpan(axis);
  if (!span) return false;
  const count = span.to - span.from + 1;
  return axis === 'row' ? SHEET.grid.rows.length - count >= 2 : SHEET.grid.rows[0].length - count >= 1;
}

function headOn() {
  return !/^(no|off|false)$/i.test(rowGet(S.panel.model, 'header') || 'yes');
}

function pickLine(axis, a, b) {
  const rows = SHEET.grid.rows.length;
  const width = SHEET.grid.rows[0].length;
  SHEET.picked = new Set();
  for (let i = Math.min(a, b); i <= Math.max(a, b); i += 1) {
    for (let j = 0; j < (axis === 'row' ? width : rows); j += 1) SHEET.picked.add(axis === 'row' ? cellKey(i, j) : cellKey(j, i));
  }
  paintPicked();
}

function wholeLine(axis, i) {
  if (!SHEET.picked.size) return false;
  const rows = SHEET.grid.rows;
  const count = axis === 'row' ? rows[0].length : rows.length;
  for (let j = 0; j < count; j += 1) if (!SHEET.picked.has(axis === 'row' ? cellKey(i, j) : cellKey(j, i))) return false;
  return true;
}

function pickedAxis() {
  const box = bounds();
  if (!box || !SHEET.picked.size) return '';
  if (wholeLine('row', box.top) && wholeLine('row', box.bottom)) return 'row';
  if (wholeLine('col', box.left) && wholeLine('col', box.right)) return 'col';
  return '';
}

function darkShade(color) {
  const found = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(String(color || '').trim());
  if (!found) return false;
  const hex = found[1].length === 3 ? [...found[1]].map((digit) => digit + digit).join('') : found[1];
  const n = parseInt(hex, 16);
  return 0.299 * (n >> 16) + 0.587 * ((n >> 8) & 255) + 0.114 * (n & 255) < 150;
}

function chartType() {
  return (rowGet(S.panel.model, 'type') || 'line').toLowerCase();
}

function chartColours() {
  return (rowGet(S.panel.model, 'colors') || '').split(/[\s,]+/).filter(Boolean);
}

function chartByRow() {
  const type = chartType();
  if (type === 'pie' || type === 'donut') return true;
  return (type === 'bar' || type === 'hbar') && SHEET.grid.rows[0].length === 2;
}

function shadeOf(axis, i) {
  const list = chartColours();
  const at = i - 1;
  const pick = list[at] && list[at].toLowerCase() !== 'auto' ? list[at] : '';
  if (axis === 'row') return chartByRow() && i > 0 ? pick || CHART_SHADES[at % CHART_SHADES.length] : '';
  return !chartByRow() && i > 0 ? pick || CHART_SHADES[at % CHART_SHADES.length] : '';
}

function paintLabel(axis) {
  if (SHEET.mode !== 'below') return axis === 'row' ? 'Row colour' : 'Column colour';
  const span = lineSpan(axis);
  if (!span || span.from === 0) return '';
  if (axis === 'col') return chartByRow() ? '' : 'Series colour';
  if (!chartByRow()) return '';
  return ['pie', 'donut'].includes(chartType()) ? 'Slice colour' : 'Bar colour';
}

function chartPaint(axis, value) {
  const span = lineSpan(axis);
  if (!span) return;
  readSheet();
  const list = chartColours();
  for (let i = Math.max(1, span.from); i <= span.to; i += 1) {
    while (list.length < i) list.push('auto');
    list[i - 1] = value || 'auto';
  }
  while (list.length && list[list.length - 1] === 'auto') list.pop();
  rowSet(S.panel.model, 'colors', list.join(', '));
  drawSheet();
  sheetCommit(200);
}

function paintLine(axis, anchor) {
  if (SHEET.mode === 'below') swatchMenu(anchor, TEXT_COLORS.filter((color) => color !== '#ffffff'), (value) => chartPaint(axis, value), 'Automatic');
  else swatchMenu(anchor, [...HIGHLIGHTS, ...TEXT_COLORS], (value) => restyle({ key: 'fill', value }), 'None');
}

function lineItems(axis) {
  const span = lineSpan(axis) || { from: 0, to: 0 };
  const items = axis === 'row'
    ? [
        { value: 'rowAbove', label: 'Insert row above', disabled: span.from === 0 && (headOn() || SHEET.mode === 'below') },
        { value: 'rowBelow', label: 'Insert row below' },
      ]
    : [
        { value: 'colLeft', label: 'Insert column left' },
        { value: 'colRight', label: 'Insert column right' },
      ];
  const paint = paintLabel(axis);
  if (paint) items.push({ value: 'paint', label: paint, rule: true });
  items.push({ value: axis === 'row' ? 'delRows' : 'delCols', label: `<span class="sheet-del">Delete ${lineName(axis)}</span>`, hint: 'Ctrl+Shift+-', disabled: !canDelete(axis), rule: true });
  return items;
}

function lineMenu(axis, index, anchor) {
  if (!SHEET.root) return;
  readSheet();
  const span = lineSpan(axis);
  const inside = pickedAxis() === axis && span && index >= span.from && index <= span.to;
  if (!inside) pickLine(axis, index, index);
  const handle = anchor || SHEET.root.querySelector(axis === 'row' ? `.row-handle[data-r="${index}"]` : `.col-handle[data-c="${index}"]`);
  if (!handle) return;
  showMenu(handle, lineItems(axis), '', (value) => {
    if (value === 'paint') paintLine(axis, handle);
    else changeShape(value);
  });
}

function sheetHandleMenu(axis, index) {
  lineMenu(axis === 'col' ? 'col' : 'row', index);
}

const MERGE_MARKS = new Set(['<<', '>>', '^^']);

function mergeCells() {
  readSheet();
  const box = bounds();
  if (!box || (box.top === box.bottom && box.left === box.right)) {
    toast('Select two or more cells');
    return;
  }
  const rows = SHEET.grid.rows;
  const texts = [];
  for (let r = box.top; r <= box.bottom; r += 1) {
    for (let c = box.left; c <= box.right; c += 1) {
      const text = String(rows[r][c] || '').trim();
      if (text && !MERGE_MARKS.has(text)) texts.push(text);
      rows[r][c] = r === box.top ? (c === box.left ? '' : '<<') : '^^';
    }
  }
  rows[box.top][box.left] = texts.join(' ');
  SHEET.picked = new Set();
  drawSheet();
  sheetCommit(250);
}

function canMerge() {
  const box = bounds();
  return Boolean(box) && (box.top !== box.bottom || box.left !== box.right);
}

function canUnmerge() {
  const box = bounds();
  if (!box || !SHEET.grid) return false;
  const rows = SHEET.grid.rows;
  for (let r = box.top; r <= Math.min(rows.length - 1, box.bottom + 1); r += 1) {
    for (let c = box.left; c <= Math.min(rows[r].length - 1, box.right + 1); c += 1) if (MERGE_MARKS.has(String(rows[r][c]).trim())) return true;
  }
  return false;
}

function unmergeCells() {
  readSheet();
  const rows = SHEET.grid.rows;
  let box = bounds();
  if (!box) return;
  if (box.top === box.bottom && box.left === box.right) {
    let right = box.left;
    while (right + 1 < rows[box.top].length && MERGE_MARKS.has(String(rows[box.top][right + 1]).trim())) right += 1;
    let bottom = box.top;
    while (bottom + 1 < rows.length && MERGE_MARKS.has(String(rows[bottom + 1][box.left]).trim())) bottom += 1;
    box = { ...box, right, bottom };
  }
  let changed = false;
  for (let r = box.top; r <= box.bottom; r += 1) {
    for (let c = box.left; c <= box.right; c += 1) {
      if (MERGE_MARKS.has(String(rows[r][c]).trim())) {
        rows[r][c] = '';
        changed = true;
      }
    }
  }
  if (!changed) return;
  SHEET.picked = new Set();
  drawSheet();
  sheetCommit(250);
}

function sheetCommit(delay = 450) {
  if (!SHEET.root || !S.panel) return;
  readSheet();
  S.panel.model.body = serializeGrid(SHEET.grid);
  commitPanel(delay);
  clearTimeout(SHEET.timer);
  SHEET.timer = setTimeout(() => {
    if (S.panel && SHEET.root) {
      const active = document.activeElement;
      renderPanel();
      if (active && SHEET.root.contains(active)) active.focus({ preventScroll: true });
    }
  }, delay + 250);
}

function targets() {
  if (SHEET.picked.size) return [...SHEET.picked].map((key) => key.split(',').map(Number));
  return SHEET.active ? [[Number(SHEET.active.dataset.r), Number(SHEET.active.dataset.c)]] : [];
}

function bounds() {
  const list = targets();
  if (!list.length) return null;
  return {
    top: Math.min(...list.map(([r]) => r)),
    bottom: Math.max(...list.map(([r]) => r)),
    left: Math.min(...list.map(([, c]) => c)),
    right: Math.max(...list.map(([, c]) => c)),
  };
}

function stripState() {
  const list = targets();
  const rows = SHEET.grid.rows;
  const shown = rows.length ? sheetAligns(rows, SHEET.grid.sep || [], headOn() || SHEET.mode === 'below') : [];
  SHEET.root.querySelectorAll('.sheet-bar [data-flag], .sheet-bar [data-side]').forEach((button) => {
    const on = list.length > 0 && (button.dataset.flag
      ? list.every(([r, c]) => rows[r] && cellTokens(String(rows[r][c] || '')).tokens.includes(button.dataset.flag))
      : list.every(([, c]) => shown[c] === button.dataset.side));
    button.classList.toggle('on', on);
    button.setAttribute('aria-pressed', String(on));
  });
}

function paintPicked() {
  if (!SHEET.root) return;
  SHEET.root.querySelectorAll('td[data-r]').forEach((td) => td.classList.toggle('picked', SHEET.picked.has(cellKey(td.dataset.r, td.dataset.c))));
  SHEET.root.classList.toggle('picking', SHEET.picked.size > 0);
  const box = bounds();
  const axis = pickedAxis();
  SHEET.root.querySelectorAll('.row-handle').forEach((th) => {
    const r = Number(th.dataset.r);
    th.classList.toggle('on', Boolean(box) && r >= box.top && r <= box.bottom);
    th.classList.toggle('lit', axis === 'row' && r >= box.top && r <= box.bottom);
  });
  SHEET.root.querySelectorAll('.col-handle').forEach((th) => {
    const c = Number(th.dataset.c);
    th.classList.toggle('on', Boolean(box) && c >= box.left && c <= box.right);
    th.classList.toggle('lit', axis === 'col' && c >= box.left && c <= box.right);
  });
  stripState();
}

function pickRect(from, to) {
  SHEET.picked = new Set();
  const [r1, r2] = [Math.min(from[0], to[0]), Math.max(from[0], to[0])];
  const [c1, c2] = [Math.min(from[1], to[1]), Math.max(from[1], to[1])];
  for (let r = r1; r <= r2; r += 1) for (let c = c1; c <= c2; c += 1) SHEET.picked.add(cellKey(r, c));
  if (SHEET.picked.size === 1) SHEET.picked = new Set();
  paintPicked();
}

function restyle(change) {
  readSheet();
  const list = targets();
  if (!list.length) return;
  if (change.flag && change.on === undefined) {
    change.on = !list.every(([r, c]) => cellTokens(SHEET.grid.rows[r][c]).tokens.includes(change.flag));
  }
  list.forEach(([r, c]) => {
    SHEET.grid.rows[r][c] = cellStyle(SHEET.grid.rows[r][c], change);
  });
  drawSheet();
  sheetCommit(250);
}

function alignColumns(value) {
  readSheet();
  const box = bounds();
  if (!box) return;
  const width = SHEET.grid.rows[0].length;
  if (!SHEET.grid.sep || SHEET.grid.sep.length !== width) SHEET.grid.sep = Array(width).fill('---');
  for (let c = box.left; c <= box.right; c += 1) SHEET.grid.sep[c] = { left: ':---', center: ':---:', right: '---:' }[value] || '---';
  drawSheet();
  sheetCommit(250);
}

function changeShape(kind) {
  readSheet();
  const box = bounds() || { top: SHEET.grid.rows.length - 1, bottom: SHEET.grid.rows.length - 1, left: 0, right: 0 };
  const rows = SHEET.grid.rows;
  const width = rows[0].length;
  if (kind === 'rowAbove' || kind === 'rowBelow') rows.splice(kind === 'rowAbove' ? Math.max(1, box.top) : box.bottom + 1, 0, Array(width).fill(''));
  if (kind === 'colLeft' || kind === 'colRight') {
    const at = kind === 'colLeft' ? box.left : box.right + 1;
    const names = new Set(rows[0].map((cell) => String(cell).trim()));
    let n = at + 1;
    while (names.has(`Column ${n}`)) n += 1;
    rows.forEach((row, r) => row.splice(at, 0, r === 0 ? `Column ${n}` : ''));
    if (SHEET.grid.sep) SHEET.grid.sep.splice(at, 0, '---');
  }
  if (kind === 'delRows' && rows.length - (box.bottom - box.top + 1) >= 2) rows.splice(box.top, box.bottom - box.top + 1);
  if (kind === 'delCols' && width - (box.right - box.left + 1) >= 1) {
    rows.forEach((row) => row.splice(box.left, box.right - box.left + 1));
    if (SHEET.grid.sep) SHEET.grid.sep.splice(box.left, box.right - box.left + 1);
  }
  SHEET.picked = new Set();
  drawSheet();
  sheetCommit(200);
  if (kind === 'colLeft' || kind === 'colRight') moveTo(box.top, kind === 'colLeft' ? box.left : box.right + 1);
  else if (kind === 'rowAbove') moveTo(Math.max(1, box.top), box.left);
  else if (kind === 'rowBelow') moveTo(box.bottom + 1, box.left);
}

function moveTo(r, c) {
  const rows = SHEET.grid.rows;
  if (r >= rows.length) {
    readSheet();
    rows.push(Array(rows[0].length).fill(''));
    drawSheet();
    sheetCommit(400);
  }
  const td = cellAt(Math.max(0, r), Math.max(0, c));
  if (!td) return;
  td.focus();
  const range = document.createRange();
  range.selectNodeContents(td);
  const selection = window.getSelection();
  selection.removeAllRanges();
  selection.addRange(range);
}

function pasteGrid(td, text) {
  readSheet();
  const lines = text.replace(/\r/g, '').replace(/\n$/, '').split('\n').map((line) => line.split('\t'));
  const r0 = Number(td.dataset.r);
  const c0 = Number(td.dataset.c);
  const rows = SHEET.grid.rows;
  lines.forEach((cells, i) => {
    const r = r0 + i;
    while (rows.length <= r) rows.push(Array(rows[0].length).fill(''));
    cells.forEach((value, j) => {
      const c = c0 + j;
      if (c >= rows[0].length) {
        rows.forEach((row, index) => row.push(index === 0 ? `Column ${row.length + 1}` : ''));
        if (SHEET.grid.sep) SHEET.grid.sep.push('---');
      }
      rows[r][c] = escapeText(value.trim()).replace(/\|/g, '\\|');
    });
  });
  drawSheet();
  sheetCommit(250);
}

function cellEdge(td, key) {
  const chosen = window.getSelection();
  if (!chosen.rangeCount || !chosen.isCollapsed || !td.contains(chosen.anchorNode)) return false;
  const range = chosen.getRangeAt(0);
  const rest = document.createRange();
  rest.selectNodeContents(td);
  if (key === 'ArrowUp' || key === 'ArrowLeft') rest.setEnd(range.startContainer, range.startOffset);
  else rest.setStart(range.endContainer, range.endOffset);
  if (!rest.toString().trim()) return true;
  if (key === 'ArrowLeft' || key === 'ArrowRight') return false;
  const caret = range.getClientRects()[0];
  if (!caret) return false;
  const box = td.getBoundingClientRect();
  const style = getComputedStyle(td);
  const line = caret.height || parseFloat(style.lineHeight) || 16;
  if (key === 'ArrowUp') return caret.top - line / 2 < box.top + parseFloat(style.paddingTop || 0);
  return caret.bottom + line / 2 > box.bottom - parseFloat(style.paddingBottom || 0);
}

function caretInCell(td, end) {
  td.focus({ preventScroll: true });
  const range = document.createRange();
  range.selectNodeContents(td);
  range.collapse(!end);
  const chosen = window.getSelection();
  chosen.removeAllRanges();
  chosen.addRange(range);
}

function leaveSheet(dir) {
  const uid = SHEET.range && SHEET.range.uid;
  if (typeof FLOW !== 'undefined' && FLOW.on && uid && flowLeaveBlock(uid, dir)) return;
  deselect();
}

function sheetKeys(event) {
  const td = event.target.closest('td[data-r]');
  if (!td) return;
  const r = Number(td.dataset.r);
  const c = Number(td.dataset.c);
  const width = SHEET.grid.rows[0].length;
  const mod = event.ctrlKey || event.metaKey;
  if (event.key === 'Tab') {
    event.preventDefault();
    const next = c + (td.colSpan || 1);
    if (event.shiftKey) moveTo(c > 0 ? r : r - 1, c > 0 ? c - 1 : width - 1);
    else moveTo(next < width ? r : r + 1, next < width ? next : 0);
  } else if (event.key === 'Enter') {
    event.preventDefault();
    moveTo(event.shiftKey ? r - 1 : r + (td.rowSpan || 1), c);
  } else if (event.key === 'Escape') {
    event.preventDefault();
    deselect();
  } else if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(event.key) && !mod && !event.shiftKey && !event.altKey) {
    if (!cellEdge(td, event.key)) return;
    event.preventDefault();
    const cells = [...SHEET.root.querySelectorAll('td[data-r]')];
    const index = cells.indexOf(td);
    let next = null;
    if (event.key === 'ArrowDown') next = r + (td.rowSpan || 1) < SHEET.grid.rows.length ? cellAt(r + (td.rowSpan || 1), c) : null;
    else if (event.key === 'ArrowUp') next = r > 0 ? cellAt(r - 1, c) : null;
    else next = cells[index + (event.key === 'ArrowRight' ? 1 : -1)] || null;
    if (next) caretInCell(next, event.key === 'ArrowUp' || event.key === 'ArrowLeft');
    else leaveSheet(event.key === 'ArrowDown' || event.key === 'ArrowRight' ? 1 : -1);
  } else if (mod && !event.shiftKey && !event.altKey && event.key.toLowerCase() === 'a') {
    event.preventDefault();
    getSelection().selectAllChildren(td);
  } else if (SHEET.picked.size && mod && ['b', 'i', 'u'].includes(event.key.toLowerCase())) {
    event.preventDefault();
    restyle({ flag: { b: 'bold', i: 'italic', u: 'underline' }[event.key.toLowerCase()] });
  } else if (mod && event.shiftKey && (event.code === 'Minus' || event.key === '-' || event.key === '_')) {
    event.preventDefault();
    changeShape(pickedAxis() === 'col' ? 'delCols' : 'delRows');
  } else if (SHEET.picked.size && pickedAxis() && (event.key === 'Delete' || event.key === 'Backspace')) {
    event.preventDefault();
    changeShape(pickedAxis() === 'col' ? 'delCols' : 'delRows');
  } else if (SHEET.picked.size && (event.key === 'Delete' || event.key === 'Backspace')) {
    event.preventDefault();
    readSheet();
    targets().forEach(([row, col]) => {
      SHEET.grid.rows[row][col] = '';
    });
    drawSheet();
    sheetCommit(250);
  }
}

function sheetBar(mode) {
  const tool = (html, title, action, extra = '') => {
    const shape = /\b(shape|sheet-grid)\b/.test(extra) ? 'pill quiet small' : 'round small square';
    const button = h('button', { type: 'button', class: `${shape} fmt-btn ${extra}`.trim(), html, title, 'aria-label': title });
    button.addEventListener('mousedown', (event) => event.preventDefault());
    button.addEventListener('click', action);
    return button;
  };
  const sep = () => h('span', { class: 'fmt-sep' });
  const mark = (button, key, value) => {
    button.dataset[key] = value;
    button.setAttribute('aria-pressed', 'false');
    return button;
  };
  const fold = (button, label, act) => {
    button.dataset.fold = label;
    button.foldAct = act;
    return button;
  };
  const more = tool(icon('more', 16), 'More', () => {
    const hidden = [...more.parentNode.querySelectorAll('[data-fold]')].filter((item) => item.classList.contains('folded'));
    showMenu(more, hidden.map((item, index) => ({ value: index, label: item.dataset.fold })), '', (index) => hidden[index].foldAct(more));
  }, 'sheet-more folded');
  const insertItems = () => [
    { value: 'rowAbove', label: 'Insert row above', disabled: (lineSpan('row') || { from: 0 }).from === 0 && (mode === 'below' || headOn()) },
    { value: 'rowBelow', label: 'Insert row below' },
    { value: 'colLeft', label: 'Insert column left', rule: true },
    { value: 'colRight', label: 'Insert column right' },
  ];
  const deleteItems = () => [
    { value: 'delRows', label: `<span class="sheet-del">Delete ${lineName('row')}</span>`, hint: 'Ctrl+Shift+-', disabled: !canDelete('row') },
    { value: 'delCols', label: `<span class="sheet-del">Delete ${lineName('col')}</span>`, disabled: !canDelete('col') },
  ];
  const insertMenu = (anchor) => showMenu(anchor, insertItems(), '', (value) => changeShape(value));
  const deleteMenu = (anchor) => showMenu(anchor, deleteItems(), '', (value) => changeShape(value));
  const colourMenu = (anchor) => {
    const items = mode === 'below'
      ? [
          { value: 'col', label: paintLabel('col') || 'Series colour', disabled: !paintLabel('col') },
          { value: 'row', label: paintLabel('row') || 'Bar colour', disabled: !paintLabel('row') },
          { value: 'reset', label: 'Automatic colours', rule: true, disabled: !rowGet(S.panel.model, 'colors') },
        ]
      : [
          { value: 'cell', label: 'Cell fill' },
          { value: 'head', label: 'Header row', disabled: !headOn() },
          { value: 'bands', label: 'Banded rows' },
        ];
    showMenu(anchor, items, '', (value) => {
      if (value === 'reset') {
        rowSet(S.panel.model, 'colors', '');
        drawSheet();
        sheetCommit(200);
      } else if (value === 'col' || value === 'row') paintLine(value, anchor);
      else if (value === 'cell') swatchMenu(anchor, [...HIGHLIGHTS, ...TEXT_COLORS], (pick) => restyle({ key: 'fill', value: pick }), 'None');
      else {
        const key = value === 'head' ? 'head-color' : 'bands';
        swatchMenu(anchor, value === 'head' ? TEXT_COLORS : HIGHLIGHTS, (pick) => {
          readSheet();
          rowSet(S.panel.model, key, pick || '');
          drawSheet();
          sheetCommit(200);
        }, 'None');
      }
    });
  };
  const size = dropdown({
    choices: [...SIZE_LIST.map((value) => ({ value, label: value })), { value: '', label: 'Normal size' }],
    value: '',
    label: 'Size',
    keep: true,
    className: 'fmt-drop',
    onPick: (value) => restyle({ key: 'size', value }),
  });
  const font = fontPicker('', (value) => restyle({ key: 'font', value }), { keep: true, className: 'fmt-drop wide', empty: 'Font' });
  const inkMenu = (anchor) => swatchMenu(anchor, TEXT_COLORS, (value) => restyle({ key: 'color', value }), 'Default');
  const markMenu = (anchor) => swatchMenu(anchor, HIGHLIGHTS, (value) => restyle({ key: 'bg', value }), 'None');
  const colour = tool('<span class="aa">A</span><i class="bar-color"></i>', 'Text colour', () => inkMenu(colour));
  const marker = tool(icon('highlight', 17), 'Highlight', () => markMenu(marker));
  [size, font].forEach((item) => item.addEventListener('mousedown', (event) => {
    if (event.target.tagName !== 'INPUT') event.preventDefault();
  }));
  const insert = tool(`${icon('plus', 15)}<span>Insert</span>${icon('chevron', 14)}`, 'Insert rows and columns', () => insertMenu(insert), 'shape');
  const paint = tool(`${icon('palette', 15)}<span>Colour</span>${icon('chevron', 14)}`, 'Colours', () => colourMenu(paint), 'shape');
  const remove = tool(`<span>Delete</span>${icon('chevron', 14)}`, 'Delete rows and columns', () => deleteMenu(remove), 'shape ghost danger');
  const gridMenu = (anchor) => showMenu(anchor, [
    ...insertItems(),
    { value: 'merge', label: 'Merge cells', rule: true, disabled: !canMerge() },
    { value: 'unmerge', label: 'Unmerge cells', disabled: !canUnmerge() },
    ...deleteItems().map((item, index) => (index ? item : { ...item, rule: true })),
  ], '', (value) => {
    if (value === 'merge') mergeCells();
    else if (value === 'unmerge') unmergeCells();
    else changeShape(value);
  });
  const grid = tool(`<span>Rows and columns</span>${icon('chevron', 14)}`, 'Add or delete rows and columns, merge cells', () => gridMenu(grid), 'sheet-grid');
  fold(insert, 'Insert', insertMenu);
  fold(paint, 'Colour', colourMenu);
  fold(remove, 'Delete', deleteMenu);
  if (mode === 'below') return h('div', { class: 'fmtbar sheet-bar' }, h('span', { class: 'sheet-name', text: 'Chart data' }), sep(), insert, paint, remove, more);
  return h(
    'div',
    { class: 'fmtbar sheet-bar' },
    mark(tool('<b>B</b>', 'Bold (Ctrl+B)', () => restyle({ flag: 'bold' })), 'flag', 'bold'),
    mark(tool('<i>I</i>', 'Italic (Ctrl+I)', () => restyle({ flag: 'italic' })), 'flag', 'italic'),
    mark(tool('<u>U</u>', 'Underline (Ctrl+U)', () => restyle({ flag: 'underline' })), 'flag', 'underline'),
    mark(tool('<s>S</s>', 'Strikethrough', () => restyle({ flag: 'strike' })), 'flag', 'strike'),
    sep(),
    size,
    font,
    fold(colour, 'Text colour', inkMenu),
    fold(marker, 'Highlight', markMenu),
    fold(paint, 'Colour', colourMenu),
    sep(),
    fold(mark(tool(icon('alignLeft', 16), 'Align column left', () => alignColumns('left')), 'side', 'left'), 'Align left', () => alignColumns('left')),
    fold(mark(tool(icon('alignCenter', 16), 'Centre column', () => alignColumns('center')), 'side', 'center'), 'Centre', () => alignColumns('center')),
    fold(mark(tool(icon('alignRight', 16), 'Align column right', () => alignColumns('right')), 'side', 'right'), 'Align right', () => alignColumns('right')),
    sep(),
    fold(grid, 'Rows and columns', gridMenu),
    fold(tool(icon('eraser', 16), 'Clear formatting', () => restyle({ key: 'size', value: '', clear: true })), 'Clear formatting', () => restyle({ key: 'size', value: '', clear: true })),
    more,
  );
}

const SHEET_NUMBER = /^[-+−]?\d[\d,]*(?:\.\d+)?(?:[eE][-+]?\d+)?%?$|^[-+−]?\.\d+$/;

const SHEET_LOOKS = ['classic', 'grid', 'striped', 'minimal'];

function sheetAligns(rows, sep, head) {
  const names = { l: 'left', left: 'left', c: 'center', center: 'center', r: 'right', right: 'right' };
  let spec = SHEET.mode === 'below' ? [] : (rowGet(S.panel.model, 'align') || '').toLowerCase().replace(/,/g, ' ').split(/\s+/).filter(Boolean);
  if (spec.length === 1) spec = Array(rows[0].length).fill(spec[0]);
  if (spec.length === rows[0].length) return spec.map((item) => names[item] || '');
  return rows[0].map((_, c) => {
    const given = sep[c] || '';
    if (given.startsWith(':') && given.endsWith(':')) return 'center';
    if (given.endsWith(':')) return 'right';
    if (given.startsWith(':')) return 'left';
    const cells = rows.slice(head ? 1 : 0).map((row) => String(row[c] || '').trim()).filter((text) => text && !MERGE_MARKS.has(text)).map(plainCell);
    return cells.length && cells.filter((text) => SHEET_NUMBER.test(text)).length >= 0.8 * cells.length ? 'right' : '';
  });
}

function sheetLength(text) {
  const found = /^([\d.]+)\s*(%|pt|cm|mm|in|px)?$/i.exec(String(text || '').trim());
  if (!found) return '';
  const unit = (found[2] || 'pt').toLowerCase();
  if (unit === '%') return `${found[1]}%`;
  const pt = Number(found[1]) * { pt: 1, cm: 28.3465, mm: 2.83465, in: 72, px: 0.75 }[unit];
  return `calc(${Math.round(pt * 100) / 100} * var(--pt, 1px) * var(--sheet-zoom, 1))`;
}

function sheetWrapped() {
  return ['left', 'right'].includes(String(rowGet(S.panel.model, 'wrap') || '').trim().toLowerCase());
}

function fitSheet(table, width) {
  const model = S.panel.model;
  const look = (rowGet(model, 'style') || 'classic').toLowerCase();
  const size = (rowGet(model, 'size') || '').toLowerCase();
  const zoom = Math.max(0.5, Math.min(2, (parseFloat(S.settings && S.settings['font-size']) || 11) / 12));
  const given = parseFloat(S.settings && S.settings['table-size']);
  const base = given > 0 ? given / zoom : 10;
  const tight = Boolean({ small: 1, tiny: 1 }[size]);
  SHEET_LOOKS.forEach((name) => SHEET.root.classList.toggle(`look-${name}`, SHEET.mode !== 'below' && (SHEET_LOOKS.includes(look) ? look : 'classic') === name));
  SHEET.root.style.setProperty('--sheet-pt', SHEET.mode === 'below' ? '' : String({ small: 8.6, tiny: 7.6 }[size] || base));
  SHEET.root.style.setProperty('--sheet-head-pt', SHEET.mode === 'below' ? '' : String(base - 0.5));
  SHEET.root.style.setProperty('--sheet-zoom', String(zoom));
  const wanted = (rowGet(model, 'width') || '').trim();
  const edge = { left: '0 auto 0 0', right: '0 0 0 auto' }[(rowGet(model, 'place') || 'center').toLowerCase()] || '0 auto';
  let fit = { width: '', minWidth: '', margin: '' };
  if (SHEET.mode !== 'below' && !sheetWrapped()) {
    if (wanted.toLowerCase() === 'auto') fit = { width: 'auto', minWidth: '', margin: edge };
    else if (sheetLength(wanted)) fit = { width: sheetLength(wanted), minWidth: '', margin: edge };
    else if (width <= 3) fit = { width: 'auto', minWidth: '62%', margin: edge };
  }
  const open = SHEET.mode !== 'below' && Boolean(fit.margin);
  SHEET.root.style.setProperty('--sheet-pad-y', SHEET.mode === 'below' ? '' : String(tight ? 2.2 : 2.6));
  SHEET.root.style.setProperty('--sheet-pad-x', SHEET.mode === 'below' ? '' : String(open ? 16 : tight ? 5 : 6));
  SHEET.root.style.setProperty('--sheet-head-x', SHEET.mode === 'below' ? '' : String(open ? 16 : 5));
  Object.assign(table.style, fit);
}

function drawSheet() {
  if (!SHEET.root) return;
  const table = SHEET.root.querySelector('table');
  const rows = SHEET.grid.rows;
  const width = Math.max(...rows.map((row) => row.length));
  SHEET.grid.rows = rows.map((row) => [...row, ...Array(width - row.length).fill('')]);
  const sep = SHEET.grid.sep || [];
  const head = headOn();
  const chart = SHEET.mode === 'below';
  const aligns = sheetAligns(SHEET.grid.rows, sep, head || chart);
  fitSheet(table, width);
  const headFill = chart ? '' : rowGet(S.panel.model, 'head-color');
  const band = chart ? '' : rowGet(S.panel.model, 'bands');
  SHEET.root.style.setProperty('--sheet-head', headFill || '');
  SHEET.root.style.setProperty('--sheet-band', band && !/^(no|off|false)$/i.test(band) ? (/^(yes|on|true)$/i.test(band) ? '#eef3f0' : band) : '');
  SHEET.root.classList.toggle('head-fill', Boolean(headFill));
  SHEET.root.classList.toggle('banded', Boolean(band) && !/^(no|off|false)$/i.test(band));
  SHEET.root.classList.toggle('head-dark', darkShade(headFill));
  const body = [];
  const grip = (shade) => (shade ? `<i class="sheet-grip" style="--shade:${shade}"></i>` : '<i class="sheet-grip"></i>');
  const handles = h('tr', { class: 'sheet-handles' }, h('th', { class: 'corner', title: 'Select all' }));
  for (let c = 0; c < width; c += 1) handles.append(h('th', { class: `col-handle${chart && shadeOf('col', c) ? ' shaded' : ''}`, 'data-c': c, title: `Column ${colLetter(c)}`, html: grip(chart ? shadeOf('col', c) : '') }));
  body.push(handles);
  SHEET.grid.rows.forEach((row, r) => {
    const tr = h('tr', { class: r === 0 && head ? 'head' : (r - (head ? 1 : 0)) % 2 ? 'band' : '' }, h('th', { class: `row-handle${chart && shadeOf('row', r) ? ' shaded' : ''}`, 'data-r': r, title: `Row ${r + 1}`, html: grip(chart ? shadeOf('row', r) : '') }));
    row.forEach((text, c) => {
      if (MERGE_MARKS.has(String(text).trim())) return;
      const td = h('td', { 'data-r': r, 'data-c': c, contenteditable: 'true', spellcheck: 'false' });
      let across = 1;
      while (c + across < row.length && String(row[c + across]).trim() === '<<') across += 1;
      let down = 1;
      while (r + down < SHEET.grid.rows.length && String(SHEET.grid.rows[r + down][c]).trim() === '^^') down += 1;
      if (across > 1) td.colSpan = across;
      if (down > 1) td.rowSpan = down;
      if (across > 1 || down > 1) td.classList.add('merged');
      td.style.textAlign = r === 0 && head && across > 1 ? 'center' : aligns[c] || '';
      if (!chart && aligns[c] && aligns[c] !== 'left') td.classList.add('nowrap');
      const painted = splitFill(text);
      if (painted.fill) {
        td.dataset.fill = painted.fill;
        td.style.setProperty('--cell-fill', painted.fill);
        td.classList.add('filled');
        td.classList.toggle('ink-light', darkShade(painted.fill));
      }
      td.append(inlineNodes(painted.text));
      tr.append(td);
    });
    body.push(tr);
  });
  table.replaceChildren(...body);
  paintPicked();
  sheetCaption();
}

function sheetCaption() {
  if (!SHEET.root || !SHEET.range) return;
  const host = SHEET.root.parentNode;
  if (!host || !host.classList || !host.classList.contains('fb')) return;
  const real = (S.ranges || []).find((range) => range.start === SHEET.range.start);
  const span = real && ((S.regions || {})[String(real.id)] || [])[0];
  const crop = host.querySelector('.fb-view > .fb-crop');
  const on = Boolean(SHEET.mode !== 'below' && !sheetWrapped() && span && (span.bare || (span.cap > span.y0 && span.grid >= span.cap)) && crop);
  host.classList.toggle('capped', on);
  if (!on) {
    ['--sheet-cap', '--sheet-lift', '--sheet-rest'].forEach((name) => host.style.removeProperty(name));
    SHEET.root.style.removeProperty('--sheet-above');
    SHEET.root.style.removeProperty('margin-top');
    return;
  }
  const scale = (typeof FLOW_L === 'number' ? FLOW_L : S.scale) * (typeof flowPageK === 'function' ? flowPageK(span.page) : 1);
  const edge = span.bare ? span.y0 : span.cap;
  const grid = span.bare ? span.y0 : span.grid;
  const cap = (edge - span.y0) * scale;
  const zoom = (typeof flowZoom === 'function' && flowZoom()) || 1;
  const top = SHEET.root.getBoundingClientRect().top;
  const first = SHEET.root.querySelector('.sheet-table tr:not(.sheet-handles)');
  const handles = SHEET.root.querySelector('.sheet-table .sheet-handles');
  const inner = first ? (first.getBoundingClientRect().top - top) / zoom : 18;
  const reach = handles ? (handles.getBoundingClientRect().top - top) / zoom : inner;
  const text = Math.max(edge - 4, 2 * edge - grid);
  const lift = span.bare ? (grid - edge) * scale - inner : Math.max((grid - edge) * scale - inner, (text + 1 - edge) * scale - reach);
  host.style.setProperty('--sheet-cap', `${cap + 2 * scale}px`);
  host.style.setProperty('--sheet-lift', `${span.bare ? 0 : lift}px`);
  if (span.bare) SHEET.root.style.marginTop = `${lift}px`;
  else SHEET.root.style.removeProperty('margin-top');
  const body = SHEET.root.offsetHeight - parseFloat(getComputedStyle(SHEET.root).paddingBottom);
  host.style.setProperty('--sheet-rest', `${Math.max(0, (span.y1 - span.y0) * scale - cap - lift - body)}px`);
  SHEET.root.style.setProperty('--sheet-above', `${Math.max(span.bare ? 0 : -Infinity, cap + lift)}px`);
}

function positionSheet() {
  if (!SHEET.root || !SHEET.range) return;
  if (S.panel && S.panel.range !== SHEET.range && S.panel.range.start === SHEET.range.start) SHEET.range = S.panel.range;
  const span = firstSpan(SHEET.range);
  if (!span) return;
  const div = $('#pages').children[span.page];
  if (SHEET.root.parentNode !== div) div.append(SHEET.root);
  const below = SHEET.mode === 'below';
  spotSoon();
  if (!below) div.classList.add('sheeting');
  const page = S.pages[span.page];
  const last = (S.regions[SHEET.range.id] || []).slice(-1)[0] || span;
  SHEET.root.style.left = `${marginPt() * S.scale}px`;
  SHEET.root.style.width = `${(page.w - 2 * marginPt()) * S.scale}px`;
  SHEET.root.style.top = `${(below ? last.y1 + 14 : span.y0) * S.scale}px`;
  SHEET.root.style.minHeight = below ? '0' : `${(span.y1 - span.y0) * S.scale}px`;
  SHEET.root.style.fontFamily = docFont();
  SHEET.root.style.fontSize = `${(parseFloat(S.settings['font-size']) || 12) * 0.92 * S.scale}px`;
  SHEET.root.style.setProperty('--pt', `${S.scale}px`);
  const bar = SHEET.root.querySelector('.sheet-bar');
  const panel = $('#panel');
  bar.style.maxWidth = '';
  if (!below && !panel.hidden && !panel.classList.contains('leaving')) {
    const edge = panel.getBoundingClientRect().left - 16;
    const room = edge - bar.getBoundingClientRect().left;
    const ui = Number(getComputedStyle(document.documentElement).getPropertyValue('--ui')) || 1;
    if (room > 0 && bar.getBoundingClientRect().right > edge) bar.style.maxWidth = `${room / ui}px`;
  }
  foldBar(bar);
}

function foldBar(bar) {
  const items = [...bar.querySelectorAll('[data-fold]')];
  const more = bar.querySelector('.sheet-more');
  if (!more) return;
  bar.querySelectorAll('.folded').forEach((item) => item.classList.remove('folded'));
  more.classList.add('folded');
  if (SHEET.mode !== 'below' && !bar.style.maxWidth && getComputedStyle(bar).maxWidth === 'none') {
    const ui = Number(getComputedStyle(document.documentElement).getPropertyValue('--ui')) || 1;
    bar.style.maxWidth = `${Math.max(160, window.innerWidth - 16 - bar.getBoundingClientRect().left) / ui}px`;
  }
  if (bar.scrollWidth <= bar.clientWidth + 1) return;
  more.classList.remove('folded');
  for (const item of items.reverse()) {
    if (bar.scrollWidth <= bar.clientWidth + 1) break;
    item.classList.add('folded');
  }
  [...bar.querySelectorAll('.fmt-sep')].forEach((line) => {
    let next = line.nextElementSibling;
    while (next && next.classList.contains('folded')) next = next.nextElementSibling;
    line.classList.toggle('folded', !next || next.classList.contains('fmt-sep') || next === more);
  });
}

function openSheet(range) {
  closeSheet();
  if (!sheetable(range)) return;
  const grid = parseGrid(S.panel.model.body);
  if (!grid.rows.length) return;
  SHEET.grid = grid;
  SHEET.range = range;
  SHEET.mode = sheetMode(range);
  SHEET.picked = new Set();
  SHEET.active = null;
  SHEET.root = h('div', { class: `sheet${SHEET.mode === 'below' ? ' below' : ''}` }, sheetBar(SHEET.mode), h('div', { class: 'sheet-scroll' }, h('table', { class: 'sheet-table' })));
  const table = SHEET.root.querySelector('table');
  const bar = SHEET.root.querySelector('.sheet-bar');
  if (typeof ResizeObserver === 'function') {
    SHEET.watch = new ResizeObserver(() => {
      cancelAnimationFrame(SHEET.foldFrame);
      SHEET.foldFrame = requestAnimationFrame(() => SHEET.root && SHEET.root.contains(bar) && foldBar(bar));
    });
    SHEET.watch.observe(bar);
  }
  table.addEventListener('input', () => sheetCommit());
  table.addEventListener('keydown', sheetKeys);
  table.addEventListener('focusin', (event) => {
    const td = event.target.closest('td[data-r]');
    if (!td) return;
    SHEET.active = td;
    paintPicked();
  });
  table.addEventListener('contextmenu', (event) => {
    const handle = event.target.closest('.row-handle, .col-handle');
    const td = event.target.closest('td[data-r]');
    if (!handle && !td) return;
    event.preventDefault();
    if (handle) lineMenu(handle.classList.contains('row-handle') ? 'row' : 'col', Number(handle.dataset.r || handle.dataset.c), handle);
    else lineMenu('row', Number(td.dataset.r));
  });
  table.addEventListener('paste', (event) => {
    const td = event.target.closest('td[data-r]');
    const text = (event.clipboardData || window.clipboardData).getData('text/plain');
    if (!td) return;
    event.preventDefault();
    if (/[\t\n]/.test(text.trim())) pasteGrid(td, text);
    else document.execCommand('insertText', false, text.replace(/\s+/g, ' '));
  });
  table.addEventListener('mousedown', (event) => {
    const handle = event.target.closest('.row-handle, .col-handle, .corner');
    const rows = SHEET.grid.rows.length;
    const width = SHEET.grid.rows[0].length;
    if (handle) {
      event.preventDefault();
      if (event.button === 2) return;
      if (handle.classList.contains('corner')) {
        pickRect([0, 0], [rows - 1, width - 1]);
        return;
      }
      const axis = handle.classList.contains('row-handle') ? 'row' : 'col';
      const at = Number(axis === 'row' ? handle.dataset.r : handle.dataset.c);
      const start = event.shiftKey && SHEET.anchor ? SHEET.anchor[axis === 'row' ? 0 : 1] : at;
      if (!event.shiftKey) SHEET.anchor = axis === 'row' ? [at, 0] : [0, at];
      pickLine(axis, start, at);
      let last = handle;
      const over = (move) => {
        const next = move.target.closest && move.target.closest(axis === 'row' ? '.row-handle' : '.col-handle');
        if (!next || next === last || !SHEET.root.contains(next)) return;
        last = next;
        pickLine(axis, start, Number(axis === 'row' ? next.dataset.r : next.dataset.c));
      };
      const up = () => {
        table.removeEventListener('mouseover', over);
        window.removeEventListener('mouseup', up);
        if (SHEET.root) lineMenu(axis, Number(axis === 'row' ? last.dataset.r : last.dataset.c), last);
      };
      table.addEventListener('mouseover', over);
      window.addEventListener('mouseup', up);
      return;
    }
    const td = event.target.closest('td[data-r]');
    if (!td) return;
    const here = [Number(td.dataset.r), Number(td.dataset.c)];
    if (event.shiftKey && SHEET.anchor) {
      event.preventDefault();
      pickRect(SHEET.anchor, here);
      return;
    }
    SHEET.anchor = here;
    SHEET.picked = new Set();
    paintPicked();
    const chosen = window.getSelection();
    if (chosen.rangeCount && !td.contains(chosen.anchorNode)) chosen.removeAllRanges();
    const host = SHEET.root.closest('[draggable="true"]');
    if (host) host.draggable = false;
    let dragging = false;
    const over = (move) => {
      const cell = move.target.closest && move.target.closest('td[data-r]');
      if (!cell || !SHEET.root.contains(cell)) return;
      const there = [Number(cell.dataset.r), Number(cell.dataset.c)];
      if (!dragging && there[0] === here[0] && there[1] === here[1]) return;
      dragging = true;
      window.getSelection().removeAllRanges();
      pickRect(here, there);
    };
    const up = () => {
      if (host) host.draggable = true;
      table.removeEventListener('mouseover', over);
      window.removeEventListener('mouseup', up);
    };
    table.addEventListener('mouseover', over);
    window.addEventListener('mouseup', up);
  });
  drawSheet();
  positionSheet();
  sheetCaption();
  requestAnimationFrame(() => {
    if (SHEET.root) foldBar(SHEET.root.querySelector('.sheet-bar'));
    if (!SHEET.root || SHEET.root.contains(document.activeElement)) return;
    let td = null;
    if (S.clickAt && Date.now() - S.clickAt.t < 1500) {
      const under = document.elementFromPoint(S.clickAt.x, S.clickAt.y);
      td = under && under.closest ? under.closest('td[data-r]') : null;
      if (td && !SHEET.root.contains(td)) td = null;
    }
    td = td || SHEET.root.querySelector('td[data-r="1"][data-c="0"]:not(.merged-in)') || SHEET.root.querySelector('td[data-r]:not(.merged-in)');
    if (!td) return;
    td.focus({ preventScroll: true });
    const range = document.createRange();
    range.selectNodeContents(td);
    range.collapse(false);
    const chosen = window.getSelection();
    chosen.removeAllRanges();
    chosen.addRange(range);
  });
}

function refreshSheet() {
  if (!SHEET.root || !S.panel) return;
  SHEET.grid = parseGrid(S.panel.model.body);
  drawSheet();
}

function closeSheet() {
  if (SHEET.root && S.panel && SHEET.root.contains(document.activeElement)) readSheet();
  if (SHEET.root) {
    conceal(SHEET.root, true);
    markEditing(null);
    document.querySelectorAll('#pages > .page.sheeting').forEach((page) => page.classList.remove('sheeting'));
  }
  if (SHEET.watch) SHEET.watch.disconnect();
  cancelAnimationFrame(SHEET.foldFrame);
  SHEET.watch = null;
  SHEET.root = null;
  SHEET.range = null;
  SHEET.picked = new Set();
  SHEET.active = null;
}

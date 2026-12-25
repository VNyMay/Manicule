const SHEET = {
  root: null,
  soon: 0,
  grid: null,
  tied: null,
  range: null,
  anchor: null,
  reach: null,
  picked: new Set(),
  active: null,
  timer: 0,
  watch: null,
  layer: null,
  glide: null,
  geo: null,
  pill: null,
  plus: [],
  guide: null,
  hover: null,
  point: null,
  hoverFrame: 0,
  undo: [],
  redo: [],
  typing: false,
  drag: null,
  sizing: null,
  selecting: false,
  menuAt: 0,
  touch: false,
  steady: 0,
  quiet: false,
  spot: null,
  busy: 0,
  clickAt: null,
};

const CHART_SHADES = ['#1f4e79', '#c0392b', '#2e7d32', '#d98200', '#6a3d9a', '#141414', '#0e8a8a', '#8c564b'];

const SHEET_EASE = 'cubic-bezier(0.16, 1, 0.3, 1)';

if (typeof holdOn === 'function') holdOn('.sheet-table th.row-handle, .sheet-table th.col-handle');

document.addEventListener('pointerdown', (event) => {
  if (event.button !== 0 || !(event.target instanceof Element) || event.target.closest('.sheet')) return;
  const host = event.target.closest('.fb, #pages > *');
  if (!host) return;
  const box = host.getBoundingClientRect();
  const k = box.width / (host.offsetWidth || box.width || 1);
  SHEET.clickAt = { host, nth: [...document.querySelectorAll('.fb')].indexOf(host), x: (event.clientX - box.left) / k, y: (event.clientY - box.top) / k, t: Date.now() };
}, { capture: true, passive: true });

window.addEventListener('resize', () => {
  if (!SHEET.root) return;
  foldBar(SHEET.root.querySelector('.sheet-bar'));
  SHEET.geo = null;
  sheetAim(true);
});

if (typeof ICON_SET !== 'undefined') {
  if (!ICON_SET.eraser) ICON_SET.eraser = '<path d="m7 21-4.3-4.3c-1-1-1-2.5 0-3.4l9.6-9.6c1-1 2.5-1 3.4 0l5.6 5.6c1 1 1 2.5 0 3.4L13 21" /> <path d="M22 21H7" /> <path d="m5 11 9 9" />';
  if (!ICON_SET.merge) ICON_SET.merge = '<path d="M2 12h6" /> <path d="M22 12h-6" /> <path d="M12 2v2" /> <path d="M12 8v2" /> <path d="M12 14v2" /> <path d="M12 20v2" /> <path d="m19 9-3 3 3 3" /> <path d="m5 15 3-3-3-3" />';
  if (!ICON_SET.unmerge) ICON_SET.unmerge = '<path d="M16 12h6" /> <path d="M8 12H2" /> <path d="M12 2v2" /> <path d="M12 8v2" /> <path d="M12 14v2" /> <path d="M12 20v2" /> <path d="m19 15 3-3-3-3" /> <path d="m5 9-3 3 3 3" />';
}

function sheetFeel() {
  const still = typeof motionCalm === 'function' && motionCalm();
  const level = typeof TIER !== 'undefined' ? TIER.level : 'full';
  if (still) return { k: 0, ms: 0, ease: SHEET_EASE };
  if (level === 'lite') return { k: 1800, ms: 150, ease: SHEET_EASE };
  if (level === 'medium') return { k: 760, ms: 320, ease: SHEET_EASE };
  return { k: 380, ms: 560, ease: SHEET_EASE };
}

function sheetSettle() {
  if (!SHEET.root) return;
  SHEET.geo = null;
  sheetAim();
}

function sheetAfter(anims, done) {
  const list = anims.filter(Boolean);
  SHEET.busy += 1;
  const end = () => {
    SHEET.busy = Math.max(0, SHEET.busy - 1);
    if (done) done();
    sheetSettle();
  };
  if (!list.length) {
    end();
    return;
  }
  Promise.all(list.map((anim) => anim.finished.catch(() => null))).then(end);
}

const SHEET_HINTS = [['Label', 'Value'], ['A', '10'], ['B', '15']];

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
  return [...SHEET.root.querySelectorAll('.sheet-scroll > .sheet-table td[data-r]')].find((td) => {
    const top = Number(td.dataset.r);
    const left = Number(td.dataset.c);
    return r >= top && r < top + td.rowSpan && c >= left && c < left + td.colSpan;
  }) || null;
}

function sheetCellNear(r, c) {
  const rows = SHEET.grid.rows;
  return cellAt(Math.max(0, Math.min(rows.length - 1, r)), Math.max(0, Math.min(rows[0].length - 1, c)));
}

const CELL_MIME = 'application/x-essay-cells';

const CELL_PARTS = /\\[\s\S]|\$(?!\s)[^$\n]+?(?<!\s)\$(?!\d)|\|/g;

function cellPipes(text, maths = !SHEET.grid.csv) {
  return text.replace(CELL_PARTS, (part) => (part === '|' ? '\\|' : part[0] === '$' && maths ? part.replace(/\|/g, '\\|') : part));
}

function cellBare(text) {
  return SHEET.grid.csv ? text : text.replace(CELL_PARTS, (part) => (part[0] === '$' ? part.replace(/\\\|/g, '|') : part));
}

function cellNodes(text) {
  const nodes = inlineNodes(cellBare(text));
  nodes.querySelectorAll('.chip').forEach((node) => node.classList.add('fchip'));
  return nodes;
}

function cellPlain(text) {
  return SHEET.grid.csv && !MERGE_MARKS.has(text) ? text : pipeWord(text);
}

function cellMd(td) {
  return cellPlain(cellPipes(nodesToMd(td).replace(/\\\\\n/g, ' ').replace(/\s+/g, ' ')).trim());
}

function cellTokens(text) {
  const whole = wrappedAt(text, 0);
  const styled = whole && whole.attrs !== undefined && whole.length === text.length;
  return { inner: styled ? whole.inner : text, tokens: styled ? whole.attrs.match(/[A-Za-z][\w-]*="[^"]*"|\S+/g) || [] : [] };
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
  SHEET.root.querySelectorAll('.sheet-scroll > .sheet-table td[data-r]').forEach((td) => {
    if (td.dataset.merged || (td.kept !== undefined && td.kept === cellMd(td))) return;
    sheetSay(Number(td.dataset.r), Number(td.dataset.c), joinFill(cellMd(td), td.dataset.fill || ''));
  });
}

function sheetUnder(r, c) {
  const { tied } = SHEET;
  return tied && tied.c === c ? [...tied.owners.keys()].filter((at) => tied.owners.get(at) === r && !mergeMark(at, c)) : [];
}

function sheetHidden(r, c) {
  return mergeMark(r, c) || Boolean(SHEET.tied && SHEET.tied.c === c && SHEET.tied.owners.has(r));
}

function sheetSay(r, c, text) {
  const { rows } = SHEET.grid;
  rows[r][c] = text;
  const said = splitFill(text).text;
  sheetUnder(r, c).forEach((at) => {
    rows[at][c] = joinFill(said, splitFill(rows[at][c]).fill);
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
  return axis === 'row' ? `row ${span.from + 1}` : `column ${colLetter(span.from)}`;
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

function sheetBodyStart() {
  if (SHEET.mode === 'below') return 1;
  if (!headOn()) return 0;
  return Math.max(1, parseInt(rowGet(S.panel.model, 'header-rows'), 10) || 1);
}

function sheetTotal() {
  const value = String(rowGet(S.panel.model, 'total') || '').trim();
  return SHEET.mode !== 'below' && Boolean(value) && !/^(no|off|false|0)$/i.test(value);
}

function pickLine(axis, a, b, quiet = false) {
  SHEET.quiet = quiet;
  const rows = SHEET.grid.rows.length;
  const width = SHEET.grid.rows[0].length;
  SHEET.picked = new Set();
  for (let i = Math.min(a, b); i <= Math.max(a, b); i += 1) {
    for (let j = 0; j < (axis === 'row' ? width : rows); j += 1) SHEET.picked.add(axis === 'row' ? cellKey(i, j) : cellKey(j, i));
  }
  SHEET.reach = axis === 'row' ? [b, width - 1] : [rows - 1, b];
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
  sheetMark();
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

function sheetColumnRefs(order) {
  const names = SHEET.grid.rows[0].map((name) => String(name || '').trim().toLowerCase());
  ['x', 'y'].forEach((key) => {
    const parts = (rowGet(S.panel.model, key) || '').split(',').map((part) => part.trim());
    const next = parts.map((part) => {
      const [, number, rest] = /^(\d+)\s*(=.*)?$/.exec(part) || [];
      if (!number || names.includes(number) || names[number - 1] === undefined) return part;
      const at = order.indexOf(number - 1);
      return at < 0 ? '' : `${at + 1}${rest || ''}`;
    });
    if (next.some((part, i) => part !== parts[i])) rowSet(S.panel.model, key, next.filter(Boolean).join(', '));
  });
}

function sheetRecolour(axis, order) {
  if (SHEET.mode === 'below' && axis === 'col') sheetColumnRefs(order);
  if (SHEET.mode !== 'below' || (axis === 'row') !== chartByRow()) return;
  const list = chartColours();
  if (!list.length) return;
  const next = order.slice(1).map((old) => list[old - 1] || 'auto');
  while (next.length && next[next.length - 1] === 'auto') next.pop();
  rowSet(S.panel.model, 'colors', next.join(', '));
}

function paintLine(axis, anchor) {
  if (SHEET.mode === 'below') swatchMenu(anchor, TEXT_COLORS.filter((color) => color !== '#ffffff'), (value) => chartPaint(axis, value), 'Automatic');
  else swatchMenu(anchor, [...HIGHLIGHTS, ...TEXT_COLORS], (value) => restyle({ key: 'fill', value }), 'None');
}

function lineItems(axis) {
  const span = lineSpan(axis) || { from: 0, to: 0 };
  const chart = SHEET.mode === 'below';
  const items = axis === 'row'
    ? [
        { value: 'rowAbove', label: 'Insert row above', stay: true, disabled: span.from === 0 && (headOn() || chart) },
        { value: 'rowBelow', label: 'Insert row below', stay: true },
      ]
    : [
        { value: 'colLeft', label: 'Insert column left', stay: true, disabled: chart && span.from === 0 },
        { value: 'colRight', label: 'Insert column right', stay: true },
      ];
  if (axis === 'col') {
    const sortable = sheetSortable();
    items.push({ value: 'sortUp', label: 'Sort A to Z', rule: true, disabled: !sortable }, { value: 'sortDown', label: 'Sort Z to A', disabled: !sortable });
    if (!chart) items.push({ value: 'align', label: 'Align', rule: true });
  }
  if (axis === 'row' && !chart && span.from === 0 && span.to === 0) items.push({ value: 'header', label: headOn() ? 'Remove header row' : 'Make header row', rule: true });
  const paint = paintLabel(axis);
  const last = items[items.length - 1];
  if (paint) items.push({ value: 'paint', label: paint, rule: !['align', 'header'].includes(last.value) });
  items.push({ value: 'clear', label: 'Clear contents', hint: 'Delete', rule: true });
  const many = span.to - span.from + 1;
  items.push({ value: axis === 'row' ? 'delRows' : 'delCols', label: `<span class="sheet-del">Delete ${many > 1 ? `${many} ${axis === 'row' ? 'rows' : 'columns'}` : axis === 'row' ? 'row' : 'column'}</span>`, hint: 'Ctrl+Shift+-', stay: true, disabled: !canDelete(axis) });
  return items;
}

function sheetMenuOpen() {
  return typeof openMenu !== 'undefined' && openMenu && openMenu.sheet ? openMenu : null;
}

function sheetMenu(anchor, items, act, up = false) {
  showMenu(anchor, items, '', act, up);
  if (!openMenu || openMenu.button !== anchor) return;
  openMenu.sheet = true;
  openMenu.gone = () => {
    if (!SHEET.root) return;
    SHEET.root.classList.remove('menued');
    sheetGripPreview(null);
  };
  sheetMenuClear(openMenu.node);
}

function sheetMenuClear(node) {
  const scroller = $('#scroll');
  if (!document.documentElement.classList.contains('phone') || !scroller || !SHEET.active) return;
  const under = SHEET.active.getBoundingClientRect().bottom + 24 - (innerHeight - node.offsetHeight * UI.size);
  if (under > 0) scroller.scrollBy({ top: under, behavior: motionCalm() ? 'auto' : 'smooth' });
}

function sheetMenuKey(event) {
  const menu = sheetMenuOpen();
  if (!menu || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return false;
  const lit = menu.node.querySelector('.list-row.active');
  if (['ArrowDown', 'ArrowUp', 'Home', 'End'].includes(event.key) || (event.key === 'Enter' && lit)) {
    menu.move(event);
    return true;
  }
  if (event.key.length === 1 || ['Enter', 'Tab', 'ArrowLeft', 'ArrowRight'].includes(event.key)) closeMenu();
  return false;
}

function sheetMenuRenew() {
  const menu = sheetMenuOpen();
  if (!menu || !menu.renew) return;
  menu.renew();
  sheetMenuClear(menu.node);
  const target = SHEET.point && document.elementFromPoint(SHEET.point.x, SHEET.point.y);
  if (target && menu.node.contains(target)) sheetGripPreview({ target });
}

function sheetInsertItems() {
  const chart = SHEET.mode === 'below';
  const first = (axis) => (lineSpan(axis) || { from: 0 }).from === 0;
  return [
    { value: 'rowAbove', label: 'Insert row above', stay: true, disabled: first('row') && (chart || headOn()) },
    { value: 'rowBelow', label: 'Insert row below', stay: true },
    { value: 'colLeft', label: 'Insert column left', rule: true, stay: true, disabled: chart && first('col') },
    { value: 'colRight', label: 'Insert column right', stay: true },
  ];
}

function sheetDeleteItems() {
  return [
    { value: 'delRows', label: `<span class="sheet-del">Delete ${lineName('row')}</span>`, hint: 'Ctrl+Shift+-', stay: true, disabled: !canDelete('row') },
    { value: 'delCols', label: `<span class="sheet-del">Delete ${lineName('col')}</span>`, stay: true, disabled: !canDelete('col') },
  ];
}

function lineMenu(axis, index, anchor) {
  if (!SHEET.root) return;
  readSheet();
  const span = lineSpan(axis);
  const inside = pickedAxis() === axis && span && index >= span.from && index <= span.to;
  if (!inside) pickLine(axis, index, index);
  const grip = (at) => SHEET.root.querySelector(axis === 'row' ? `.row-handle[data-r="${at}"] .sheet-grip` : `.col-handle[data-c="${at}"] .sheet-grip`);
  const first = anchor ? anchor.querySelector('.sheet-grip') || anchor : grip(index);
  if (!first) return;
  SHEET.menuAt = Date.now();
  sheetMenu(first, () => lineItems(axis), (value) => {
    const { from } = lineSpan(axis) || { from: index };
    const spot = first.isConnected ? first : grip(from);
    if (value === 'paint') paintLine(axis, spot);
    else if (value === 'align') sheetAlignMenu(spot);
    else if (value === 'header') sheetHeader();
    else if (value === 'sortUp' || value === 'sortDown') sheetSort(from, value === 'sortDown');
    else if (value === 'clear') sheetClear();
    else {
      changeShape(value);
      const now = lineSpan(axis);
      if (!now) return;
      SHEET.anchor = axis === 'row' ? [now.from, 0] : [0, now.from];
      pickLine(axis, now.from, now.from);
      if (openMenu && !first.isConnected) openMenu.button = grip(now.from) || openMenu.button;
    }
  });
  SHEET.root.classList.toggle('menued', Boolean(openMenu && openMenu.button === first));
}

function sheetCellMenu(td, anchor) {
  if (!SHEET.root || !td) return;
  readSheet();
  const r = Number(td.dataset.r);
  const c = Number(td.dataset.c);
  if (!SHEET.picked.has(cellKey(r, c))) {
    SHEET.picked = new Set();
    SHEET.active = td;
    paintPicked();
  }
  const items = () => {
    const list = [
      { value: 'clear', label: SHEET.picked.size ? 'Clear cells' : 'Clear cell', hint: 'Delete' },
      ...sheetInsertItems().map((item, index) => ({ ...item, rule: index === 0 })),
      ...sheetDeleteItems().map((item, index) => ({ ...item, rule: index === 0 })),
    ];
    if (canMerge()) list.splice(1, 0, { value: 'merge', label: 'Merge cells' });
    if (canUnmerge()) list.splice(1, 0, { value: 'unmerge', label: 'Unmerge cells' });
    return list;
  };
  SHEET.menuAt = Date.now();
  SHEET.root.classList.add('menued');
  sheetMenu(anchor || td, items, (value) => {
    if (value === 'clear') {
      if (SHEET.picked.size) sheetClear();
      else sheetClearCell(SHEET.active || td);
    } else if (value === 'merge') mergeCells();
    else if (value === 'unmerge') unmergeCells();
    else changeShape(value);
  });
}

function sheetClearCell(td) {
  if (!td || !SHEET.root) return;
  readSheet();
  const r = Number(td.dataset.r);
  const c = Number(td.dataset.c);
  if (!SHEET.grid.rows[r] || !String(SHEET.grid.rows[r][c] || '').trim()) return;
  sheetMark();
  sheetSay(r, c, joinFill('', splitFill(String(SHEET.grid.rows[r][c] || '')).fill || ''));
  if (sheetUnder(r, c).length) sheetFill(td, '');
  else drawSheet();
  sheetCommit(250);
  const next = cellAt(r, c);
  if (next) caretPlace(next, null);
}

function sheetHandleMenu(axis, index) {
  lineMenu(axis === 'col' ? 'col' : 'row', index);
}

function sheetAlignMenu(anchor) {
  const box = bounds();
  if (!box) return;
  const shown = sheetAligns(SHEET.grid.rows, SHEET.grid.sep || [], headOn() || SHEET.mode === 'below');
  const now = shown[box.left] || 'left';
  showMenu(anchor, [
    { value: 'left', label: 'Left', icon: 'alignLeft' },
    { value: 'center', label: 'Centre', icon: 'alignCenter' },
    { value: 'right', label: 'Right', icon: 'alignRight' },
  ], now, (value) => alignColumns(value));
}

function sheetHeader() {
  sheetMark();
  readSheet();
  rowSet(S.panel.model, 'header', headOn() ? 'no' : '');
  drawSheet();
  sheetCommit(200);
}

const MERGE_MARKS = new Set(['<<', '>>', '^^']);

function sheetWhole(box) {
  if (!box) return box;
  const cells = mergeMarksIn(box).flatMap(([r, c]) => [[r, c], mergeOwner(r, c)]);
  if (SHEET.tied) SHEET.tied.owners.forEach((owner, r) => {
    const { c } = SHEET.tied;
    if (c >= box.left && c <= box.right && r >= box.top && owner <= box.bottom) cells.push([r, c], [owner, c]);
  });
  const full = cells.reduce((out, [r, c]) => ({ top: Math.min(out.top, r), bottom: Math.max(out.bottom, r), left: Math.min(out.left, c), right: Math.max(out.right, c) }), box);
  return ['top', 'bottom', 'left', 'right'].every((side) => full[side] === box[side]) ? box : sheetWhole(full);
}

function mergeCells() {
  readSheet();
  const box = sheetWhole(bounds());
  if (!box || (box.top === box.bottom && box.left === box.right)) {
    toast('Select two or more cells');
    return;
  }
  sheetMark();
  const rows = SHEET.grid.rows;
  const texts = [];
  const { fill } = splitFill(rows[box.top][box.left]);
  for (let r = box.top; r <= box.bottom; r += 1) {
    for (let c = box.left; c <= box.right; c += 1) {
      const text = splitFill(rows[r][c]).text.trim();
      if (text && !sheetHidden(r, c)) texts.push(text);
      rows[r][c] = r === box.top ? (c === box.left ? '' : '<<') : '^^';
    }
  }
  rows[box.top][box.left] = joinFill(texts.join(' '), fill);
  SHEET.picked = new Set();
  drawSheet();
  sheetCommit(250);
  sheetFocus(box.top, box.left);
}

function canMerge() {
  const box = bounds();
  return Boolean(box) && (box.top !== box.bottom || box.left !== box.right);
}

function mergeMark(r, c) {
  const rows = SHEET.grid.rows;
  return Boolean(rows[r]) && c >= 0 && c < rows[r].length && MERGE_MARKS.has(String(rows[r][c]).trim());
}

function mergeOwner(r, c) {
  let top = r;
  let left = c;
  while (top > 0 && String(SHEET.grid.rows[top][left]).trim() === '^^') top -= 1;
  while (left > 0 && String(SHEET.grid.rows[top][left]).trim() === '<<') left -= 1;
  return [top, left];
}

function mergeMarksIn(box) {
  if (!box || !SHEET.grid) return [];
  const owners = new Map();
  for (let r = box.top; r <= box.bottom; r += 1) {
    for (let c = box.left; c <= box.right; c += 1) {
      const at = mergeMark(r, c) ? mergeOwner(r, c) : mergeMark(r, c + 1) || mergeMark(r + 1, c) ? [r, c] : null;
      if (at) owners.set(cellKey(at[0], at[1]), at);
    }
  }
  const marked = [];
  owners.forEach(([r, c]) => {
    let right = c;
    while (mergeMark(r, right + 1) && String(SHEET.grid.rows[r][right + 1]).trim() === '<<') right += 1;
    let bottom = r;
    while (mergeMark(bottom + 1, c) && String(SHEET.grid.rows[bottom + 1][c]).trim() === '^^') bottom += 1;
    for (let i = r; i <= bottom; i += 1) for (let j = c; j <= right; j += 1) if (mergeMark(i, j)) marked.push([i, j]);
  });
  return marked;
}

function canUnmerge() {
  return mergeMarksIn(bounds()).length > 0;
}

function unmergeCells() {
  readSheet();
  const rows = SHEET.grid.rows;
  const box = bounds();
  const marked = mergeMarksIn(box);
  if (!marked.length) return;
  sheetMark();
  marked.forEach(([r, c]) => {
    rows[r][c] = '';
  });
  SHEET.picked = new Set();
  drawSheet();
  sheetCommit(250);
  sheetFocus(box.top, box.left);
}

function sheetMine(panel) {
  const range = panel && panel.range;
  return Boolean(SHEET.root && SHEET.range && range) && (range === SHEET.range || (range.uid ? range.uid === SHEET.range.uid : range.start === SHEET.range.start));
}

function sheetOwn() {
  if (srcHome() && SRC.back && sheetMine(SRC.back.panel)) {
    srcKeepDraft();
    srcGiveBack();
  }
  return sheetMine(S.panel);
}

function sheetCommit(delay = 450) {
  if (!sheetOwn()) return;
  readSheet();
  sheetSave(delay);
}

function sheetDelim(text) {
  const first = text.split('\n').find((line) => line.trim()) || '';
  if (first.includes('\t')) return '\t';
  const steady = (delim) => {
    const counts = sheetCsv(text, delim).filter((row) => row.some((cell) => cell.trim())).map((row) => row.length);
    return counts.length > 0 && counts[0] > 1 && counts.every((count) => count === counts[0]);
  };
  return !steady(',') && steady(';') ? ';' : ',';
}

function sheetRead(lines) {
  const used = lines.filter((line) => line.trim());
  if (!used.length || used[0].trim().startsWith('|')) return parseGrid(lines);
  const text = lines.join('\n');
  const delim = sheetDelim(text);
  const rows = sheetCsv(text, delim).filter((row) => row.some((cell) => cell.trim())).map((row) => row.map((cell) => cell.trim()));
  return { rows, sep: null, csv: true, tab: delim === '\t', delim };
}

const SHEET_SIGN = /^(?:\||%%|:::|---|```|\/\/(?:\s|$))/;

function sheetWrite(grid) {
  if (!grid.csv) return serializeGrid(grid);
  const delim = grid.tab ? '\t' : grid.delim || ',';
  const width = Math.max(...grid.rows.map((row) => row.length));
  const field = (cell, c) => {
    const text = String(cell);
    return (!c && SHEET_SIGN.test(text)) || text.includes(delim) || text.includes('"') || /[\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
  };
  return grid.rows.map((row) => [...row, ...Array(width - row.length).fill('')].map(field).join(delim));
}

function sheetSoon() {
  clearTimeout(SHEET.soon);
  SHEET.soon = setTimeout(() => {
    sheetFlush();
    saveShown();
  }, 160);
  saveShown();
}

function sheetFlush() {
  if (!SHEET.soon) return;
  clearTimeout(SHEET.soon);
  SHEET.soon = 0;
  sheetSave();
}

function sheetSave(delay = 450) {
  if (!sheetOwn()) return;
  const grid = SHEET.grid;
  if (grid.csv && grid.rows.some((row) => row.some((cell) => MERGE_MARKS.has(String(cell).trim())))) {
    grid.rows = grid.rows.map((row) => row.map((cell) => (MERGE_MARKS.has(String(cell).trim()) ? cell : pipeWord(cellPipes(String(cell), true)))));
    grid.csv = false;
    grid.tab = false;
    grid.sep = null;
  }
  S.panel.model.body = sheetWrite(grid);
  sheetSend(delay);
}

function sheetSend(delay, text = null) {
  if (text) {
    setRangeLines(S.panel.range, text);
    schedule(delay);
  } else commitPanel(delay);
  clearTimeout(SHEET.timer);
  SHEET.timer = setTimeout(() => {
    if (sheetMine(S.panel)) {
      const active = document.activeElement;
      renderPanel();
      if (active && SHEET.root.contains(active)) active.focus({ preventScroll: true });
    }
  }, delay + 250);
}

function sheetSnap() {
  const model = S.panel.model;
  const range = S.panel.range;
  const text = range && range.end >= range.start ? lines().slice(range.start - 1, range.end) : null;
  return JSON.stringify({ kind: model.kind, rows: model.rows, body: model.body, text });
}

function sheetSeal() {
  if (typeof FLOW === 'undefined' || !FLOW.on || !FLOW.editor) return;
  FLOW.editor.view.dispatch(FLOW.editor.state.tr.setMeta('closeHistory$', true).setMeta('addToHistory', false));
}

function sheetMark() {
  if (!sheetOwn()) return;
  const snap = sheetSnap();
  if (SHEET.undo[SHEET.undo.length - 1] !== snap) SHEET.undo.push(snap);
  if (SHEET.undo.length > 100) SHEET.undo.shift();
  SHEET.redo = [];
  SHEET.typing = false;
  sheetSeal();
}

function sheetUndo(back) {
  if (!sheetOwn()) return false;
  const from = back ? SHEET.undo : SHEET.redo;
  const to = back ? SHEET.redo : SHEET.undo;
  const now = sheetSnap();
  let snap = from.pop();
  while (snap === now && from.length) snap = from.pop();
  if (!snap || snap === now) return false;
  to.push(now);
  const at = SHEET.active ? [Number(SHEET.active.dataset.r), Number(SHEET.active.dataset.c)] : [sheetBodyStart(), 0];
  const data = JSON.parse(snap);
  Object.assign(S.panel.model, { kind: data.kind, rows: data.rows, body: data.body });
  if (S.panel.range && ['table', 'pipetable'].includes(data.kind)) S.panel.range.kind = data.kind;
  SHEET.grid = sheetRead(data.body);
  SHEET.picked = new Set();
  SHEET.typing = false;
  sheetSeal();
  drawSheet();
  sheetSend(150, data.text);
  sheetSeal();
  sheetFocus(at[0], at[1]);
  return true;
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
  flowPaintSoon();
  const list = targets().filter(([r, c]) => !sheetHidden(r, c));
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
  SHEET.root.querySelectorAll('.sheet-scroll > .sheet-table td[data-r]').forEach((td) => td.classList.toggle('picked', SHEET.picked.has(cellKey(td.dataset.r, td.dataset.c))));
  SHEET.root.classList.toggle('picking', SHEET.picked.size > 0);
  const box = bounds();
  const axis = pickedAxis();
  const here = SHEET.touch && SHEET.active && SHEET.active.isConnected ? [Number(SHEET.active.dataset.r), Number(SHEET.active.dataset.c)] : null;
  SHEET.root.querySelectorAll('.row-handle').forEach((th) => {
    const r = Number(th.dataset.r);
    th.classList.toggle('on', Boolean(box) && r >= box.top && r <= box.bottom);
    th.classList.toggle('lit', axis === 'row' && r >= box.top && r <= box.bottom);
    th.classList.toggle('held', Boolean(here) && here[0] === r);
  });
  SHEET.root.querySelectorAll('.col-handle').forEach((th) => {
    const c = Number(th.dataset.c);
    th.classList.toggle('on', Boolean(box) && c >= box.left && c <= box.right);
    th.classList.toggle('lit', axis === 'col' && c >= box.left && c <= box.right);
    th.classList.toggle('held', Boolean(here) && here[1] === c);
  });
  stripState();
  sheetAim();
  sheetMenuRenew();
}

function pickRect(from, to) {
  SHEET.quiet = false;
  SHEET.picked = new Set();
  const [r1, r2] = [Math.min(from[0], to[0]), Math.max(from[0], to[0])];
  const [c1, c2] = [Math.min(from[1], to[1]), Math.max(from[1], to[1])];
  for (let r = r1; r <= r2; r += 1) for (let c = c1; c <= c2; c += 1) SHEET.picked.add(cellKey(r, c));
  if (SHEET.picked.size === 1) SHEET.picked = new Set();
  SHEET.reach = to.slice();
  paintPicked();
}

function restyle(change) {
  readSheet();
  const list = targets().filter(([r, c]) => !sheetHidden(r, c));
  if (!list.length) return;
  sheetMark();
  if (change.flag && change.on === undefined) {
    change.on = !list.every(([r, c]) => cellTokens(SHEET.grid.rows[r][c]).tokens.includes(change.flag));
  }
  list.flatMap(([r, c]) => [[r, c], ...sheetUnder(r, c).map((at) => [at, c])]).forEach(([r, c]) => {
    SHEET.grid.rows[r][c] = cellStyle(SHEET.grid.rows[r][c], change);
  });
  drawSheet();
  sheetCommit(250);
}

function alignColumns(value) {
  readSheet();
  const box = bounds();
  if (!box) return;
  sheetMark();
  const width = SHEET.grid.rows[0].length;
  const spec = SHEET.mode === 'below' ? [] : (rowGet(S.panel.model, 'align') || '').toLowerCase().replace(/,/g, ' ').split(/\s+/).filter(Boolean);
  if (spec.length === 1 || spec.length === width) {
    const list = spec.length === 1 ? Array(width).fill(spec[0]) : spec;
    for (let c = box.left; c <= box.right; c += 1) list[c] = { left: 'l', center: 'c', right: 'r' }[value] || 'l';
    rowSet(S.panel.model, 'align', list.join(' '));
  } else {
    if (!SHEET.grid.sep || SHEET.grid.sep.length !== width) SHEET.grid.sep = Array(width).fill('---');
    for (let c = box.left; c <= box.right; c += 1) SHEET.grid.sep[c] = { left: ':---', center: ':---:', right: '---:' }[value] || '---';
  }
  drawSheet();
  sheetCommit(250);
}

function sheetSizable() {
  if (SHEET.mode === 'below' || !S.panel) return false;
  const turned = String(rowGet(S.panel.model, 'transpose') || '').trim();
  return !(turned && !/^(no|off|false)$/i.test(turned)) && !String(rowGet(S.panel.model, 'cols') || '').trim();
}

function sheetWidthList(count) {
  if (!sheetSizable()) return null;
  const list = String(rowGet(S.panel.model, 'widths') || '').split(/[\s,]+/).filter(Boolean).map((item) => parseFloat(item));
  if (list.length !== count || list.some((value) => !(value > 0))) return null;
  const total = list.reduce((sum, value) => sum + value, 0);
  return list.map((value) => (value / total) * 100);
}

function sheetWidthsSet(list) {
  if (!list || !list.length) {
    rowSet(S.panel.model, 'widths', '');
    return;
  }
  const total = list.reduce((sum, value) => sum + value, 0);
  rowSet(S.panel.model, 'widths', list.map((value) => String(Math.round((value / total) * 1000) / 10)).join(' '));
}

function sheetAlignList(count) {
  if (SHEET.mode === 'below' || !S.panel || count < 2) return null;
  const list = String(rowGet(S.panel.model, 'align') || '').toLowerCase().replace(/,/g, ' ').split(/\s+/).filter(Boolean);
  return list.length === count ? list : null;
}

function sheetMarksEdit(key, count, change) {
  const text = String(rowGet(S.panel.model, key) || '');
  const found = [...text.matchAll(/#(\d+)(?:\s*=\s*(\d+))?/g)];
  if (!found.length) return;
  const list = Array(count).fill('');
  found.forEach(([, at, value]) => {
    if (Number(at) >= 1 && Number(at) <= count) list[Number(at) - 1] = `=${value ?? ''}`;
  });
  const kept = change(list, '').map((value, c) => (value ? `#${c + 1}${value === '=' ? '' : value}` : '')).filter(Boolean);
  rowSet(S.panel.model, key, [...text.split(',').map((part) => part.trim()).filter((part) => part && !part.startsWith('#')), ...kept].join(', '));
}

function sheetColumnsEdit(count, change) {
  if (S.panel && SHEET.mode !== 'below') ['group', 'decimals'].forEach((key) => sheetMarksEdit(key, count, change));
  const widths = sheetWidthList(count);
  if (widths) sheetWidthsSet(change(widths.slice(), 100 / count));
  const aligns = sheetAlignList(count);
  if (aligns) rowSet(S.panel.model, 'align', change(aligns.slice(), 'l').join(' '));
}

function sheetGroup() {
  if (!S.panel || !sheetSizable()) return -1;
  const wanted = String(rowGet(S.panel.model, 'group') || '').trim();
  const head = SHEET.grid.rows[0];
  const named = wanted ? head.findIndex((cell) => splitFill(cell).text.trim().toLowerCase() === wanted.toLowerCase()) : -1;
  const at = named >= 0 ? named : Number((wanted.match(/^#(\d+)$/) || [])[1] || 0) - 1;
  return at < head.length ? at : -1;
}

function sheetOwners(rows, c) {
  const last = rows.length - (sheetTotal() ? 1 : 0);
  const owners = new Map();
  const words = (r) => splitFill(rows[r][c]).text.trim();
  let held = -1;
  for (let r = sheetBodyStart(); r < last; r += 1) {
    const mark = String(rows[r][c]).trim();
    if (mark === '<<' || String(rows[r][c + 1] ?? '').trim() === '<<') held = -1;
    else if (mark === '^^' || (held >= 0 && words(r) && words(r) === words(held))) {
      if (held >= 0) owners.set(r, held);
    } else held = words(r) ? r : -1;
  }
  return owners;
}

function sheetRegroup(td) {
  const c = sheetGroup();
  if (c < 0 || !td || Number(td.dataset.c) !== c) return;
  if (![...sheetOwners(SHEET.grid.rows, c).keys()].some((r) => !sheetHidden(r, c))) return;
  requestAnimationFrame(() => {
    if (!SHEET.root || SHEET.drag) return;
    readSheet();
    drawSheet();
  });
}

function sheetJoin(at, near, held) {
  const c = sheetGroup();
  const { rows } = SHEET.grid;
  if (c < 0 || mergeMark(at, c)) return;
  const from = held ? at - 1 : near === null || near < sheetBodyStart() ? -1 : near < at ? near : at + 1;
  if (from >= 0 && rows[from] && String(rows[from][c]).trim() !== '<<') rows[at][c] = rows[from][c];
}

function sheetTable() {
  return SHEET.root ? SHEET.root.querySelector('.sheet-scroll > .sheet-table') : null;
}

function sheetLineCells(axis, i) {
  return [...SHEET.root.querySelectorAll(`.sheet-scroll > .sheet-table td[data-${axis === 'row' ? 'r' : 'c'}="${i}"]`)];
}

function sheetBusy() {
  const rows = SHEET.grid.rows;
  return rows.length * rows[0].length > 1600;
}

function sheetGrow(lines) {
  const feel = sheetFeel();
  if (!feel.ms || !SHEET.root || !lines.length || sheetBusy()) return;
  const cells = lines.flatMap((r) => sheetLineCells('row', r));
  const open = cells.map((td) => {
    const style = getComputedStyle(td);
    return { paddingTop: style.paddingTop, paddingBottom: style.paddingBottom, lineHeight: style.lineHeight, color: style.color };
  });
  sheetAfter(cells.map((td, i) => td.animate([{ paddingTop: '0px', paddingBottom: '0px', lineHeight: '0px', color: 'transparent' }, open[i]], { duration: feel.ms, easing: feel.ease })));
  SHEET.geo = null;
}

function sheetRowsOut(from, count) {
  if (!sheetFeel().ms || !SHEET.root || sheetBusy()) return null;
  const width = SHEET.grid.rows[0].length;
  const out = [];
  for (let r = from; r < from + count; r += 1) {
    const handle = sheetTable().querySelector(`th.row-handle[data-r="${r}"]`);
    const cells = handle ? [...handle.parentNode.querySelectorAll('td[data-r]')] : [];
    if (!cells.length || cells.some((td) => td.rowSpan > 1) || cells.reduce((sum, td) => sum + td.colSpan, 0) !== width) return null;
    out.push(h('tr', { class: `${handle.parentNode.className} sheet-closing`.trim() }, h('th', { class: 'sheet-gap' }), ...cells.map(sheetClone)));
  }
  return out;
}

function sheetShrink(gone, at) {
  const feel = sheetFeel();
  const table = sheetTable();
  if (!gone || !gone.length || !feel.ms || !table) return;
  const next = table.querySelector(`th.row-handle[data-r="${at}"]`);
  gone.forEach((tr) => table.insertBefore(tr, next ? next.parentNode : null));
  const anims = gone.flatMap((tr) => [...tr.querySelectorAll('td')].map((td) => {
    const style = getComputedStyle(td);
    return td.animate([{ paddingTop: style.paddingTop, paddingBottom: style.paddingBottom, lineHeight: style.lineHeight, color: style.color }, { paddingTop: '0px', paddingBottom: '0px', lineHeight: '0px', color: 'transparent' }], { duration: feel.ms * 0.8, easing: feel.ease, fill: 'forwards' });
  }));
  sheetAfter(anims, () => gone.forEach((tr) => tr.remove()));
}

function sheetSpan() {
  if (!SHEET.root || !sheetFeel().ms || sheetBusy()) return null;
  SHEET.geo = null;
  const geo = sheetGeo();
  const table = sheetTable();
  return geo && table ? { cols: geo.cols.map((col) => col.size), w: table.offsetWidth } : null;
}

function sheetColsOut(from, count) {
  if (!sheetFeel().ms || !SHEET.root || sheetBusy()) return null;
  const table = sheetTable();
  const out = [];
  for (let r = 0; r < SHEET.grid.rows.length; r += 1) {
    const cells = [];
    for (let c = from; c < from + count; c += 1) {
      const td = table.querySelector(`td[data-r="${r}"][data-c="${c}"]`);
      if (!td || td.rowSpan > 1 || td.colSpan > 1) return null;
      const style = getComputedStyle(td);
      const clone = sheetClone(td);
      const keep = h('div', { class: 'sheet-keep' }, ...clone.childNodes);
      keep.style.width = `${td.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight)}px`;
      clone.replaceChildren(keep);
      cells.push(clone);
    }
    out.push(cells);
  }
  return out;
}

function sheetColsIn(gone, at) {
  const table = sheetTable();
  const placed = [];
  const before = (tr) => [...tr.children].find((cell) => Number(cell.dataset.c) >= at) || null;
  const handles = table.querySelector('tr.sheet-handles');
  gone[0].forEach(() => {
    const th = h('th', { class: 'sheet-gap' });
    handles.insertBefore(th, before(handles));
    placed.push(th);
  });
  gone.forEach((cells, r) => {
    const handle = table.querySelector(`th.row-handle[data-r="${r}"]`);
    if (!handle) return;
    const tr = handle.parentNode;
    const spot = before(tr);
    cells.forEach((td) => {
      td.classList.add('sheet-closing');
      tr.insertBefore(td, spot);
      placed.push(td);
    });
  });
  return placed;
}

function sheetSlide(from, to, w0, w1, extra = {}) {
  const feel = sheetFeel();
  const table = sheetTable();
  const finish = () => {
    if (extra.done) extra.done();
  };
  if (!feel.ms || !table || from.length !== to.length) {
    finish();
    return;
  }
  const css = table.style.cssText;
  const group = table.querySelector(':scope > colgroup');
  if (group) group.remove();
  const cols = from.map((value) => h('col', { style: `width:${value}px` }));
  const temp = h('colgroup', {}, h('col', { class: 'sheet-gutter' }), ...cols);
  table.prepend(temp);
  Object.assign(table.style, { tableLayout: 'fixed', width: `${w0}px`, minWidth: '' });
  table.classList.add('sheet-sliding');
  const timing = { duration: feel.ms * 0.8, easing: feel.ease, fill: 'forwards' };
  const anims = [table.animate([{ width: `${w0}px` }, { width: `${w1}px` }], timing), ...cols.map((col, i) => col.animate([{ width: `${from[i]}px` }, { width: `${to[i]}px` }], timing))];
  const sides = (td) => {
    const style = getComputedStyle(td);
    return { paddingLeft: style.paddingLeft, paddingRight: style.paddingRight };
  };
  const shut = { paddingLeft: '0px', paddingRight: '0px' };
  (extra.fresh || []).forEach((td) => {
    const ink = getComputedStyle(td).color;
    td.classList.add('sheet-opening');
    anims.push(td.animate([shut, sides(td)], timing), td.animate([{ color: 'transparent' }, { color: ink }], { duration: feel.ms * 0.6, delay: feel.ms * 0.25, easing: feel.ease, fill: 'backwards' }));
  });
  (extra.gone || []).forEach((td) => {
    if (td.tagName !== 'TD') return;
    const keep = td.querySelector('.sheet-keep');
    anims.push(td.animate([{ ...sides(td), color: getComputedStyle(td).color }, { ...shut, color: 'transparent' }], timing));
    if (keep) anims.push(keep.animate([{ height: `${keep.offsetHeight}px` }, { height: '0px' }], timing));
  });
  sheetAfter(anims, () => {
    if (temp.isConnected) {
      anims.forEach((anim) => anim.cancel());
      temp.remove();
      if (group) table.prepend(group);
      table.style.cssText = css;
      table.classList.remove('sheet-sliding');
    }
    (extra.fresh || []).forEach((td) => td.classList.remove('sheet-opening'));
    (extra.gone || []).forEach((node) => node.remove());
    finish();
  });
}

function sheetInk(cells, origin) {
  const feel = sheetFeel();
  if (!feel.ms || cells.length > 400) return;
  cells.forEach((td) => {
    const wait = Math.min(240, (Math.abs(Number(td.dataset.r) - origin[0]) + Math.abs(Number(td.dataset.c) - origin[1])) * 24);
    td.animate([{ color: 'transparent' }, { color: getComputedStyle(td).color }], { duration: feel.ms * 0.7, delay: wait, easing: feel.ease, fill: 'backwards' });
  });
}

function sheetUnslot(cells, nodes) {
  nodes.forEach((node) => node.remove());
  cells.forEach((td) => {
    td.classList.add('sheet-landed');
    td.classList.remove('sheet-slot');
  });
  requestAnimationFrame(() => cells.forEach((td) => td.classList.remove('sheet-landed')));
}

function sheetFlyRows(before, order, first, last) {
  const feel = sheetFeel();
  if (!feel.ms || !SHEET.root || !before || sheetBusy()) return;
  SHEET.geo = null;
  const geo = sheetGeo();
  if (!geo) return;
  const nodes = [];
  const cells = [];
  const anims = [];
  for (let r = first; r < last; r += 1) {
    const was = before[order[r]];
    if (order[r] === r || !was || !geo.rows[r]) continue;
    const fly = sheetStrip('row', r, geo, 'sheet-fly');
    nodes.push(fly.node);
    cells.push(...sheetLineCells('row', r));
    anims.push(fly.node.animate([{ transform: `translate(${fly.x0}px, ${was.at}px)` }, { transform: `translate(${fly.x0}px, ${fly.y0}px)` }], { duration: feel.ms, easing: feel.ease, fill: 'forwards' }));
  }
  cells.forEach((td) => td.classList.add('sheet-slot'));
  sheetAfter(anims, () => sheetUnslot(cells, nodes));
}

function sheetHeal(axis, from, count) {
  const rows = SHEET.grid.rows;
  const next = from + count;
  if (axis === 'row') {
    if (next >= rows.length) return;
    rows[next].forEach((cell, c) => {
      if (String(cell).trim() !== '^^') return;
      const [r0, c0] = mergeOwner(next, c);
      if (r0 < from) return;
      rows[next][c] = c === c0 ? rows[r0][c0] : '<<';
    });
  } else {
    if (next >= rows[0].length) return;
    rows.forEach((row, r) => {
      if (String(row[next]).trim() !== '<<') return;
      const [r0, c0] = mergeOwner(r, next);
      if (c0 < from || r0 !== r) return;
      row[next] = row[c0];
    });
  }
}

function sheetCanInsert(axis, at) {
  if (axis === 'row') return (at > 0 || !(headOn() || SHEET.mode === 'below')) && !(sheetTotal() && at >= SHEET.grid.rows.length);
  return at > 0 || SHEET.mode !== 'below';
}

function sheetRowSpot(at) {
  const rows = SHEET.grid.rows;
  return sheetTotal() && at >= rows.length ? Math.max(sheetBodyStart(), rows.length - 1) : at;
}

function sheetInsert(axis, wanted, focus, near = null) {
  if (!SHEET.root) return;
  readSheet();
  sheetMark();
  const at = axis === 'row' ? sheetRowSpot(wanted) : wanted;
  const before = axis === 'col' ? sheetSpan() : null;
  const rows = SHEET.grid.rows;
  const width = rows[0].length;
  const keep = SHEET.active && SHEET.active.isConnected ? [Number(SHEET.active.dataset.r), Number(SHEET.active.dataset.c)] : [at, 0];
  const order = [...Array(axis === 'row' ? rows.length : width).keys()];
  order.splice(at, 0, -1);
  sheetRecolour(axis, order);
  if (axis === 'row') {
    const held = Boolean(SHEET.tied && SHEET.tied.owners.has(at));
    const below = rows[at] || [];
    rows.splice(at, 0, Array.from({ length: width }, (_, c) => (String(below[c] || '').trim() === '^^' ? '^^' : '')));
    sheetJoin(at, near, held);
  } else {
    const fresh = rows.map((row, r) => {
      if (at >= width || !mergeMark(r, at)) return '';
      const [top, left] = mergeOwner(r, at);
      return left === at ? '' : r === top ? '<<' : '^^';
    });
    rows.forEach((row, r) => row.splice(at, 0, fresh[r]));
    if (SHEET.grid.sep) SHEET.grid.sep.splice(at, 0, '---');
    sheetColumnsEdit(width, (list, fresh) => {
      list.splice(at, 0, fresh);
      return list;
    });
  }
  SHEET.picked = new Set();
  drawSheet();
  sheetCommit(200);
  if (axis === 'row') sheetGrow([at]);
  else {
    const after = sheetSpan();
    if (before && after && after.cols.length === before.cols.length + 1) sheetSlide([...before.cols.slice(0, at), 0, ...before.cols.slice(at)], after.cols, before.w, after.w, { fresh: sheetLineCells('col', at) });
  }
  let spot = Array.isArray(focus) ? focus.slice() : axis === 'row' ? [at, keep[1]] : [keep[0] >= 0 ? keep[0] : 0, at];
  if (axis === 'row' && Array.isArray(focus) && focus[0] === wanted) spot = [at, focus[1]];
  if (axis === 'row' && sheetHidden(at, spot[1]) && spot[1] === sheetGroup() && width > 1) spot[1] += spot[1] + 1 < width ? 1 : -1;
  if (focus !== false) sheetFocus(spot[0], spot[1], true);
}

function sheetDrop(axis, box) {
  readSheet();
  const rows = SHEET.grid.rows;
  const width = rows[0].length;
  const from = axis === 'row' ? box.top : box.left;
  const count = axis === 'row' ? box.bottom - box.top + 1 : box.right - box.left + 1;
  if (axis === 'row' ? rows.length - count < 2 : width - count < 1) return;
  sheetMark();
  const gone = axis === 'row' ? sheetRowsOut(from, count) : sheetColsOut(from, count);
  const before = axis === 'col' && gone ? sheetSpan() : null;
  sheetHeal(axis, from, count);
  const order = [...Array(axis === 'row' ? rows.length : width).keys()];
  order.splice(from, count);
  sheetRecolour(axis, order);
  if (axis === 'row') rows.splice(from, count);
  else {
    rows.forEach((row) => row.splice(from, count));
    if (SHEET.grid.sep) SHEET.grid.sep.splice(from, count);
    sheetColumnsEdit(width, (list) => {
      list.splice(from, count);
      return list;
    });
  }
  SHEET.picked = new Set();
  drawSheet();
  sheetCommit(200);
  if (axis === 'row') sheetShrink(gone, from);
  else if (before) {
    const after = sheetSpan();
    if (after && after.cols.length === before.cols.length - count) {
      const placed = sheetColsIn(gone, from);
      sheetSlide(before.cols, [...after.cols.slice(0, from), ...Array(count).fill(0), ...after.cols.slice(from)], before.w, after.w, { gone: placed });
    }
  }
  sheetFocus(axis === 'row' ? Math.min(from, SHEET.grid.rows.length - 1) : box.top, axis === 'row' ? box.left : Math.min(from, SHEET.grid.rows[0].length - 1));
}

function changeShape(kind) {
  readSheet();
  const rows = SHEET.grid.rows;
  const box = bounds() || { top: rows.length - 1, bottom: rows.length - 1, left: 0, right: 0 };
  const label = box.left === box.right && box.left === sheetGroup() && box.top === box.bottom;
  const held = label ? cellAt(box.top, box.left) : null;
  const under = held ? box.top + held.rowSpan : box.bottom + 1;
  if (kind === 'rowAbove') sheetInsert('row', box.top === 0 && (headOn() || SHEET.mode === 'below') ? 1 : box.top, [box.top === 0 && (headOn() || SHEET.mode === 'below') ? 1 : box.top, box.left], label ? null : box.top);
  else if (kind === 'rowBelow') sheetInsert('row', under, [under, box.left], label ? null : box.bottom);
  else if (kind === 'colLeft') sheetInsert('col', box.left, [box.top, box.left]);
  else if (kind === 'colRight') sheetInsert('col', box.right + 1, [box.top, box.right + 1]);
  else if (kind === 'delRows') sheetDrop('row', box);
  else if (kind === 'delCols') sheetDrop('col', box);
}

const CELL_CHIP = '\ufffc';

function chipWords(chip) {
  return chip.classList.contains('math') ? chip.dataset.src.replace(/^\$+|\$+$/g, '') : chip.textContent;
}

function cellWords(range, word = () => CELL_CHIP) {
  const part = range.cloneContents();
  part.querySelectorAll('.chip').forEach((node) => node.replaceWith(word(node)));
  return part.textContent;
}

function cellReach(td, node = td, offset = td.childNodes.length) {
  const range = document.createRange();
  range.selectNodeContents(td);
  range.setEnd(node, offset);
  return cellWords(range);
}

function cellPieces(td) {
  const out = [];
  const walk = (node) => node.childNodes.forEach((child) => {
    if (child.nodeType === 3 || (child.nodeType === 1 && child.classList.contains('chip'))) out.push(child);
    else walk(child);
  });
  walk(td);
  return out;
}

function cellPoint(td, offset) {
  let left = offset;
  for (const node of cellPieces(td)) {
    if (node.nodeType === 3 && left <= node.length) return [node, left];
    if (node.nodeType === 1 && !left) return [node.parentNode, [...node.parentNode.childNodes].indexOf(node)];
    left -= node.nodeType === 3 ? node.length : 1;
  }
  return [td, td.childNodes.length];
}

function cellRange(td, from, to) {
  const range = document.createRange();
  range.setStart(...cellPoint(td, from));
  range.setEnd(...cellPoint(td, to));
  return range;
}

function cellCaret(td, offset) {
  const box = cellRange(td, Math.max(0, offset - 1), Math.max(1, offset)).getBoundingClientRect();
  if (box.height) return { left: offset ? box.right : box.left, right: offset ? box.right : box.left, top: box.top, bottom: box.bottom };
  const cell = td.getBoundingClientRect();
  return { left: cell.left + 8, right: cell.left + 8, top: cell.top, bottom: cell.bottom };
}

function caretOffset(td) {
  const chosen = window.getSelection();
  return chosen.rangeCount && td.contains(chosen.focusNode) ? cellReach(td, chosen.focusNode, chosen.focusOffset).length : null;
}

function caretPlace(td, offset, whole = false) {
  td.focus({ preventScroll: true });
  const range = document.createRange();
  range.selectNodeContents(td);
  if (!whole) range.collapse(false);
  if (!whole && offset !== null && offset !== undefined) {
    range.setStart(...cellPoint(td, offset));
    range.collapse(true);
  }
  const chosen = window.getSelection();
  chosen.removeAllRanges();
  chosen.addRange(range);
}

function sheetHere() {
  return Boolean(SHEET.root && SHEET.mode !== 'below' && SHEET.active && SHEET.active.isConnected && FLOW.editor && !FLOW.editor.view.hasFocus());
}

function sheetSpot() {
  const td = SHEET.active;
  const at = { uid: SHEET.range.uid, r: Number(td.dataset.r), c: Number(td.dataset.c) };
  const chosen = window.getSelection();
  if (!SHEET.picked.size && chosen.rangeCount && td.contains(chosen.anchorNode) && td.contains(chosen.focusNode)) {
    const range = chosen.getRangeAt(0);
    return { ...at, from: cellReach(td, range.startContainer, range.startOffset).length, to: cellReach(td, range.endContainer, range.endOffset).length };
  }
  const kept = SHEET.spot;
  if (kept && kept.uid === at.uid && kept.r === at.r && kept.c === at.c) return kept;
  const end = cellReach(td).length;
  return { ...at, from: end, to: end };
}

function sheetAnchor(spot) {
  return {
    caret: true,
    getBoundingClientRect: () => {
      const td = SHEET.root && cellAt(spot.r, spot.c);
      return td ? cellCaret(td, spot.from) : new DOMRect();
    },
  };
}

function sheetBack() {
  const spot = sheetSpot();
  caretPlace(SHEET.active, spot.to);
}

function sheetEdit(spot, change) {
  const td = SHEET.root && SHEET.range.uid === spot.uid ? cellAt(spot.r, spot.c) : null;
  if (!td) return;
  sheetFlush();
  sheetMark();
  const at = change(td);
  td.normalize();
  if (SHEET.picked.size) {
    SHEET.picked = new Set();
    paintPicked();
  }
  SHEET.geo = null;
  sheetCommit(250);
  caretPlace(td, at);
}

function sheetPut(spot, nodes) {
  sheetEdit(spot, (td) => {
    const range = cellRange(td, spot.from, spot.to);
    range.deleteContents();
    const before = cellReach(td).length;
    nodes.reverse().forEach((node) => range.insertNode(node));
    return spot.from + cellReach(td).length - before;
  });
}

function sheetType(text) {
  const spot = sheetSpot();
  sheetPut(spot, [document.createTextNode(text)]);
}

function sheetCite(src, label) {
  const spot = sheetSpot();
  const before = cellReach(SHEET.active)[spot.from - 1];
  sheetPut(spot, [...(before && !/[\s([]/.test(before) ? [document.createTextNode(' ')] : []), sheetChip('cite', src, label)]);
}

function sheetLink(link = null) {
  const td = SHEET.active;
  const spot = sheetSpot();
  const point = cellPoint(td, spot.from)[0];
  const node = link || (point.nodeType === 1 ? point : point.parentNode).closest('.sheet-table .rlink');
  return {
    now: node ? node.dataset.url : '',
    put: (url) => sheetEdit(spot, () => {
      if (node) {
        node.dataset.url = url;
        return spot.to;
      }
      const range = cellRange(td, spot.from, spot.to);
      const fresh = h('span', { class: 'rlink', 'data-url': url });
      if (range.collapsed) fresh.textContent = url;
      else fresh.append(range.extractContents());
      fresh.querySelectorAll('.rlink').forEach((inner) => inner.replaceWith(...inner.childNodes));
      const before = cellReach(td).length;
      range.insertNode(fresh);
      return spot.from + cellReach(td).length - before;
    }),
    drop: () => sheetEdit(spot, () => {
      node.replaceWith(...node.childNodes);
      return spot.to;
    }),
  };
}

function sheetMarks([r, c] = targets()[0]) {
  return attrList(cellTokens(String(SHEET.grid.rows[r][c] || '')).tokens.join(' '));
}

function sheetChip(kind, src, label) {
  const node = chip(kind, src, label);
  node.classList.add('fchip');
  return node;
}

function sheetMath(node = null) {
  const td = node ? node.closest('td[data-r]') : SHEET.active;
  if (!td || SHEET.mode === 'below') return;
  if (node && FLOW.pop && FLOW.popAnchor === node) {
    FLOW.pop.querySelector('math-field, .fpop-input').focus();
    return;
  }
  let spot = node ? null : sheetSpot();
  if (node) {
    const from = cellReach(td, node.parentNode, [...node.parentNode.childNodes].indexOf(node)).length;
    spot = { uid: SHEET.range.uid, r: Number(td.dataset.r), c: Number(td.dataset.c), from, to: from + 1 };
  }
  const drop = () => sheetPut(spot, []);
  flowInputPop(node || sheetAnchor(spot), {
    value: cellWords(cellRange(td, spot.from, spot.to), chipWords),
    placeholder: 'x^2 + sqrt(y)/2',
    keep: !node,
    math: true,
    preview: (text) => (text.trim() ? mathHtml(text) : ''),
    onDone: (text) => {
      if (text.trim()) sheetPut(spot, [sheetChip('math', `$${text.trim()}$`, text.trim())]);
      else if (node) drop();
      else sheetBack();
    },
    onRemove: node ? drop : null,
  });
}

function sheetTyped(td) {
  const chosen = window.getSelection();
  if (SHEET.mode === 'below' || !chosen.isCollapsed || !td.contains(chosen.focusNode)) return;
  const text = cellReach(td, chosen.focusNode, chosen.focusOffset);
  const tex = mathTyped(text);
  if (!tex || tex.includes(CELL_CHIP)) return;
  sheetPut({ uid: SHEET.range.uid, r: Number(td.dataset.r), c: Number(td.dataset.c), from: text.length - tex.length - 2, to: text.length }, [sheetChip('math', `$${tex}$`, tex)]);
}

function sheetChipBy(td, back) {
  const chosen = window.getSelection();
  if (!chosen.rangeCount || !chosen.isCollapsed || !td.contains(chosen.focusNode)) return null;
  const at = cellReach(td, chosen.focusNode, chosen.focusOffset).length;
  const from = back ? at - 1 : at;
  return cellReach(td)[from] === CELL_CHIP ? { uid: SHEET.range.uid, r: Number(td.dataset.r), c: Number(td.dataset.c), from, to: from + 1 } : null;
}

function sheetFocus(r, c, whole = false) {
  if (!SHEET.root) return;
  const td = sheetCellNear(r, c);
  if (!td) return;
  if (SHEET.touch && sheetMenuOpen() && !SHEET.root.contains(document.activeElement)) {
    SHEET.active = td;
    paintPicked();
  } else caretPlace(td, null, whole);
}

function moveTo(r, c) {
  const rows = SHEET.grid.rows;
  if (r >= rows.length) {
    sheetInsert('row', rows.length, [rows.length, Math.max(0, c)]);
    return;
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

function sheetCsv(text, delim = ',') {
  const rows = [];
  const source = String(text).replace(/\r\n?/g, '\n').replace(/\n$/, '');
  let row = [];
  let cell = '';
  let quoted = false;
  let opened = -1;
  let plain = false;
  for (let i = 0; i < source.length || quoted; i += 1) {
    if (i >= source.length) {
      i = opened;
      cell = '"';
      quoted = false;
      plain = true;
      continue;
    }
    const char = source[i];
    if (quoted) {
      if (char !== '"') cell += char;
      else if (source[i + 1] === '"') {
        cell += '"';
        i += 1;
      } else quoted = false;
    } else if (char === '"' && !plain && !cell.trim()) {
      quoted = true;
      opened = i;
      cell = '';
    } else if (char === delim) {
      row.push(cell);
      cell = '';
    } else if (char === '\n') {
      row.push(cell);
      rows.push(row);
      row = [];
      cell = '';
    } else cell += char;
  }
  row.push(cell);
  rows.push(row);
  return rows;
}

function sheetCsvLike(text) {
  if (text.includes('\t') || !text.trim().includes('\n')) return false;
  const rows = sheetCsv(text.trim(), sheetDelim(text.trim()));
  return rows.length >= 2 && rows[0].length >= 2 && rows.every((row) => row.length === rows[0].length);
}

function sheetPicks() {
  readSheet();
  const box = bounds();
  const across = [...Array(box.right - box.left + 1).keys()].map((step) => box.left + step);
  return SHEET.grid.rows.slice(box.top, box.bottom + 1).map((row, step) => across.map((c) => (mergeMark(box.top + step, c) ? '' : cellBare(String(row[c])))));
}

function cellHtml(part) {
  const box = h('td', {}, part);
  box.querySelectorAll('.chip').forEach((node) => {
    node.textContent = chipWords(node);
  });
  return box;
}

function sheetCopy(event) {
  const target = event.target instanceof Element ? event.target : document.body;
  const data = event.clipboardData;
  if (!SHEET.root || !data || event.defaultPrevented || (target !== document.body && !SHEET.root.contains(target)) || target.closest('input, textarea')) return;
  const td = target.closest('td[data-r]');
  const chosen = window.getSelection();
  if (SHEET.picked.size) {
    const rows = sheetPicks();
    const cells = rows.map((row) => row.map((text) => {
      const { text: words, fill } = splitFill(text);
      const box = sheetPower(words) ? h('td', { text: sheetPower(words) }) : cellHtml(inlineNodes(words));
      if (fill) box.style.backgroundColor = fill;
      box.dataset.md = cellPipes(text, true);
      return box;
    }));
    data.setData('text/plain', cells.map((row) => row.map((box) => box.textContent).join('\t')).join('\n'));
    data.setData('text/html', h('table', {}, ...cells.map((row) => h('tr', {}, ...row))).outerHTML);
    data.setData(CELL_MIME, JSON.stringify(rows));
    if (event.type === 'cut') sheetClear();
  } else if (td && !chosen.isCollapsed && cellWords(chosen.getRangeAt(0)).includes(CELL_CHIP)) {
    const range = chosen.getRangeAt(0);
    data.setData('text/plain', cellWords(range, chipWords));
    data.setData('text/html', cellHtml(range.cloneContents()).innerHTML);
    if (event.type === 'cut') document.execCommand('delete');
  } else return;
  event.preventDefault();
  event.stopPropagation();
}

function sheetPaste(event) {
  const target = event.target instanceof Element ? event.target : document.body;
  if (!SHEET.root || event.defaultPrevented || (target !== document.body && !SHEET.root.contains(target)) || target.closest('input, textarea')) return;
  const box = SHEET.picked.size ? bounds() : null;
  const td = box ? sheetCellNear(box.top, box.left) : target.closest('td[data-r]');
  if (!td) return;
  event.preventDefault();
  event.stopPropagation();
  const data = event.clipboardData || window.clipboardData;
  const text = data.getData('text/plain');
  const cells = SHEET.mode === 'below' ? '' : data.getData(CELL_MIME);
  const html = SHEET.mode === 'below' || cells ? null : new DOMParser().parseFromString(data.getData('text/html'), 'text/html').body;
  const csv = sheetCsvLike(text);
  if (cells) pasteCells(td, JSON.parse(cells).map((row) => row.map((cell) => cellPipes(cell))));
  else if (html && html.querySelector('.chip[data-src]') && !html.querySelector('table')) sheetPut(sheetSpot(), cellPieces(html).map((node) => (node.nodeType === 3 ? document.createTextNode(node.nodeValue.replace(/\s+/g, ' ')) : cellNodes(node.dataset.src || '').firstChild)).filter(Boolean));
  else if (csv || /[\t\n]/.test(text.trim())) pasteGrid(td, text, csv);
  else document.execCommand('insertText', false, text.replace(/\s+/g, ' '));
}

function pasteGrid(td, text, csv = false) {
  const lines = csv ? sheetCsv(text.trim(), sheetDelim(text.trim())) : text.replace(/\r/g, '').replace(/\n$/, '').split('\n').map((line) => line.split('\t'));
  pasteCells(td, lines.map((cells) => cells.map((value) => cellPlain(escapeText(value.trim()).replace(/\|/g, '\\|')))));
}

function pasteCells(td, lines) {
  readSheet();
  sheetMark();
  const before = sheetSpan();
  const r0 = Number(td.dataset.r);
  const c0 = Number(td.dataset.c);
  const rows = SHEET.grid.rows;
  const wide = rows[0].length;
  let end = sheetTotal() && r0 < rows.length - 1 ? rows.length - 1 : Infinity;
  const fresh = [];
  let reach = [r0, c0];
  lines.forEach((cells, i) => {
    const r = r0 + i;
    if (r >= end) {
      rows.splice(end, 0, Array(rows[0].length).fill(''));
      fresh.push(end);
      end += 1;
    }
    while (rows.length <= r) {
      fresh.push(rows.length);
      rows.push(Array(rows[0].length).fill(''));
    }
    cells.forEach((value, j) => {
      const c = c0 + j;
      if (c >= rows[0].length) {
        rows.forEach((row) => row.push(''));
        if (SHEET.grid.sep) SHEET.grid.sep.push('---');
      }
      if (lines.length === 1) sheetSay(r, c, value);
      else rows[r][c] = value;
      reach = [Math.max(reach[0], r), Math.max(reach[1], c)];
    });
  });
  if (rows[0].length > wide) sheetColumnsEdit(wide, (list, add) => [...list, ...Array(rows[0].length - wide).fill(add)]);
  SHEET.anchor = [r0, c0];
  SHEET.picked = new Set();
  drawSheet();
  sheetCommit(250);
  const grown = new Set(fresh);
  const added = [...SHEET.root.querySelectorAll('.sheet-scroll > .sheet-table td[data-r]')].filter((cell) => Number(cell.dataset.c) >= wide && !grown.has(Number(cell.dataset.r)));
  const after = before && rows[0].length > wide ? sheetSpan() : null;
  if (after && after.cols.length === rows[0].length) sheetSlide([...before.cols, ...Array(rows[0].length - wide).fill(0)], after.cols, before.w, after.w, { fresh: added });
  sheetInk([...SHEET.root.querySelectorAll('.sheet-scroll > .sheet-table td[data-r]')].filter((cell) => {
    const r = Number(cell.dataset.r);
    const c = Number(cell.dataset.c);
    return r >= r0 && r <= reach[0] && c >= c0 && c < wide && !grown.has(r);
  }), [r0, c0]);
  sheetGrow(fresh);
  if (reach[0] > r0 || reach[1] > c0) pickRect([r0, c0], reach);
}

function sheetClear() {
  readSheet();
  const list = targets();
  if (!list.length) return;
  sheetMark();
  list.forEach(([row, col]) => {
    if (!sheetHidden(row, col)) sheetSay(row, col, joinFill('', splitFill(SHEET.grid.rows[row][col]).fill));
  });
  drawSheet();
  sheetCommit(250);
}

function sheetSortable() {
  if (!SHEET.grid) return false;
  const { rows } = SHEET.grid;
  const first = sheetBodyStart();
  const last = rows.length - (sheetTotal() ? 1 : 0);
  if (last - first < 2) return false;
  for (let r = first; r < last; r += 1) if (rows[r].some((cell) => MERGE_MARKS.has(String(cell).trim()))) return false;
  return last >= rows.length || !rows[last].some((cell) => String(cell).trim() === '^^');
}

function sheetSort(c, down) {
  readSheet();
  if (!sheetSortable()) {
    toast('Unmerge cells to sort');
    return;
  }
  const group = sheetGroup();
  const { rows } = SHEET.grid;
  const first = sheetBodyStart();
  const last = rows.length - (sheetTotal() ? 1 : 0);
  const owners = group < 0 || group === c ? null : sheetOwners(rows, group);
  let part = 0;
  const body = rows.slice(first, last).map((row, i) => {
    if (owners && !owners.has(first + i) && plainCell(row[group])) part += 1;
    return { row, i: first + i, part };
  });
  const collator = new Intl.Collator(undefined, { numeric: true, sensitivity: 'base' });
  const value = (text) => {
    const n = sheetNumber(text);
    const plain = plainCell(text);
    return n === null ? { blank: !plain, s: plain } : { blank: false, n };
  };
  body.sort((a, b) => {
    if (a.part !== b.part) return a.part - b.part;
    const x = value(a.row[c]);
    const y = value(b.row[c]);
    if (x.blank !== y.blank) return x.blank ? 1 : -1;
    let out = 0;
    if ('n' in x && 'n' in y) out = x.n - y.n;
    else if ('n' in x || 'n' in y) out = 'n' in x ? -1 : 1;
    else out = collator.compare(x.s || '', y.s || '');
    return (down ? -out : out) || a.i - b.i;
  });
  if (body.every((item, k) => item.i === first + k)) return;
  sheetMark();
  SHEET.geo = null;
  const geo = sheetGeo();
  const before = geo ? geo.rows.map((line) => ({ ...line })) : null;
  rows.splice(first, body.length, ...body.map((item) => item.row));
  const order = [...Array(rows.length).keys()];
  body.forEach((item, k) => {
    order[first + k] = item.i;
  });
  sheetRecolour('row', order);
  drawSheet();
  sheetCommit(200);
  if (group < 0) sheetFlyRows(before, order, first, last);
  pickLine('col', c, c);
}

function cellBack(td, key) {
  return key === 'ArrowUp' || (key !== 'ArrowDown' && (key === 'ArrowLeft') !== (getComputedStyle(td).direction === 'rtl'));
}

function cellEdge(td, key) {
  const chosen = window.getSelection();
  if (!chosen.rangeCount || !chosen.isCollapsed || !td.contains(chosen.anchorNode)) return false;
  const range = chosen.getRangeAt(0);
  const rest = document.createRange();
  rest.selectNodeContents(td);
  if (cellBack(td, key)) rest.setEnd(range.startContainer, range.startOffset);
  else rest.setStart(range.endContainer, range.endOffset);
  if (!rest.toString().trim()) return true;
  if (key === 'ArrowLeft' || key === 'ArrowRight') return false;
  const caret = range.getClientRects()[0] || cellCaret(td, caretOffset(td));
  const mid = (caret.top + caret.bottom) / 2;
  const boxes = cellPieces(td).flatMap((node) => {
    if (node.nodeType === 1) return [node.getBoundingClientRect()];
    const line = document.createRange();
    line.selectNodeContents(node);
    return [...line.getClientRects()];
  });
  return !boxes.some((box) => box.height && (key === 'ArrowUp' ? box.bottom <= mid : box.top >= mid));
}

function sheetAtEdge(td, key) {
  const chosen = window.getSelection();
  const text = td.textContent.trim();
  if (!text) return true;
  if (chosen.rangeCount && !chosen.isCollapsed && chosen.toString().trim() === text) return true;
  return cellEdge(td, key);
}

function sheetExtend(td, key) {
  const rows = SHEET.grid.rows;
  const here = [Number(td.dataset.r), Number(td.dataset.c)];
  const anchor = SHEET.picked.size && SHEET.anchor ? SHEET.anchor : here;
  const reach = (SHEET.picked.size && SHEET.reach ? SHEET.reach : here).slice();
  if (key === 'ArrowUp') reach[0] = Math.max(0, reach[0] - 1);
  if (key === 'ArrowDown') reach[0] = Math.min(rows.length - 1, reach[0] + 1);
  if (key === 'ArrowLeft') reach[1] = Math.max(0, reach[1] - 1);
  if (key === 'ArrowRight') reach[1] = Math.min(rows[0].length - 1, reach[1] + 1);
  SHEET.anchor = anchor;
  const chosen = window.getSelection();
  if (chosen.rangeCount && !chosen.isCollapsed) chosen.collapseToEnd();
  pickRect(anchor, reach);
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
  const key = event.key.toLowerCase();
  if (sheetMenuKey(event)) return;
  SHEET.root.classList.remove('menued');
  if (mod && !event.altKey && (key === 'z' || key === 'y')) {
    event.preventDefault();
    event.stopPropagation();
    const back = key === 'z' && !event.shiftKey;
    const fresh = back && !SHEET.undo.length && !SHEET.redo.length;
    if (!sheetUndo(back) && fresh && FLOW.on) FLOW.editor.chain().focus().undo().run();
  } else if (event.key === 'Tab') {
    event.preventDefault();
    const next = c + (td.colSpan || 1);
    if (event.shiftKey) moveTo(c > 0 ? r : r - 1, c > 0 ? c - 1 : width - 1);
    else if (next >= width && r + (td.rowSpan || 1) >= SHEET.grid.rows.length) sheetInsert('row', SHEET.grid.rows.length, [SHEET.grid.rows.length, 0]);
    else moveTo(next < width ? r : r + 1, next < width ? next : 0);
  } else if (event.key === 'Enter') {
    event.preventDefault();
    moveTo(event.shiftKey ? r - 1 : r + (td.rowSpan || 1), c);
  } else if (event.key === 'Escape') {
    event.preventDefault();
    if (SHEET.picked.size) {
      event.stopPropagation();
      SHEET.picked = new Set();
      paintPicked();
    } else deselect();
  } else if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(event.key) && event.shiftKey && event.altKey && !mod) {
    event.preventDefault();
    const axis = event.key === 'ArrowUp' || event.key === 'ArrowDown' ? 'row' : 'col';
    const span = pickedAxis() === axis ? lineSpan(axis) : null;
    const at = span ? span.from : axis === 'row' ? r : c;
    sheetMoveLine(axis, at, at + (event.key === 'ArrowUp' || event.key === 'ArrowLeft' ? -1 : 1));
  } else if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(event.key) && event.shiftKey && !mod && !event.altKey) {
    if (!SHEET.picked.size && !sheetAtEdge(td, event.key)) return;
    event.preventDefault();
    sheetExtend(td, event.key);
  } else if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(event.key) && !mod && !event.shiftKey && !event.altKey) {
    const back = cellBack(td, event.key);
    const beside = event.key === 'ArrowLeft' || event.key === 'ArrowRight' ? sheetChipBy(td, back) : null;
    if (beside) {
      event.preventDefault();
      caretPlace(td, back ? beside.from : beside.to);
      return;
    }
    if (!cellEdge(td, event.key)) return;
    event.preventDefault();
    const cells = [...SHEET.root.querySelectorAll('.sheet-scroll > .sheet-table td[data-r]')];
    const index = cells.indexOf(td);
    let next = null;
    if (event.key === 'ArrowDown') next = r + (td.rowSpan || 1) < SHEET.grid.rows.length ? cellAt(r + (td.rowSpan || 1), c) : null;
    else if (event.key === 'ArrowUp') next = r > 0 ? cellAt(r - 1, c) : null;
    else next = cells[index + (event.key === 'ArrowRight' ? 1 : -1)] || null;
    if (SHEET.picked.size) {
      SHEET.picked = new Set();
      paintPicked();
    }
    if (next) caretInCell(next, cellBack(next, event.key));
    else leaveSheet(event.key === 'ArrowDown' || event.key === 'ArrowRight' ? 1 : -1);
  } else if (mod && !event.shiftKey && !event.altKey && key === 'a') {
    event.preventDefault();
    getSelection().selectAllChildren(td);
  } else if (mod && !event.shiftKey && !event.altKey && key === 'm') {
    event.preventDefault();
    event.stopPropagation();
    sheetMath();
  } else if (SHEET.picked.size && mod && ['b', 'i', 'u'].includes(key)) {
    event.preventDefault();
    restyle({ flag: { b: 'bold', i: 'italic', u: 'underline' }[key] });
  } else if (mod && event.shiftKey && (event.code === 'Minus' || event.key === '-' || event.key === '_')) {
    event.preventDefault();
    changeShape(pickedAxis() === 'col' ? 'delCols' : 'delRows');
  } else if (SHEET.picked.size && (event.key === 'Delete' || event.key === 'Backspace')) {
    event.preventDefault();
    if (typeof openMenu !== 'undefined' && openMenu && typeof closeMenu === 'function') closeMenu();
    sheetClear();
    sheetUnpick(td);
  } else if (SHEET.picked.size && !mod && !event.altKey && event.key.length === 1) sheetUnpick(td);
}

function sheetMoveLine(axis, from, to) {
  if (!SHEET.root || SHEET.drag) return false;
  readSheet();
  const rows = SHEET.grid.rows;
  const count = axis === 'row' ? rows.length : rows[0].length;
  const last = count - 1 - (axis === 'row' && sheetTotal() ? 1 : 0);
  if (to < sheetFixed(axis) || to > last || !sheetMovable(axis, from) || !sheetMovable(axis, to) || !sheetSlotOk(axis, from, to)) {
    const handle = SHEET.root.querySelector(axis === 'row' ? `.row-handle[data-r="${from}"]` : `.col-handle[data-c="${from}"]`);
    if (handle && handle.animate && sheetFeel().ms) handle.animate([{ translate: '0 0' }, { translate: axis === 'row' ? `0 ${to < from ? -3 : 3}px` : `${to < from ? -3 : 3}px 0` }, { translate: '0 0' }], { duration: 220, easing: 'ease-out' });
    return false;
  }
  sheetMark();
  const order = [...Array(count).keys()];
  order.splice(from, 1);
  order.splice(to, 0, from);
  if (axis === 'row') SHEET.grid.rows = order.map((old) => rows[old]);
  else {
    SHEET.grid.rows = rows.map((cells) => order.map((old) => cells[old]));
    if (SHEET.grid.sep && SHEET.grid.sep.length === count) SHEET.grid.sep = order.map((old) => SHEET.grid.sep[old]);
    sheetColumnsEdit(count, (list) => order.map((old) => list[old]));
  }
  sheetRecolour(axis, order);
  const active = SHEET.active && SHEET.active.isConnected ? [Number(SHEET.active.dataset.r), Number(SHEET.active.dataset.c)] : null;
  SHEET.picked = new Set();
  drawSheet();
  sheetCommit(200);
  pickLine(axis, to, to, true);
  const td = active ? cellAt(axis === 'row' ? to : active[0], axis === 'row' ? active[1] : to) : null;
  if (td) caretPlace(td, null);
  const cells = sheetLineCells(axis, to);
  if (sheetFeel().ms) cells.forEach((cell) => cell.animate && cell.animate([{ backgroundColor: 'color-mix(in srgb, var(--sheet-accent) 22%, transparent)' }, { backgroundColor: 'transparent' }], { duration: 520, easing: 'ease-out' }));
  return true;
}

function sheetLooseKeys(event) {
  if (!SHEET.root || !SHEET.picked.size || event.defaultPrevented) return;
  const target = event.target instanceof Element ? event.target : null;
  if (target && target.closest('.sheet-table td[data-r]')) return;
  if (target && target.closest('input, textarea, select, [contenteditable="true"]:not(.sheet-table *)')) return;
  const menu = typeof openMenu !== 'undefined' && openMenu;
  if (menu && !SHEET.root.classList.contains('menued')) return;
  const mod = event.ctrlKey || event.metaKey;
  if ((event.key === 'Delete' || event.key === 'Backspace') && !mod && !event.altKey) {
    event.preventDefault();
    event.stopPropagation();
    if (menu && typeof closeMenu === 'function') closeMenu();
    sheetClear();
  } else if (mod && !event.altKey && ['z', 'y'].includes(event.key.toLowerCase())) {
    event.preventDefault();
    event.stopPropagation();
    sheetUndo(event.key.toLowerCase() === 'z' && !event.shiftKey);
  }
}

function sheetUnpick(td) {
  SHEET.picked = new Set();
  const cell = SHEET.active && SHEET.active.isConnected ? SHEET.active : td;
  const chosen = window.getSelection();
  if (cell && (!chosen.rangeCount || !chosen.isCollapsed || !cell.contains(chosen.anchorNode))) caretPlace(cell, null);
  paintPicked();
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
    const file = mode !== 'below' && document.documentElement.classList.contains('phone-grid') ? [{ value: 'file', label: 'From a file', rule: true }] : [];
    showMenu(more, [...hidden.map((item, index) => ({ value: index, label: item.dataset.fold })), ...file], '', (index) => (index === 'file' ? tableFill(S.panel.range) : hidden[index].foldAct(more)));
  }, 'sheet-more folded');
  const clear = () => mode !== 'below' && !SHEET.root.classList.contains('bar-below');
  const insertMenu = (anchor) => sheetMenu(anchor, sheetInsertItems, changeShape, clear());
  const deleteMenu = (anchor) => sheetMenu(anchor, sheetDeleteItems, changeShape, clear());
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
        sheetMark();
        rowSet(S.panel.model, 'colors', '');
        drawSheet();
        sheetCommit(200);
      } else if (value === 'col' || value === 'row') paintLine(value, anchor);
      else if (value === 'cell') swatchMenu(anchor, [...HIGHLIGHTS, ...TEXT_COLORS], (pick) => restyle({ key: 'fill', value: pick }), 'None');
      else {
        const key = value === 'head' ? 'head-color' : 'bands';
        swatchMenu(anchor, value === 'head' ? TEXT_COLORS : HIGHLIGHTS, (pick) => {
          sheetMark();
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
  const gridMenu = (anchor) => sheetMenu(anchor, () => [
    ...sheetInsertItems(),
    { value: 'merge', label: 'Merge cells', rule: true, disabled: !canMerge() },
    { value: 'unmerge', label: 'Unmerge cells', disabled: !canUnmerge() },
    ...sheetDeleteItems().map((item, index) => (index ? item : { ...item, rule: true })),
  ], (value) => {
    if (value === 'merge') mergeCells();
    else if (value === 'unmerge') unmergeCells();
    else changeShape(value);
  }, clear());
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
    fold(mark(tool('<s>S</s>', 'Strikethrough', () => restyle({ flag: 'strike' })), 'flag', 'strike'), 'Strikethrough', () => restyle({ flag: 'strike' })),
    sep(),
    tool(icon('equation', 17), 'Equation (Ctrl+M)', () => sheetMath()),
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

const SHEET_NUMBER = /^[-+−]?\p{Nd}[\p{Nd},]*(?:\.\p{Nd}+)?(?:[eE][-+]?\p{Nd}+)?%?$|^[-+−]?\.\p{Nd}+$/u;

const SHEET_POWER = /^\$([-+−]?\d+(?:\.\d+)?)\s*\\times\s*10\^(?:\{([-−]?\d+)\}|(\d))\$$/;

function sheetPower(text) {
  const found = String(text || '').trim().match(SHEET_POWER);
  return found ? `${found[1]}e${found[2] || found[3]}`.replace(/−/g, '-') : null;
}

function sheetDigits(text) {
  return String(text || '').replace(/(?![0-9])\p{Nd}/gu, (digit) => flowNumber(digit));
}

function sheetNumber(text) {
  const power = sheetPower(splitFill(cellTokens(String(text || '')).inner).text);
  if (power) return parseFloat(power);
  const plain = plainCell(text);
  if (!SHEET_NUMBER.test(plain)) return null;
  return parseFloat(sheetDigits(plain).replace(/,(?=\d{3}(?:\D|$))/g, '').replace(',', '.').replace('−', '-'));
}

const SHEET_FLOAT = /^[-+]?\d+(?:\.\d+)?(?:e[-+]?\d{1,15})?$/i;

const SHEET_PLACES = 30;

const SHEET_WRITTEN = 28;

function sheetPlaces(model, key, head) {
  const words = head.map((cell) => splitFill(cell).text.trim().toLowerCase());
  const made = { all: null, cols: new Map(), rest: [] };
  sheetDigits(rowGet(model, key)).split(',').map((part) => part.trim()).filter(Boolean).forEach((part) => {
    const cut = part.lastIndexOf('=');
    const name = part.slice(0, Math.max(0, cut)).trim().toLowerCase();
    const digits = part.slice(cut + 1).trim();
    const at = words.includes(name) ? words.indexOf(name) : Number((name.match(/^#(\d+)$/) || [])[1] || 0) - 1;
    if (/^\d+$/.test(part)) made.all = Math.min(SHEET_PLACES, Number(part));
    else if (at >= 0 && at < words.length && /^\d+$/.test(digits)) made.cols.set(at, Math.min(SHEET_PLACES, Number(digits)));
    else made.rest.push(part);
  });
  return made;
}

function sheetParts(raw) {
  const [front, power = '0'] = raw.toLowerCase().split('e');
  const [, sign, whole, part = ''] = front.match(/^([-+]?)(\d+)(?:\.(\d+))?$/);
  return { sign, whole, part, shift: Number(power) };
}

function sheetFront(whole, part, digits) {
  const kept = BigInt(whole + part.slice(0, digits).padEnd(digits, '0')) + (Number(part[digits] || 0) >= 5 ? 1n : 0n);
  const text = String(kept).padStart(digits + 1, '0');
  const cut = text.length - digits;
  return digits ? `${text.slice(0, cut)}.${text.slice(cut)}` : text;
}

function sheetWritten(whole, part, shift) {
  if (shift >= 0) {
    const all = part.padEnd(shift, '0');
    return [whole + all.slice(0, shift), all.slice(shift)];
  }
  const all = whole.padStart(1 - shift, '0');
  return [all.slice(0, shift), all.slice(shift) + part];
}

function sheetSci(raw, kept) {
  let { sign, whole, part, shift } = sheetParts(raw);
  const figures = `${whole}${part}`.replace(/^0+/, '');
  if (!figures) return '0';
  if (kept || !/e/i.test(raw)) {
    shift += figures.length - part.length - 1;
    [whole, part] = [figures[0], figures.slice(1)];
  }
  let front = part ? `${whole}.${part}`.replace(/\.?0+$/, '') : whole;
  if (kept) {
    front = sheetFront(whole, part, kept - 1);
    if (front.startsWith('10')) [front, shift] = [sheetFront('1', '', kept - 1), shift + 1];
  }
  return `$${sign}${front}\\times 10^{${shift}}$`;
}

function sheetRaise(raw, digits) {
  let { sign, whole, part, shift } = sheetParts(raw);
  let front = sheetFront(whole, part, digits);
  if (!/[1-9]/.test(front)) return sheetSci(raw, digits + 1);
  if (whole.replace(/^0+/, '').length < 2 && front.startsWith('10')) [front, shift] = [sheetFront('1', '', digits), shift + 1];
  return `$${sign}${front}\\times 10^{${shift}}$`;
}

function sheetRound(raw, digits) {
  const { sign, whole, part, shift } = sheetParts(raw);
  if (/[1-9]/.test(whole + part)) {
    const size = shift + whole.length;
    if (shift && (size > SHEET_WRITTEN || size < -digits)) return sheetRaise(raw, digits);
    const front = sheetFront(...sheetWritten(whole, part, shift), digits);
    if (/[1-9]/.test(front)) return sign + front;
    if (shift) return sheetRaise(raw, digits);
  }
  return sheetFront('0', '', digits);
}

function sheetFormat() {
  if (!sheetSizable()) return null;
  const { model } = S.panel;
  const [head] = SHEET.grid.rows;
  const places = sheetPlaces(model, 'decimals', head);
  const powers = sheetPlaces(model, 'sci', head);
  const step = parseInt(rowGet(model, 'group-digits'), 10) || 0;
  const thousands = /^(yes|on|true|1)$/i.test(String(rowGet(model, 'thousands') || '').trim());
  if (places.all === null && !places.cols.size && powers.all === null && !powers.cols.size && !step && !thousands) return null;
  const group = sheetGroup();
  const body = SHEET.grid.rows.slice(headOn() ? sheetBodyStart() : 0);
  const raised = new Set(head.map((_, c) => c).filter((c) => body.some((row) => sheetPower(splitFill(row[c]).text))));
  const of = (list, c) => (list.cols.has(c) ? list.cols.get(c) : c === group ? null : list.all);
  return (text, c) => {
    const power = sheetPower(text);
    const typed = power || text.trim().replace(/−/g, '-');
    if (!SHEET_FLOAT.test(typed)) return text;
    const digits = of(places, c);
    const tall = of(powers, c);
    if (tall === null && !power && digits !== null && raised.has(c) && /^[-+]?0+(?:\.0+)?$/.test(typed)) return '0';
    if (tall !== null) return sheetSci(typed, tall);
    if (power) return digits === null ? text : sheetRaise(typed, digits);
    let raw = digits === null ? typed : sheetRound(typed, digits);
    if (raw[0] === '$') return raw;
    if (thousands) raw = raw.replace(/^([-+]?)(\d+)/, (_, sign, whole) => sign + whole.replace(/\B(?=(\d{3})+$)/g, ','));
    if (step > 0) {
      raw = raw.replace(/\.0$/, '');
      const [whole, part = ''] = raw.split('.');
      if (part.length > 6 && !/e/i.test(part)) raw = `$${whole}.${part.match(new RegExp(`.{1,${step}}`, 'g')).join('\\,')}$`;
    }
    if (/^\s*[-−]/.test(text)) return raw.replace(/-/g, '−');
    return raw === typed ? text : raw;
  };
}

function sheetSqueeze(shown, aligns, width) {
  const model = S.panel.model;
  const host = SHEET.root.parentNode;
  const pt = parseFloat(SHEET.root.style.getPropertyValue('--pt')) || (typeof FLOW_L === 'number' ? FLOW_L : S.scale);
  const zoom = parseFloat(SHEET.root.style.getPropertyValue('--sheet-zoom')) || 1;
  const size = (rowGet(model, 'size') || '').toLowerCase();
  const wanted = String(rowGet(model, 'width') || '').trim();
  const part = /^[\d.]+%$/.test(wanted) ? parseFloat(wanted) / 100 : 1;
  const page = (S.pages && S.pages[0]) || { w: 595.28 };
  const wide = host && host.classList && host.classList.contains('fb') && host.clientWidth ? host.clientWidth / pt : page.w - 2 * marginPt();
  if (sheetWrapped() || (wanted && !/^(auto|[\d.]+%)$/i.test(wanted))) return;
  const room = (wide / zoom) * part;
  const longest = Array(width).fill(1);
  shown.forEach((row, r) => row.forEach((text, c) => {
    if (String(SHEET.grid.rows[r][c + 1] ?? '').trim() === '<<') return;
    const words = text.replace(/\]\([^)]*\)|(?:https?:\/\/|www\.)\S+|\\[A-Za-z]+|[\\*_`$^{}[\]]/g, '');
    (aligns[c] && aligns[c] !== 'left' && r ? [words] : words.split(/[\s-]+/)).forEach((word) => {
      longest[c] = Math.max(longest[c], word.length);
    });
  }));
  const letters = longest.reduce((sum, count) => sum + count, 0);
  const given = parseFloat(S.settings && S.settings['table-size']);
  const points = { small: 8.6, tiny: 7.6 }[size] || Math.min(9.5, given > 0 ? given / zoom : 9.5);
  const tight = letters * points * 0.48 + width * 11 > room;
  SHEET.root.classList.toggle('squeezed', tight);
  if (!tight) return;
  const fitted = Math.round(Math.max(4.5, Math.min(points, (room - width * 5) / (letters * 0.54))) * 10) / 10;
  SHEET.root.style.setProperty('--sheet-pt', String(fitted));
  SHEET.root.style.setProperty('--sheet-head-pt', String(fitted - 0.5));
  SHEET.root.style.setProperty('--sheet-pad-x', '2.5');
  SHEET.root.style.setProperty('--sheet-head-x', '2.5');
}

const SHEET_PLAIN = /^(?:[\p{L}\p{N}.,;%()+]| (?! ))*$/u;

function sheetFill(td, text) {
  delete td.kept;
  td.replaceChildren(cellNodes(text));
  if (!SHEET_PLAIN.test(text)) td.kept = cellMd(td);
}

function sheetBare(td) {
  if (!td || td.shown === undefined) return;
  const wide = td.offsetWidth;
  delete td.shown;
  sheetFill(td, splitFill(SHEET.grid.rows[Number(td.dataset.r)][Number(td.dataset.c)]).text);
  td.classList.add('bare');
  td.style.maxWidth = `${wide}px`;
  SHEET.geo = null;
}

function sheetBareAt(td, x, y) {
  sheetBare(td);
  setTimeout(() => {
    const chosen = window.getSelection();
    if (!td.isConnected || SHEET.picked.size || (chosen.rangeCount && td.contains(chosen.anchorNode) && chosen.anchorNode !== td)) return;
    const near = document.caretPositionFromPoint && document.caretPositionFromPoint(x, y);
    caretPlace(td, null);
    if (near && td.contains(near.offsetNode)) chosen.collapse(near.offsetNode, near.offset);
  });
}

function sheetDress(td, format) {
  if (!format || !td || td.shown !== undefined) return;
  const row = SHEET.grid.rows[Number(td.dataset.r)];
  const head = Number(td.dataset.r) < (headOn() ? sheetBodyStart() : 0);
  if (!row || head) return;
  const { text } = splitFill(row[Number(td.dataset.c)]);
  const shown = format(text, Number(td.dataset.c));
  if (shown === text) return;
  td.replaceChildren(cellNodes(shown));
  td.kept = cellMd(td);
  td.shown = shown;
  td.classList.remove('bare');
  td.style.maxWidth = '';
}

const SHEET_LOOKS = ['classic', 'grid', 'striped', 'minimal', 'ruled'];

function sheetAligns(rows, sep, head) {
  const names = { l: 'left', left: 'left', c: 'center', center: 'center', r: 'right', right: 'right' };
  let spec = SHEET.mode === 'below' ? [] : (rowGet(S.panel.model, 'align') || '').toLowerCase().replace(/,/g, ' ').split(/\s+/).filter(Boolean);
  if (spec.length === 1) spec = Array(rows[0].length).fill(spec[0]);
  if (spec.length === rows[0].length) return spec.map((item) => names[item] || '');
  const group = sheetGroup();
  return rows[0].map((_, c) => {
    const given = sep[c] || '';
    if (given.startsWith(':') && given.endsWith(':')) return 'center';
    if (given.endsWith(':')) return 'right';
    if (given.startsWith(':')) return 'left';
    if (c === group) return 'center';
    const cells = rows.slice(head ? 1 : 0).map((row) => String(row[c] || '').trim()).filter((text) => text && !MERGE_MARKS.has(text));
    return cells.length && cells.filter((text) => sheetNumber(text) !== null).length >= 0.8 * cells.length ? 'right' : '';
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
  const fixed = Boolean(sheetWidthList(width));
  let fit = { width: '', minWidth: '', margin: '' };
  if (SHEET.mode !== 'below' && !sheetWrapped()) {
    if (wanted.toLowerCase() === 'auto') fit = { width: 'auto', minWidth: '', margin: edge };
    else if (sheetLength(wanted)) fit = { width: sheetLength(wanted), minWidth: '', margin: edge };
    else if (width <= 3 && !fixed) fit = { width: 'auto', minWidth: '62%', margin: edge };
  }
  const open = SHEET.mode !== 'below' && Boolean(fit.margin);
  SHEET.root.style.setProperty('--sheet-pad-y', SHEET.mode === 'below' ? '' : String(tight ? 2.2 : 2.6));
  SHEET.root.style.setProperty('--sheet-pad-x', SHEET.mode === 'below' ? '' : String(open ? 16 : tight ? 5 : 6));
  SHEET.root.style.setProperty('--sheet-head-x', SHEET.mode === 'below' ? '' : String(open ? 16 : 5));
  Object.assign(table.style, fit, { tableLayout: fixed ? 'fixed' : '' });
}

function sheetKeep() {
  const active = document.activeElement;
  const td = SHEET.root && active && active.closest && SHEET.root.contains(active) ? active.closest('td[data-r]') : null;
  return td ? { r: Number(td.dataset.r), c: Number(td.dataset.c), at: caretOffset(td) } : null;
}

function sheetSteady() {
  const scroll = document.querySelector('#scroll');
  if (!scroll || !SHEET.root || !scroll.contains(SHEET.root)) return;
  scroll.style.overflowAnchor = 'none';
  clearTimeout(SHEET.steady);
  SHEET.steady = setTimeout(() => scroll.style.removeProperty('overflow-anchor'), 1400);
}

function drawSheet() {
  if (!SHEET.root) return;
  sheetSteady();
  const table = SHEET.root.querySelector('.sheet-scroll > .sheet-table');
  const keep = sheetKeep();
  const was = SHEET.active ? [Number(SHEET.active.dataset.r), Number(SHEET.active.dataset.c)] : null;
  const rows = SHEET.grid.rows;
  const width = Math.max(...rows.map((row) => row.length));
  SHEET.grid.rows = rows.map((row) => [...row, ...Array(width - row.length).fill('')]);
  const sep = SHEET.grid.sep || [];
  const head = headOn();
  const chart = SHEET.mode === 'below';
  const start = head && !chart ? sheetBodyStart() : 0;
  const total = sheetTotal();
  const group = sheetGroup();
  SHEET.tied = group < 0 ? null : { c: group, owners: sheetOwners(SHEET.grid.rows, group) };
  const hidden = SHEET.grid.rows.map((row, r) => row.map((_, c) => sheetHidden(r, c)));
  const opens = (r) => group >= 0 && r > start && r < SHEET.grid.rows.length - (total ? 1 : 0) && !hidden[r][group] && Boolean(splitFill(SHEET.grid.rows[r][group]).text.trim());
  const aligns = sheetAligns(SHEET.grid.rows, sep, head || chart);
  const format = sheetFormat();
  fitSheet(table, width);
  if (!chart) sheetSqueeze(SHEET.grid.rows.map((row, r) => row.map((text, c) => (MERGE_MARKS.has(String(text).trim()) ? '<<' : format && r >= start ? format(splitFill(text).text, c) : splitFill(text).text))), aligns, width);
  const headFill = chart ? '' : rowGet(S.panel.model, 'head-color');
  const band = chart ? '' : rowGet(S.panel.model, 'bands');
  SHEET.root.style.setProperty('--sheet-head', headFill || '');
  SHEET.root.style.setProperty('--sheet-band', band && !/^(no|off|false)$/i.test(band) ? (/^(yes|on|true)$/i.test(band) ? '#eef3f0' : band) : '');
  SHEET.root.classList.toggle('head-fill', Boolean(headFill));
  SHEET.root.classList.toggle('banded', Boolean(band) && !/^(no|off|false)$/i.test(band));
  SHEET.root.classList.toggle('head-dark', darkShade(headFill));
  const body = [];
  const bare = chart && SHEET.grid.rows.every((row) => row.every((text) => !String(text).trim()));
  const widths = sheetWidthList(width);
  if (widths) body.push(h('colgroup', {}, h('col', { class: 'sheet-gutter' }), ...widths.map((value) => h('col', { style: `width:${value}%` }))));
  const grip = (shade, tip) => `<i class="sheet-grip" data-tip="${tip}"${shade ? ` style="--shade:${shade}"` : ''}></i>`;
  const handles = h('tr', { class: 'sheet-handles' }, h('th', { class: 'corner', 'aria-label': 'Select all', html: grip('', 'Select all') }));
  for (let c = 0; c < width; c += 1) handles.append(h('th', { class: `col-handle${chart && shadeOf('col', c) ? ' shaded' : ''}`, 'data-c': c, 'aria-label': `Column ${colLetter(c)}`, html: grip(chart ? shadeOf('col', c) : '', 'Drag to move column. Click for options') }));
  body.push(handles);
  SHEET.grid.rows.forEach((row, r) => {
    const kind = r < start || (r === 0 && head) ? 'head' : (r - Math.max(start, head ? 1 : 0)) % 2 ? 'band' : '';
    const tr = h('tr', { class: [kind, total && r === SHEET.grid.rows.length - 1 && r >= Math.max(1, start) ? 'total' : ''].filter(Boolean).join(' ') }, h('th', { class: `row-handle${chart && shadeOf('row', r) ? ' shaded' : ''}`, 'data-r': r, 'aria-label': `Row ${r + 1}`, html: grip(chart ? shadeOf('row', r) : '', 'Drag to move row. Click for options') }));
    row.forEach((text, c) => {
      if (hidden[r][c]) return;
      const td = h('td', { 'data-r': r, 'data-c': c, dir: 'auto', contenteditable: 'true', spellcheck: 'false' });
      const hint = chart && r === 0 ? SHEET_HINTS[0][Math.min(c, 1)] : bare && (SHEET_HINTS[r] || [])[c];
      if (hint) td.dataset.hint = hint;
      let across = 1;
      while (c + across < row.length && String(row[c + across]).trim() === '<<') across += 1;
      let down = 1;
      while (r + down < SHEET.grid.rows.length && (String(SHEET.grid.rows[r + down][c]).trim() === '^^' || (c === group && SHEET.tied.owners.has(r + down)))) down += 1;
      if (across > 1) td.colSpan = across;
      if (down > 1) td.rowSpan = down;
      if (across > 1 || down > 1) td.classList.add('merged');
      if (c === group && across === 1 && r >= start) td.classList.add('group');
      if (opens(r + down)) td.classList.add('ends');
      if (down > 1 && r + down === SHEET.grid.rows.length) td.classList.add('foot');
      td.style.textAlign = (across > 1 && !chart) || td.classList.contains('group') ? 'center' : aligns[c] || '';
      if (!chart && aligns[c] && aligns[c] !== 'left') td.classList.add('nowrap');
      const painted = splitFill(text);
      if (painted.fill) {
        td.dataset.fill = painted.fill;
        td.style.setProperty('--cell-fill', painted.fill);
        td.classList.add('filled');
        td.classList.toggle('ink-light', darkShade(painted.fill));
      }
      sheetFill(td, painted.text);
      tr.append(td);
      sheetDress(td, format);
    });
    body.push(tr);
  });
  table.replaceChildren(...body);
  if (SHEET.watch) table.querySelectorAll('td[data-r]').forEach((td) => SHEET.watch.observe(td));
  if (table.style.tableLayout === 'fixed' && [...table.querySelectorAll('td[data-r]')].some((td) => td.scrollWidth > td.clientWidth + 1)) table.style.tableLayout = '';
  SHEET.geo = null;
  SHEET.hover = null;
  SHEET.active = was ? sheetCellNear(was[0], was[1]) : null;
  sheetCaption();
  paintPicked();
  if (keep) {
    const td = sheetCellNear(keep.r, keep.c);
    if (td) caretPlace(td, keep.at);
  }
}

function sheetCaption() {
  SHEET.geo = null;
  if (!SHEET.root || !SHEET.range) return;
  const host = SHEET.root.parentNode;
  if (!host || !host.classList || !host.classList.contains('fb')) return;
  const real = (S.ranges || []).find((range) => range.start === SHEET.range.start);
  const span = real && ((S.regions || {})[String(real.id)] || [])[0];
  const crop = host.querySelector('.fb-view > .fb-crop');
  const on = Boolean(SHEET.mode !== 'below' && span && (span.bare || (span.cap > span.y0 && span.grid >= span.cap)) && crop);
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
  const first = SHEET.root.querySelector('.sheet-scroll > .sheet-table tr:not(.sheet-handles)');
  const handles = SHEET.root.querySelector('.sheet-scroll > .sheet-table .sheet-handles');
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
  SHEET.geo = null;
  sheetAim(true);
}

function foldBar(bar) {
  foldItems(bar);
  bar.style.marginLeft = '';
  if (SHEET.mode === 'below' || !document.documentElement.classList.contains('phone')) return;
  const box = bar.getBoundingClientRect();
  const page = $('#scroll');
  const over = Math.min(box.right - page.getBoundingClientRect().left - page.clientWidth + 8, box.left - 8);
  if (over > 0) bar.style.marginLeft = `${(-over * bar.offsetWidth) / box.width}px`;
}

function foldItems(bar) {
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

function sheetScroll() {
  return SHEET.root ? SHEET.root.querySelector('.sheet-scroll') : null;
}

function sheetScale() {
  const scroll = sheetScroll();
  if (!scroll || !scroll.offsetWidth || !scroll.isConnected) return { k: 1, rect: null, scroll };
  const rect = scroll.getBoundingClientRect();
  return { k: rect.width / scroll.offsetWidth || 1, rect, scroll };
}

function sheetLocal(el, frame = sheetScale()) {
  const r = el.getBoundingClientRect();
  return { x: (r.left - frame.rect.left) / frame.k + frame.scroll.scrollLeft, y: (r.top - frame.rect.top) / frame.k + frame.scroll.scrollTop, w: r.width / frame.k, h: r.height / frame.k };
}

function sheetUnion(list, frame) {
  let box = null;
  list.forEach((el) => {
    const b = sheetLocal(el, frame);
    if (!box) box = b;
    else {
      const x = Math.min(box.x, b.x);
      const y = Math.min(box.y, b.y);
      box = { x, y, w: Math.max(box.x + box.w, b.x + b.w) - x, h: Math.max(box.y + box.h, b.y + b.h) - y };
    }
  });
  return box;
}

function sheetGeo() {
  if (SHEET.geo) return SHEET.geo;
  if (!SHEET.root) return null;
  const frame = sheetScale();
  if (!frame.rect) return null;
  const table = SHEET.root.querySelector('.sheet-scroll > .sheet-table');
  const rows = [...table.querySelectorAll('th.row-handle')].map((th) => {
    const b = sheetLocal(th, frame);
    return { at: b.y, size: b.h };
  });
  const cols = [...table.querySelectorAll('th.col-handle')].map((th) => {
    const b = sheetLocal(th, frame);
    return { at: b.x, size: b.w };
  });
  if (!rows.length || !cols.length) return null;
  const end = (lines) => lines[lines.length - 1].at + lines[lines.length - 1].size;
  const box = { x: cols[0].at, y: rows[0].at, w: end(cols) - cols[0].at, h: end(rows) - rows[0].at };
  SHEET.geo = { rows, cols, box, k: frame.k, u: ((typeof UI !== 'undefined' && UI.size) || 1) / frame.k };
  return SHEET.geo;
}

function sheetTarget() {
  if (!SHEET.root) return null;
  const frame = sheetScale();
  if (!frame.rect) return null;
  if (SHEET.drag) return SHEET.drag.slot ? { box: SHEET.drag.slot, kind: 'line' } : null;
  if (SHEET.picked.size) {
    const box = sheetUnion([...SHEET.root.querySelectorAll('.sheet-scroll > .sheet-table td.picked')], frame);
    if (box) return { box, kind: pickedAxis() ? 'line' : 'range' };
  }
  const td = SHEET.active && SHEET.active.isConnected && SHEET.root.contains(SHEET.active) ? SHEET.active : null;
  return td ? { box: sheetLocal(td, frame), kind: 'cell' } : null;
}

function sheetAim(snap = false) {
  const g = SHEET.glide;
  if (!SHEET.root || !g) return;
  const aim = sheetTarget();
  const geo = sheetGeo();
  g.layer.classList.toggle('range', Boolean(aim && aim.kind !== 'cell'));
  g.layer.classList.toggle('line', Boolean(aim && aim.kind === 'line'));
  if (!aim || !geo) {
    g.layer.classList.remove('on');
    g.goal = null;
    sheetPill();
    return;
  }
  g.table = geo.box;
  g.goal = aim.box;
  sheetVerifySoon();
  if (snap || !g.layer.classList.contains('on') || !sheetFeel().k) {
    cancelAnimationFrame(g.frame);
    g.frame = 0;
    g.at = { ...aim.box };
    g.vel = { x: 0, y: 0, w: 0, h: 0 };
    sheetGlidePaint();
  } else sheetGlideRun();
  g.layer.classList.add('on');
  if (SHEET.touch && !SHEET.drag) {
    const td = aim.kind === 'cell' ? SHEET.active : null;
    const list = [];
    if (td) {
      const r = Number(td.dataset.r) + (td.rowSpan || 1);
      const c = Number(td.dataset.c) + (td.colSpan || 1);
      if (sheetCanInsert('row', r)) list.push({ axis: 'row', at: r, pos: aim.box.y + aim.box.h });
      if (sheetCanInsert('col', c)) list.push({ axis: 'col', at: c, pos: aim.box.x + aim.box.w });
    }
    sheetPlusShow(list);
  }
  sheetPill();
}

function sheetVerifySoon() {
  if (SHEET.verify) return;
  SHEET.verify = requestAnimationFrame(() => {
    SHEET.verify = 0;
    const g = SHEET.glide;
    if (!SHEET.root || !g || !g.goal || SHEET.drag || SHEET.sizing) return;
    const live = sheetTarget();
    const frame = sheetScale();
    const table = frame.rect && SHEET.root.querySelector('.sheet-scroll > .sheet-table');
    const off = (a, b) => !a || !b || ['x', 'y', 'w', 'h'].some((key) => Math.abs(a[key] - b[key]) > 0.5);
    const geo = SHEET.geo;
    const cols = table ? [...table.querySelectorAll('th.col-handle')] : [];
    const rows = table ? [...table.querySelectorAll('th.row-handle')] : [];
    const near = (list, lines, key) => list.length === lines.length && list.every((th, i) => {
      const b = sheetLocal(th, frame);
      return Math.abs(b[key] - lines[i].at) <= 0.5 && Math.abs(b[key === 'x' ? 'w' : 'h'] - lines[i].size) <= 0.5;
    });
    const drift = geo && table && !(near(cols, geo.cols, 'x') && near(rows, geo.rows, 'y'));
    if (!live || off(live.box, g.goal) || drift) {
      SHEET.geo = null;
      sheetAim(!g.frame);
    }
  });
}

function sheetGlideRun() {
  const g = SHEET.glide;
  if (g.frame) return;
  g.last = performance.now();
  const step = (now) => {
    g.frame = 0;
    if (!SHEET.root || !g.goal) return;
    const feel = sheetFeel();
    const dt = Math.min(0.25, Math.max(0.001, (now - g.last) / 1000));
    g.last = now;
    let moving = false;
    if (!feel.k) {
      g.at = { ...g.goal };
      g.vel = { x: 0, y: 0, w: 0, h: 0 };
    } else {
      const c = 2 * Math.sqrt(feel.k);
      const n = Math.max(1, Math.ceil(dt / 0.004));
      const h = dt / n;
      ['x', 'y', 'w', 'h'].forEach((key) => {
        let p = g.at[key];
        let v = g.vel[key];
        const goal = g.goal[key];
        for (let i = 0; i < n; i += 1) {
          v += (-feel.k * (p - goal) - c * v) * h;
          p += v * h;
        }
        if (Math.abs(p - goal) < 0.04 && Math.abs(v) < 0.4) {
          p = goal;
          v = 0;
        } else moving = true;
        g.at[key] = p;
        g.vel[key] = v;
      });
    }
    sheetGlidePaint();
    if (moving) g.frame = requestAnimationFrame(step);
  };
  g.frame = requestAnimationFrame(step);
}

function sheetGlidePaint() {
  const g = SHEET.glide;
  const { x: ax, y: ay, w: aw, h: ah } = g.at;
  g.el.style.transform = `translate(${ax}px, ${ay}px)`;
  g.el.style.width = `${Math.max(0, aw)}px`;
  g.el.style.height = `${Math.max(0, ah)}px`;
  const t = g.table;
  if (!t) return;
  const { x, y, w, h } = g.goal || g.at;
  const bands = [
    [t.x, y, x - t.x, h],
    [x + w, y, t.x + t.w - x - w, h],
    [x, t.y, w, y - t.y],
    [x, y + h, w, t.y + t.h - y - h],
  ];
  g.cross.forEach((el, i) => {
    const [bx, by, bw, bh] = bands[i];
    el.style.transform = `translate(${bx}px, ${by}px)`;
    el.style.width = `${Math.max(0, bw)}px`;
    el.style.height = `${Math.max(0, bh)}px`;
  });
}

function sheetPillMake() {
  const button = (name, label, act, kind) => {
    const node = h('button', { type: 'button', class: 'sheet-pill-btn', 'data-kind': kind, title: label, 'aria-label': label, html: icon(name, 15) });
    node.addEventListener('mousedown', (event) => event.preventDefault());
    node.addEventListener('click', () => act(node));
    return node;
  };
  const fill = (anchor) => {
    if (SHEET.mode === 'below') paintLine(pickedAxis() || 'col', anchor);
    else swatchMenu(anchor, [...HIGHLIGHTS, ...TEXT_COLORS], (value) => restyle({ key: 'fill', value }), 'None');
  };
  const more = (anchor) => {
    const axis = pickedAxis();
    const box = bounds();
    if (axis && box) lineMenu(axis, axis === 'row' ? box.top : box.left, anchor);
  };
  return h(
    'div',
    { class: 'sheet-pill', role: 'toolbar', 'aria-label': 'Selected cells' },
    h(
      'div',
      { class: 'sheet-pill-in' },
      button('merge', 'Merge cells', () => mergeCells(), 'merge'),
      button('unmerge', 'Unmerge cells', () => unmergeCells(), 'unmerge'),
      button('alignLeft', 'Align', (node) => sheetAlignMenu(node), 'align'),
      button('palette', 'Fill colour', fill, 'fill'),
      button('eraser', 'Clear cells', () => sheetClear(), 'clear'),
      button('more', 'More', more, 'more'),
    ),
  );
}

function sheetPill() {
  const pill = SHEET.pill;
  if (!pill) return;
  const g = SHEET.glide;
  const show = Boolean(SHEET.picked.size && g && g.goal && !SHEET.quiet && !SHEET.busy && !SHEET.drag && !SHEET.selecting && !SHEET.sizing);
  const fresh = show && !pill.classList.contains('on');
  pill.classList.toggle('on', show);
  if (!show) return;
  const chart = SHEET.mode === 'below';
  const axis = pickedAxis();
  const state = { merge: !chart && !axis && canMerge(), unmerge: !chart && !axis && canUnmerge(), align: !chart && axis !== 'row', fill: !chart || Boolean(axis && paintLabel(axis)), clear: true, more: Boolean(axis) };
  pill.querySelectorAll('.sheet-pill-btn').forEach((node) => {
    node.hidden = !state[node.dataset.kind];
  });
  const side = sheetAligns(SHEET.grid.rows, SHEET.grid.sep || [], headOn() || chart)[(bounds() || { left: 0 }).left] || 'left';
  const align = pill.querySelector('[data-kind="align"]');
  if (align.dataset.side !== side) {
    align.dataset.side = side;
    align.innerHTML = icon({ left: 'alignLeft', center: 'alignCenter', right: 'alignRight' }[side] || 'alignLeft', 15);
  }
  sheetPillPlace(fresh);
}

function sheetPillPlace(jump = false) {
  const pill = SHEET.pill;
  const g = SHEET.glide;
  const scroll = sheetScroll();
  const geo = sheetGeo();
  if (!pill || !g || !g.goal || !g.table || !scroll || !geo) return;
  const box = g.goal;
  const t = g.table;
  const half = Math.min(t.w / 2, (pill.firstElementChild.offsetWidth * geo.u) / 2 + 4 * geo.u);
  const x = Math.max(t.x + half, Math.min(t.x + t.w - half, box.x + box.w / 2));
  sheetPlace(pill, scroll.offsetLeft + x - scroll.scrollLeft, scroll.offsetTop + t.y + t.h - scroll.scrollTop, jump);
}

function sheetPlace(el, x, y, jump) {
  if (jump) el.classList.add('jump');
  el.style.transform = `translate(${x}px, ${y}px)`;
  if (jump) {
    void el.offsetWidth;
    el.classList.remove('jump');
  }
}

function sheetPlusShow(list) {
  const geo = sheetGeo();
  SHEET.plus.forEach((button) => {
    const spot = geo && list.find((item) => item.axis === button.dataset.axis);
    const was = button.classList.contains('on');
    button.classList.toggle('on', Boolean(spot));
    if (!spot) return;
    button.dataset.at = spot.at;
    const far = SHEET.touch;
    const x = spot.axis === 'row' ? (far ? geo.box.x + geo.box.w + 13 * geo.u : geo.box.x - 11 * geo.u) : spot.pos;
    const y = spot.axis === 'row' ? spot.pos : far ? geo.box.y + geo.box.h + 13 * geo.u : geo.box.y;
    sheetPlace(button, x, y, !was);
  });
}

function sheetGuide(spot) {
  const guide = SHEET.guide;
  const geo = sheetGeo();
  if (!guide) return;
  if (!spot || !geo) {
    guide.classList.remove('on', 'snap', 'held');
    return;
  }
  const t = 1.5 * geo.u;
  const row = spot.axis === 'row';
  const jump = !guide.classList.contains('on') || guide.dataset.axis !== spot.axis;
  guide.dataset.axis = spot.axis;
  guide.style.width = `${row ? geo.box.w : t}px`;
  guide.style.height = `${row ? t : geo.box.h}px`;
  sheetPlace(guide, row ? geo.box.x : spot.pos - t / 2, row ? spot.pos - t / 2 : geo.box.y, jump);
  guide.classList.add('on');
  guide.classList.toggle('snap', Boolean(spot.snap));
  guide.classList.toggle('held', Boolean(spot.held));
}

function sheetHoverAt(point) {
  const hover = { row: -1, col: -1, corner: false, plus: null, edge: -1 };
  if (!SHEET.root || !point || !(point.target instanceof Element)) return hover;
  if (point.target.closest('.sheet-plus') && SHEET.hover && SHEET.hover.plus) return SHEET.hover;
  if (point.target.closest('.sheet-bar, .sheet-pill, .menu, .fmenu, #panel, #fbar, .fpop, .cpop')) return hover;
  if (!point.target.closest('#flow, #pages, .sheet')) return hover;
  const geo = sheetGeo();
  const frame = sheetScale();
  if (!geo || !frame.rect) return hover;
  const x = (point.x - frame.rect.left) / frame.k + frame.scroll.scrollLeft;
  const y = (point.y - frame.rect.top) / frame.k + frame.scroll.scrollTop;
  const { box, rows, cols, u } = geo;
  const reach = 30 * u;
  const inX = x >= box.x && x <= box.x + box.w;
  const inY = y >= box.y && y <= box.y + box.h;
  const left = inY && x < box.x && x >= box.x - reach;
  const top = inX && y < box.y && y >= box.y - reach;
  const find = (lines, v) => {
    const i = lines.findIndex((line) => v < line.at + line.size);
    return i < 0 ? lines.length - 1 : i;
  };
  const near = (lines, v, end) => {
    const edges = lines.map((line) => line.at).concat(end);
    let best = 0;
    edges.forEach((at, i) => {
      if (Math.abs(at - v) < Math.abs(edges[best] - v)) best = i;
    });
    const size = Math.min(...[lines[best - 1], lines[best]].filter(Boolean).map((line) => line.size));
    return { at: best, pos: edges[best], gap: Math.abs(edges[best] - v), size };
  };
  if (left) {
    const edge = near(rows, y, box.y + box.h);
    if (edge.gap <= Math.min(8 * u, edge.size * 0.34) && sheetCanInsert('row', edge.at)) hover.plus = { axis: 'row', at: edge.at, pos: edge.pos };
  }
  if (top) {
    const edge = near(cols, x, box.x + box.w);
    if (edge.gap <= Math.min(9 * u, edge.size * 0.3) && sheetCanInsert('col', edge.at)) hover.plus = { axis: 'col', at: edge.at, pos: edge.pos };
  }
  hover.corner = x < box.x && x >= box.x - reach && y < box.y && y >= box.y - reach;
  if (inX && inY && cols.length > 1 && sheetSizable()) {
    const edge = near(cols, x, box.x + box.w);
    if (edge.at > 0 && edge.at < cols.length && edge.gap <= 4 * u) hover.edge = edge.at;
  }
  if (!hover.plus || hover.plus.axis !== 'row') hover.row = inY && (inX || left) ? find(rows, y) : -1;
  if (!hover.plus || hover.plus.axis !== 'col') hover.col = inX && (inY || top) ? find(cols, x) : -1;
  return hover;
}

function sheetCellAt(px, py) {
  const geo = sheetGeo();
  const frame = sheetScale();
  if (!geo || !frame.rect) return null;
  const x = (px - frame.rect.left) / frame.k + frame.scroll.scrollLeft;
  const y = (py - frame.rect.top) / frame.k + frame.scroll.scrollTop;
  const { box, rows, cols } = geo;
  if (x < box.x || x > box.x + box.w || y < box.y || y > box.y + box.h) return null;
  const r = rows.findIndex((line) => y < line.at + line.size);
  const c = cols.findIndex((line) => x < line.at + line.size);
  return cellAt(r < 0 ? rows.length - 1 : r, c < 0 ? cols.length - 1 : c);
}

function sheetHoverShow(hover) {
  if (!SHEET.root) return;
  const was = SHEET.hover || { row: -1, col: -1, corner: false };
  SHEET.hover = hover;
  const mark = (selector, on) => {
    const th = SHEET.root.querySelector(selector);
    if (th) th.classList.toggle('near', on);
  };
  if (was.row !== hover.row) {
    if (was.row >= 0) mark(`.row-handle[data-r="${was.row}"]`, false);
    if (hover.row >= 0) mark(`.row-handle[data-r="${hover.row}"]`, true);
  }
  if (was.col !== hover.col) {
    if (was.col >= 0) mark(`.col-handle[data-c="${was.col}"]`, false);
    if (hover.col >= 0) mark(`.col-handle[data-c="${hover.col}"]`, true);
  }
  if (was.corner !== hover.corner) mark('.corner', hover.corner);
  if (!SHEET.touch) sheetPlusShow(hover.plus ? [hover.plus] : []);
  const geo = sheetGeo();
  if (hover.plus) sheetGuide({ axis: hover.plus.axis, pos: hover.plus.pos });
  else if (hover.edge >= 0 && geo) sheetGuide({ axis: 'col', pos: geo.cols[hover.edge].at });
  else sheetGuide(null);
  const scroll = sheetScroll();
  if (scroll) scroll.classList.toggle('edge', hover.edge >= 0);
}

function sheetPointer(event) {
  if (!SHEET.root) return;
  if (event.pointerType && event.pointerType !== 'mouse') return;
  if (SHEET.touch && (event.movementX || event.movementY)) {
    SHEET.touch = false;
    sheetPlusShow([]);
    paintPicked();
  }
  if (SHEET.touch) return;
  SHEET.point = { x: event.clientX, y: event.clientY, target: event.target };
  if (SHEET.hoverFrame) return;
  SHEET.hoverFrame = requestAnimationFrame(() => {
    SHEET.hoverFrame = 0;
    if (SHEET.root && !SHEET.drag && !SHEET.sizing && !SHEET.selecting) sheetHoverShow(sheetHoverAt(SHEET.point));
    sheetGripPreview(SHEET.point);
  });
}

function sheetGripPreview(point) {
  const el = SHEET.preview;
  if (!el || !SHEET.root) return;
  const over = point && point.target instanceof Element && !SHEET.drag && !SHEET.sizing ? point.target : null;
  const grip = over && over.closest('.sheet-table th:is(.row-handle, .col-handle) .sheet-grip');
  const menu = sheetMenuOpen();
  const item = over && menu && menu.node.contains(over) ? over.closest('.list-row:is([data-value="delRows"], [data-value="delCols"]):not(:disabled)') : null;
  const geo = grip || item ? sheetGeo() : null;
  const th = grip ? grip.parentNode : null;
  const row = th ? th.classList.contains('row-handle') : Boolean(item) && item.dataset.value === 'delRows';
  const span = item ? lineSpan(row ? 'row' : 'col') : null;
  const at = th ? Number(row ? th.dataset.r : th.dataset.c) : -1;
  const lines = geo ? (row ? geo.rows : geo.cols) : [];
  const first = lines[span ? span.from : at];
  const last = lines[span ? span.to : at];
  el.classList.toggle('gone', Boolean(item));
  if (!first || !last) {
    el.classList.remove('on');
    return;
  }
  const size = last.at + last.size - first.at;
  const box = row ? { x: geo.box.x, y: first.at, w: geo.box.w, h: size } : { x: first.at, y: geo.box.y, w: size, h: geo.box.h };
  el.style.transform = `translate(${box.x}px, ${box.y}px)`;
  el.style.width = `${box.w}px`;
  el.style.height = `${box.h}px`;
  el.classList.add('on');
}

function sheetGripHint() {
  if (!SHEET.root || SHEET.touch || typeof learnTip !== 'function' || typeof LEARN_TIPS === 'undefined' || typeof learnState !== 'function') return;
  if (learnState().tips.table) return;
  LEARN_TIPS.table = 'Drag the dots to move. Click them for options.';
  const td = SHEET.active && SHEET.active.isConnected ? SHEET.active : SHEET.root.querySelector('td[data-r]');
  const th = td ? SHEET.root.querySelector(`.row-handle[data-r="${td.dataset.r}"]`) : null;
  const grip = th && th.querySelector('.sheet-grip');
  if (!grip) return;
  th.classList.add('hint');
  learnTip('table', grip);
  setTimeout(() => th.classList.remove('hint'), 7000);
}

function sheetPointerDown(event) {
  if (!SHEET.root) return;
  if (typeof LEARN !== 'undefined' && LEARN.tip && LEARN.tip.dataset.tip === 'table' && typeof learnTipClose === 'function') learnTipClose();
  if (!(event.target instanceof Element && event.target.closest('.menu'))) SHEET.root.classList.remove('menued');
  const touch = event.pointerType !== 'mouse';
  if (touch === SHEET.touch) return;
  SHEET.touch = touch;
  if (touch) sheetHoverShow({ row: -1, col: -1, corner: false, plus: null, edge: -1 });
  else sheetPlusShow([]);
  paintPicked();
}

function sheetPointerOut(event) {
  if (!SHEET.root || event.relatedTarget || SHEET.drag || SHEET.sizing) return;
  SHEET.point = null;
  sheetHoverShow({ row: -1, col: -1, corner: false, plus: null, edge: -1 });
}

function sheetFixed(axis) {
  if (axis === 'row') return headOn() || SHEET.mode === 'below' ? sheetBodyStart() : 0;
  return SHEET.mode === 'below' ? 1 : 0;
}

function sheetLineHas(axis, i, mark) {
  const rows = SHEET.grid.rows;
  const line = axis === 'row' ? rows[i] || [] : rows.map((row) => row[i]);
  return (axis === 'row' && Boolean(SHEET.tied) && SHEET.tied.owners.has(i)) || line.some((cell) => String(cell || '').trim() === mark);
}

function sheetMovable(axis, at) {
  const rows = SHEET.grid.rows;
  const count = axis === 'row' ? rows.length : rows[0].length;
  const last = count - 1 - (axis === 'row' && sheetTotal() ? 1 : 0);
  if (at < sheetFixed(axis) || at > last || last - sheetFixed(axis) < 1) return false;
  const mark = axis === 'row' ? '^^' : '<<';
  return !sheetLineHas(axis, at, mark) && !(at + 1 < count && sheetLineHas(axis, at + 1, mark));
}

function sheetSlotOk(axis, from, to) {
  if (to === from) return true;
  const mark = axis === 'row' ? '^^' : '<<';
  const count = axis === 'row' ? SHEET.grid.rows.length : SHEET.grid.rows[0].length;
  const below = to > from ? to + 1 : to;
  return below >= count || !sheetLineHas(axis, below, mark);
}

function sheetClone(td) {
  const copy = td.cloneNode(true);
  ['contenteditable', 'data-r', 'data-c'].forEach((name) => copy.removeAttribute(name));
  copy.classList.remove('picked', 'sheet-slot', 'sheet-landed');
  copy.style.transform = '';
  return copy;
}

function sheetStrip(axis, at, geo, kind) {
  const frame = sheetScale();
  const table = h('table', { class: 'sheet-table' });
  const box = geo.box;
  let x = box.x;
  let y = box.y;
  let w = box.w;
  let tall = box.h;
  if (axis === 'row') {
    const source = sheetTable().querySelector(`th.row-handle[data-r="${at}"]`).parentNode;
    const tr = h('tr', { class: source.className.replace(/\btotal\b/, '') });
    const group = h('colgroup');
    source.querySelectorAll('td[data-r]').forEach((td) => {
      group.append(h('col', { style: `width:${sheetLocal(td, frame).w}px` }));
      tr.append(sheetClone(td));
    });
    y = geo.rows[at].at;
    tall = geo.rows[at].size;
    tr.style.height = `${tall}px`;
    table.append(group, tr);
  } else {
    geo.rows.forEach((row, r) => {
      const td = sheetTable().querySelector(`td[data-r="${r}"][data-c="${at}"]`);
      const owner = td ? null : cellAt(r, at);
      const tr = h('tr', { class: sheetTable().querySelector(`th.row-handle[data-r="${r}"]`).parentNode.className.replace(/\btotal\b/, '') });
      if (td) tr.append(sheetClone(td));
      else if (!owner || Number(owner.dataset.r) === r) tr.append(h('td'));
      tr.style.height = `${row.size}px`;
      table.append(tr);
    });
    x = geo.cols[at].at;
    w = geo.cols[at].size;
  }
  const node = h('div', { class: kind, 'data-line': at }, table);
  node.style.width = `${w}px`;
  node.style.height = `${tall}px`;
  node.style.transform = `translate(${x}px, ${y}px)`;
  SHEET.layer.append(node);
  return { node, x0: x, y0: y };
}

function sheetGhost(axis, at, geo) {
  const ghost = sheetStrip(axis, at, geo, 'sheet-ghost');
  requestAnimationFrame(() => ghost.node.classList.add('lift'));
  return ghost;
}

function sheetHandleDown(event) {
  const handle = event.target.closest && event.target.closest('.row-handle, .col-handle, .corner');
  if (!handle || !SHEET.root || !SHEET.root.contains(handle) || event.button !== 0) return;
  SHEET.touch = event.pointerType !== 'mouse';
  const rows = SHEET.grid.rows;
  if (handle.classList.contains('corner')) {
    SHEET.anchor = [0, 0];
    pickRect([0, 0], [rows.length - 1, rows[0].length - 1]);
    return;
  }
  const axis = handle.classList.contains('row-handle') ? 'row' : 'col';
  const at = Number(axis === 'row' ? handle.dataset.r : handle.dataset.c);
  const press = { axis, at, id: event.pointerId, x: event.clientX, y: event.clientY, shift: event.shiftKey, touch: event.pointerType !== 'mouse', moved: false, t0: Date.now() };
  const move = (next) => {
    if (next.pointerId !== press.id) return;
    if (SHEET.drag) {
      sheetDragMove(next);
      return;
    }
    if (press.moved || SHEET.menuAt >= press.t0 || Math.hypot(next.clientX - press.x, next.clientY - press.y) < (press.touch ? 10 : 5)) return;
    press.moved = true;
    sheetDragStart(press, next);
  };
  const off = grabFollow((next) => SHEET.drag && next.pointerId === press.id && sheetDragMove(next));
  const up = (next) => {
    if (next.pointerId !== press.id) return;
    off();
    window.removeEventListener('pointermove', move);
    window.removeEventListener('pointerup', up);
    window.removeEventListener('pointercancel', up);
    if (SHEET.drag) {
      if (next.type !== 'pointercancel') sheetDragMove(next);
      sheetDragEnd(next.type === 'pointercancel');
      return;
    }
    if (press.moved || SHEET.menuAt >= press.t0 || next.type === 'pointercancel' || !SHEET.root) return;
    sheetPickLine(press);
    if (!press.shift && !press.touch && !SHEET.root.classList.contains('menued')) {
      const at = lineSpan(press.axis);
      if (at) lineMenu(press.axis, press.at);
    }
  };
  window.addEventListener('pointermove', move);
  window.addEventListener('pointerup', up);
  window.addEventListener('pointercancel', up);
}

function sheetPickLine(press) {
  const { axis, at } = press;
  const start = press.shift && SHEET.anchor ? SHEET.anchor[axis === 'row' ? 0 : 1] : at;
  if (!press.shift) SHEET.anchor = axis === 'row' ? [at, 0] : [0, at];
  readSheet();
  pickLine(axis, start, at);
  if (press.touch) return;
  const td = axis === 'row' ? cellAt(Math.min(start, at), 0) : cellAt(0, Math.min(start, at));
  if (td && document.activeElement !== td) caretPlace(td, null);
}

function sheetDragStart(press, event) {
  if (!SHEET.root) return false;
  readSheet();
  const { axis, at } = press;
  if (!sheetMovable(axis, at)) return false;
  SHEET.geo = null;
  const geo = sheetGeo();
  const frame = sheetScale();
  if (!geo || !frame.rect) return false;
  const lines = axis === 'row' ? geo.rows : geo.cols;
  const cells = lines.map((_, i) => [...SHEET.root.querySelectorAll(axis === 'row' ? `.sheet-scroll > .sheet-table td[data-r="${i}"]` : `.sheet-scroll > .sheet-table td[data-c="${i}"]`)]);
  const start = sheetDragAt(axis, press.x, press.y, frame);
  pickLine(axis, at, at);
  const rows = SHEET.grid.rows;
  SHEET.drag = { axis, from: at, to: at, lines, cells, start, geo, min: sheetFixed(axis), max: (axis === 'row' ? rows.length : rows[0].length) - 1 - (axis === 'row' && sheetTotal() ? 1 : 0), slot: null, delta: 0, flies: new Map(), still: sheetBusy() };
  SHEET.drag.ghost = sheetGhost(axis, at, geo);
  cells[at].forEach((td) => td.classList.add('sheet-slot'));
  SHEET.root.style.setProperty('--sheet-slide', `${Math.round(sheetFeel().ms * 0.62)}ms`);
  SHEET.root.classList.add('dragging');
  sheetHoverShow({ row: -1, col: -1, corner: false, plus: null, edge: -1 });
  sheetDragShift();
  sheetDragMove(event);
  return true;
}

function sheetDragAt(axis, x, y, frame) {
  return axis === 'row' ? (y - frame.rect.top) / frame.k + frame.scroll.scrollTop : (x - frame.rect.left) / frame.k + frame.scroll.scrollLeft;
}

function sheetDragMove(event) {
  const d = SHEET.drag;
  const frame = sheetScale();
  if (!d || !frame.rect) return;
  const pos = sheetDragAt(d.axis, event.clientX, event.clientY, frame);
  let delta = pos - d.start;
  const line = d.lines[d.from];
  const lo = d.lines[d.min].at - line.at;
  const hi = d.lines[d.max].at + d.lines[d.max].size - line.at - line.size;
  if (delta < lo) delta = lo - Math.sqrt(lo - delta) * 2;
  if (delta > hi) delta = hi + Math.sqrt(delta - hi) * 2;
  d.delta = delta;
  const centre = line.at + delta + line.size / 2;
  let to = d.from;
  d.lines.forEach((other, j) => {
    if (j < d.min || j > d.max || j === d.from) return;
    const mid = other.at + other.size / 2;
    if (j > d.from && centre > mid) to = Math.max(to, j);
    if (j < d.from && centre < mid) to = Math.min(to, j);
  });
  if (to !== d.to && sheetSlotOk(d.axis, d.from, to)) {
    d.to = to;
    sheetDragShift();
  }
  const g = d.ghost;
  g.node.style.transform = d.axis === 'row' ? `translate(${g.x0}px, ${g.y0 + delta}px)` : `translate(${g.x0 + delta}px, ${g.y0}px)`;
}

function sheetDragShift() {
  const d = SHEET.drag;
  const size = d.lines[d.from].size;
  const sum = (a, b) => d.lines.slice(a, b + 1).reduce((total, line) => total + line.size, 0);
  const slot = d.to > d.from ? sum(d.from + 1, d.to) : d.to < d.from ? -sum(d.to, d.from - 1) : 0;
  d.lines.forEach((_, j) => {
    if (j === d.from || d.still) return;
    let shift = 0;
    if (j > d.from && j <= d.to) shift = -size;
    else if (j < d.from && j >= d.to) shift = size;
    let fly = d.flies.get(j);
    if (!fly) {
      if (!shift) return;
      fly = sheetStrip(d.axis, j, d.geo, 'sheet-fly');
      d.flies.set(j, fly);
      d.cells[j].forEach((td) => td.classList.add('sheet-slot'));
      void fly.node.offsetWidth;
    }
    fly.node.style.transform = d.axis === 'row' ? `translate(${fly.x0}px, ${fly.y0 + shift}px)` : `translate(${fly.x0 + shift}px, ${fly.y0}px)`;
  });
  const line = d.lines[d.from];
  const box = d.geo.box;
  d.slot = d.axis === 'row' ? { x: box.x, y: line.at + slot, w: box.w, h: line.size } : { x: line.at + slot, y: box.y, w: line.size, h: box.h };
  sheetAim();
}

function sheetLand(ghost, x, y) {
  const feel = sheetFeel();
  ghost.node.classList.remove('lift');
  if (!feel.ms) return null;
  return ghost.node.animate([{ transform: ghost.node.style.transform }, { transform: `translate(${x}px, ${y}px)` }], { duration: Math.max(120, feel.ms * 0.62), easing: feel.ease, fill: 'forwards' });
}

function sheetDragSettle(d, anim, cells, done) {
  const flies = [...d.flies.values()];
  flies.forEach((fly) => {
    void fly.node.offsetWidth;
  });
  sheetAfter([anim, ...flies.flatMap((fly) => fly.node.getAnimations())], () => {
    sheetUnslot(cells, [d.ghost.node, ...flies.map((fly) => fly.node)]);
    if (done) done();
  });
}

function sheetDragEnd(cancel) {
  const d = SHEET.drag;
  if (!d || !SHEET.root) return;
  SHEET.drag = null;
  const ghost = d.ghost;
  const row = d.axis === 'row';
  if (cancel || d.to === d.from) {
    d.flies.forEach((fly) => {
      fly.node.style.transform = `translate(${fly.x0}px, ${fly.y0}px)`;
    });
    const line = d.lines[d.from];
    const cells = d.cells.flat().filter((td) => td.classList.contains('sheet-slot'));
    sheetDragSettle(d, sheetLand(ghost, row ? ghost.x0 : line.at, row ? line.at : ghost.y0), cells, () => {
      if (SHEET.root && !SHEET.drag) SHEET.root.classList.remove('dragging');
    });
    SHEET.geo = null;
    sheetAim();
    return;
  }
  readSheet();
  sheetMark();
  const count = d.lines.length;
  const order = [...Array(count).keys()];
  order.splice(d.from, 1);
  order.splice(d.to, 0, d.from);
  const rows = SHEET.grid.rows;
  if (row) SHEET.grid.rows = order.map((old) => rows[old]);
  else {
    SHEET.grid.rows = rows.map((cells) => order.map((old) => cells[old]));
    if (SHEET.grid.sep && SHEET.grid.sep.length === count) SHEET.grid.sep = order.map((old) => SHEET.grid.sep[old]);
    sheetColumnsEdit(count, (list) => order.map((old) => list[old]));
  }
  sheetRecolour(d.axis, order);
  SHEET.root.classList.remove('dragging');
  SHEET.picked = new Set();
  drawSheet();
  sheetCommit(200);
  pickLine(d.axis, d.to, d.to, true);
  if (!SHEET.touch) {
    const first = row ? cellAt(d.to, 0) : cellAt(0, d.to);
    if (first) caretPlace(first, null);
  }
  const cells = [d.to, ...[...d.flies.keys()].map((j) => order.indexOf(j))].flatMap((i) => sheetLineCells(d.axis, i));
  cells.forEach((td) => td.classList.add('sheet-slot'));
  SHEET.geo = null;
  const geo = sheetGeo();
  const line = geo ? (row ? geo.rows : geo.cols)[d.to] : null;
  sheetDragSettle(d, line ? sheetLand(ghost, row ? ghost.x0 : line.at, row ? line.at : ghost.y0) : null, cells);
}

function sheetHold() {
  const table = SHEET.root.querySelector('.sheet-scroll > .sheet-table');
  const wanted = String(rowGet(S.panel.model, 'width') || '').trim().toLowerCase();
  if ((wanted && wanted !== 'auto') || sheetWrapped() || (!table.style.minWidth && table.style.width !== 'auto')) return '';
  const scroll = sheetScroll();
  const style = getComputedStyle(scroll);
  const full = scroll.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
  const now = table.offsetWidth;
  table.style.width = `${now}px`;
  table.style.minWidth = '';
  return full > 0 ? `${Math.round(Math.min(100, (now / full) * 100) * 10) / 10}%` : '';
}

function sheetApplyWidths(list) {
  const table = SHEET.root.querySelector('.sheet-scroll > .sheet-table');
  let group = table.querySelector(':scope > colgroup');
  if (!group || group.children.length !== list.length + 1) {
    if (group) group.remove();
    group = h('colgroup', {}, h('col', { class: 'sheet-gutter' }), ...list.map(() => h('col')));
    table.prepend(group);
  }
  [...group.children].slice(1).forEach((col, i) => {
    col.style.width = `${list[i]}%`;
  });
  table.style.tableLayout = 'fixed';
  SHEET.geo = null;
}

const SHEET_PROBE = ['fontStyle', 'fontWeight', 'fontSize', 'fontFamily', 'fontStretch', 'fontVariantNumeric', 'fontFeatureSettings', 'letterSpacing', 'wordSpacing'];

function sheetFits(asked) {
  const frame = sheetScale();
  if (!frame.rect) return asked.map(() => 0);
  const table = SHEET.root.querySelector('.sheet-scroll > .sheet-table');
  const probes = asked.flatMap(([c, least], at) => [...table.querySelectorAll(`td[data-c="${c}"]`)].filter((td) => td.colSpan <= 1).map((td) => {
    const style = getComputedStyle(td);
    const look = Object.fromEntries(SHEET_PROBE.map((name) => [name, style[name]]));
    return { at, td, look: { ...look, whiteSpace: least && style.whiteSpace !== 'nowrap' ? 'normal' : 'nowrap', width: least ? 'min-content' : '' }, pad: parseFloat(style.paddingLeft) + parseFloat(style.paddingRight) + 2 };
  }));
  probes.forEach((probe) => {
    probe.el = h('span', { class: 'sheet-probe' });
    Object.assign(probe.el.style, probe.look);
    probe.el.innerHTML = probe.td.innerHTML;
  });
  SHEET.layer.append(...probes.map((probe) => probe.el));
  const best = asked.map(() => 0);
  probes.forEach((probe) => {
    best[probe.at] = Math.max(best[probe.at], probe.el.getBoundingClientRect().width / frame.k + probe.pad);
  });
  probes.forEach((probe) => probe.el.remove());
  return best;
}

function sheetFloor(geo, width) {
  return Math.max(14, 22 * geo.u, width);
}

function sheetTween(from, to, total, done) {
  const feel = sheetFeel();
  if (!feel.ms) {
    done();
    return;
  }
  const began = performance.now();
  const span = Math.max(140, feel.ms * 0.6);
  const step = (now) => {
    if (!SHEET.root) return;
    const t = Math.max(0, Math.min(1, (now - began) / span));
    const e = 1 - Math.pow(1 - t, 3);
    sheetApplyWidths(from.map((value, i) => ((value + (to[i] - value) * e) / total) * 100));
    sheetAim(true);
    if (t < 1) requestAnimationFrame(step);
    else done();
  };
  requestAnimationFrame(step);
}

function sheetFitColumn(c) {
  const geo = sheetGeo();
  if (!geo || SHEET.mode === 'below') return;
  const widths = geo.cols.map((col) => col.size);
  const total = widths.reduce((sum, value) => sum + value, 0);
  const fits = sheetFits([...widths.map((_, i) => [i, true]), [c, false]]);
  const own = fits.pop();
  const floors = fits.map((width) => sheetFloor(geo, width));
  const room = total - floors.reduce((sum, value, i) => sum + (i === c ? 0 : value), 0);
  const fit = Math.max(floors[c], Math.min(room, own));
  const next = widths.slice();
  next[c] = fit;
  let free = total - fit;
  let open = widths.map((_, i) => i !== c);
  for (let pass = 0; pass < widths.length; pass += 1) {
    const share = open.reduce((sum, on, i) => sum + (on ? widths[i] : 0), 0);
    let fixed = false;
    open.forEach((on, i) => {
      if (!on) return;
      next[i] = share > 0 ? (widths[i] * free) / share : free / open.filter(Boolean).length;
      if (next[i] < floors[i]) {
        next[i] = floors[i];
        open[i] = false;
        free -= floors[i];
        fixed = true;
      }
    });
    if (!fixed) break;
  }
  readSheet();
  sheetMark();
  const hold = sheetHold();
  sheetGuide(null);
  sheetTween(widths, next, total, () => {
    if (!SHEET.root) return;
    sheetWidthsSet(next);
    if (hold) rowSet(S.panel.model, 'width', hold);
    drawSheet();
    sheetCommit(200);
    sheetHoverShow(sheetHoverAt(SHEET.point));
  });
}

function sheetCaretAt({ target, clientX, clientY }) {
  const td = target.closest && target.closest('td[data-r]');
  if (!td || !SHEET.root.contains(td)) return;
  const spot = document.caretRangeFromPoint ? document.caretRangeFromPoint(clientX, clientY) : null;
  SHEET.picked = new Set();
  caretPlace(td, spot && td.contains(spot.startContainer) ? cellReach(td, spot.startContainer, spot.startOffset).length : null);
}

function sheetResize(event, edge) {
  const geo = sheetGeo();
  const frame = sheetScale();
  if (!geo || !frame.rect) return;
  const widths = geo.cols.map((col) => col.size);
  const total = widths.reduce((sum, value) => sum + value, 0);
  const a0 = widths[edge - 1];
  const pair = a0 + widths[edge];
  const [leastA, leastB, fitA, fitB] = sheetFits([[edge - 1, true], [edge, true], [edge - 1, false], [edge, false]]);
  let lo = sheetFloor(geo, leastA);
  let hi = pair - sheetFloor(geo, leastB);
  if (lo > hi) {
    lo = Math.min(lo, a0);
    hi = Math.max(hi, a0);
  }
  const snaps = [pair / 2, fitA, pair - fitB].filter((value) => value > lo && value < hi);
  const x0 = event.clientX;
  let hold = null;
  let moved = false;
  SHEET.sizing = { edge };
  SHEET.root.classList.add('sizing');
  sheetPill();
  const move = (next) => {
    const dx = (next.clientX - x0) / frame.k;
    if (!moved && Math.abs(dx) < 2) return;
    if (!moved) {
      moved = true;
      readSheet();
      sheetMark();
      hold = sheetHold();
    }
    let a = Math.max(lo, Math.min(hi, a0 + dx));
    const snap = snaps.find((value) => Math.abs(value - a) <= 6 * geo.u);
    if (snap !== undefined) a = snap;
    widths[edge - 1] = a;
    widths[edge] = pair - a;
    sheetApplyWidths(widths.map((value) => (value / total) * 100));
    const now = sheetGeo();
    if (now) sheetGuide({ axis: 'col', pos: now.cols[edge].at, snap: snap !== undefined, held: true });
    sheetAim(true);
  };
  const up = () => {
    window.removeEventListener('mousemove', move);
    window.removeEventListener('mouseup', up);
    SHEET.sizing = null;
    if (!SHEET.root) return;
    SHEET.root.classList.remove('sizing');
    if (moved) {
      sheetWidthsSet(widths);
      if (hold) rowSet(S.panel.model, 'width', hold);
      drawSheet();
      sheetCommit(200);
    } else sheetCaretAt(event);
    sheetHoverShow(sheetHoverAt(SHEET.point));
    sheetPill();
  };
  window.addEventListener('mousemove', move);
  window.addEventListener('mouseup', up);
}

function openSheet(range) {
  const old = SHEET.root && SHEET.root.isConnected && SHEET.mode === 'below' && range && SHEET.range && SHEET.range.uid && SHEET.range.uid === range.uid ? SHEET.root : null;
  closeSheet();
  if (!sheetable(range)) return;
  const grid = sheetRead(S.panel.model.body);
  if (!grid.rows.length) return;
  SHEET.grid = grid;
  SHEET.range = range;
  SHEET.mode = sheetMode(range);
  SHEET.picked = new Set();
  SHEET.active = null;
  SHEET.spot = null;
  SHEET.anchor = null;
  SHEET.reach = null;
  SHEET.undo = [];
  SHEET.redo = [];
  SHEET.typing = false;
  SHEET.hover = null;
  SHEET.busy = 0;
  SHEET.touch = Boolean(typeof UI !== 'undefined' && UI.touch) || matchMedia('(pointer: coarse)').matches;
  const cross = [0, 1, 2, 3].map(() => h('i', { class: 'sheet-cross', 'aria-hidden': 'true' }));
  const glide = h('i', { class: 'sheet-glide', 'aria-hidden': 'true' });
  SHEET.guide = h('i', { class: 'sheet-guide', 'aria-hidden': 'true' });
  SHEET.plus = ['row', 'col'].map((axis) => {
    const button = h('button', { type: 'button', class: 'sheet-plus', 'data-axis': axis, 'aria-label': axis === 'row' ? 'Insert row' : 'Insert column', html: icon('plus', 12) });
    button.addEventListener('mousedown', (event) => event.preventDefault());
    button.addEventListener('click', () => {
      const at = Number(button.dataset.at);
      if (!Number.isFinite(at) || !SHEET.root) return;
      sheetPlusShow([]);
      sheetGuide(null);
      sheetInsert(axis, at, axis === 'row' ? [at, 0] : [0, at]);
    });
    return button;
  });
  SHEET.preview = h('i', { class: 'sheet-preview', 'aria-hidden': 'true' });
  SHEET.layer = h('div', { class: 'sheet-layer' }, ...cross, SHEET.preview, glide, SHEET.guide, ...SHEET.plus);
  SHEET.glide = { layer: SHEET.layer, el: glide, cross, at: { x: 0, y: 0, w: 0, h: 0 }, vel: { x: 0, y: 0, w: 0, h: 0 }, goal: null, table: null, frame: 0, last: 0 };
  SHEET.pill = sheetPillMake();
  SHEET.root = h('div', { class: `sheet${SHEET.mode === 'below' ? ' below' : ''}` }, sheetBar(SHEET.mode), h('div', { class: 'sheet-scroll' }, h('table', { class: 'sheet-table' }), SHEET.layer), SHEET.pill);
  const table = SHEET.root.querySelector('.sheet-table');
  const bar = SHEET.root.querySelector('.sheet-bar');
  if (typeof ResizeObserver === 'function') {
    SHEET.watch = new ResizeObserver((entries) => {
      if (entries.some((entry) => entry.target === bar)) {
        cancelAnimationFrame(SHEET.foldFrame);
        SHEET.foldFrame = requestAnimationFrame(() => SHEET.root && SHEET.root.contains(bar) && foldBar(bar));
      }
      if (entries.some((entry) => entry.target !== bar) && SHEET.root && !SHEET.drag) {
        SHEET.geo = null;
        sheetAim(!(SHEET.glide && SHEET.glide.frame));
      }
    });
    SHEET.watch.observe(bar);
    SHEET.watch.observe(table);
  }
  table.addEventListener('input', (event) => {
    const td = event.target.closest && event.target.closest('td[data-r]');
    if (!SHEET.typing) {
      sheetMark();
      SHEET.typing = true;
    }
    SHEET.geo = null;
    if (td && !td.dataset.merged && SHEET.grid.rows[Number(td.dataset.r)]) {
      sheetSay(Number(td.dataset.r), Number(td.dataset.c), joinFill(cellMd(td), td.dataset.fill || ''));
      sheetSoon();
      if (event.data && event.data.endsWith('$')) sheetTyped(td);
    } else sheetCommit();
  });
  table.addEventListener('beforeinput', (event) => {
    const td = event.target.closest('td[data-r]');
    const beside = td && /^delete(Content|Word)(Backward|Forward)$/.test(event.inputType) && !SHEET.picked.size ? sheetChipBy(td, event.inputType.endsWith('Backward')) : null;
    if (beside) {
      event.preventDefault();
      sheetPut(beside, []);
      return;
    }
    if (event.inputType !== 'historyUndo' && event.inputType !== 'historyRedo') return;
    event.preventDefault();
    sheetUndo(event.inputType === 'historyUndo');
  });
  table.addEventListener('keydown', sheetKeys);
  table.addEventListener('focusout', () => {
    if (SHEET.active && SHEET.range) SHEET.spot = sheetSpot();
    sheetFlush();
  });
  table.addEventListener('click', (event) => {
    const node = event.target.closest('.chip.math, .rlink');
    if (!node || SHEET.picked.size || event.shiftKey || !getSelection().isCollapsed) return;
    if (!node.classList.contains('rlink')) sheetMath(node);
    else if (event.ctrlKey || event.metaKey) flowLinkOpen(node.dataset.url);
    else flowLinkMenu(node);
  });
  table.addEventListener('focusin', (event) => {
    const td = event.target.closest('td[data-r]');
    if (!td) return;
    sheetBare(td);
    if (SHEET.active !== td) {
      SHEET.typing = false;
      if (SHEET.active && SHEET.active.isConnected && SHEET.active.classList.contains('bare')) {
        readSheet();
        sheetDress(SHEET.active, sheetFormat());
        SHEET.geo = null;
      }
      sheetRegroup(SHEET.active);
      if (SHEET.watch) {
        if (SHEET.active) SHEET.watch.unobserve(SHEET.active);
        SHEET.watch.observe(td);
      }
    }
    SHEET.active = td;
    if (!SHEET.picked.size) SHEET.anchor = [Number(td.dataset.r), Number(td.dataset.c)];
    paintPicked();
  });
  table.addEventListener('contextmenu', (event) => {
    const handle = event.target.closest('.row-handle, .col-handle');
    const td = event.target.closest('td[data-r]');
    if (!handle && !td) return;
    event.preventDefault();
    if (handle) lineMenu(handle.classList.contains('row-handle') ? 'row' : 'col', Number(handle.dataset.r || handle.dataset.c), handle);
    else {
      const spot = h('i', { class: 'sheet-spot', 'aria-hidden': 'true' });
      spot.style.cssText = `position:fixed;left:${event.clientX}px;top:${event.clientY}px;width:1px;height:1px`;
      document.body.append(spot);
      sheetCellMenu(td, spot);
      setTimeout(() => spot.remove(), 30000);
    }
  });
  table.addEventListener('pointerdown', sheetHandleDown);
  table.addEventListener('dblclick', (event) => {
    const hover = sheetHoverAt({ x: event.clientX, y: event.clientY, target: event.target });
    if (hover.edge <= 0) return;
    event.preventDefault();
    sheetFitColumn(hover.edge - 1);
  });
  table.addEventListener('mousedown', (event) => {
    const handle = event.target.closest('.row-handle, .col-handle, .corner');
    if (handle) {
      event.preventDefault();
      return;
    }
    const td = event.target.closest('td[data-r]');
    if (!td) return;
    if (event.button === 0 && SHEET.mode !== 'below' && !SHEET.touch) {
      const hover = sheetHoverAt({ x: event.clientX, y: event.clientY, target: event.target });
      if (hover.edge > 0) {
        event.preventDefault();
        sheetHoverShow(hover);
        sheetResize(event, hover.edge);
        return;
      }
    }
    const here = [Number(td.dataset.r), Number(td.dataset.c)];
    if (td.shown !== undefined && !event.shiftKey) sheetBareAt(td, event.clientX, event.clientY);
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
      SHEET.selecting = true;
      window.getSelection().removeAllRanges();
      pickRect(here, there);
    };
    const up = () => {
      if (host) host.draggable = true;
      table.removeEventListener('mouseover', over);
      window.removeEventListener('mouseup', up);
      if (!SHEET.selecting) return;
      SHEET.selecting = false;
      sheetPill();
    };
    table.addEventListener('mouseover', over);
    window.addEventListener('mouseup', up);
  });
  document.addEventListener('pointermove', sheetPointer, { passive: true });
  document.addEventListener('keydown', sheetLooseKeys, true);
  document.addEventListener('copy', sheetCopy, true);
  document.addEventListener('cut', sheetCopy, true);
  document.addEventListener('paste', sheetPaste, true);
  document.addEventListener('pointerout', sheetPointerOut, { passive: true });
  document.addEventListener('pointerdown', sheetPointerDown, { passive: true, capture: true });
  drawSheet();
  const again = Boolean(old && SHEET.mode === 'below');
  if (again) {
    SHEET.root.classList.add('again');
    SHEET.root.dataset.shown = '1';
    old.remove();
  }
  positionSheet();
  sheetCaption();
  const take = () => {
    window.removeEventListener('keydown', take, true);
    if (SHEET.take !== take) return;
    SHEET.take = null;
    if (SHEET.root) foldBar(SHEET.root.querySelector('.sheet-bar'));
    if (again || !SHEET.root || SHEET.root.contains(document.activeElement)) return;
    const click = SHEET.clickAt;
    const host = click && (click.host.isConnected ? click.host : document.querySelectorAll('.fb')[click.nth]);
    let td = null;
    if (host && Date.now() - click.t < 4000 && host.contains(SHEET.root)) {
      const box = host.getBoundingClientRect();
      const k = box.width / (host.offsetWidth || box.width || 1);
      td = sheetCellAt(box.left + click.x * k, box.top + click.y * k);
    }
    const fresh = SHEET.grid && SHEET.grid.rows && SHEET.grid.rows[0] && SHEET.grid.rows[0].every((value) => !String(value || '').trim());
    td = td || SHEET.root.querySelector(`td[data-r="${fresh ? 0 : 1}"][data-c="0"]`) || SHEET.root.querySelector('td[data-r]');
    if (!td) return;
    td.focus({ preventScroll: true });
    setTimeout(sheetGripHint, 900);
    const range = document.createRange();
    range.selectNodeContents(td);
    range.collapse(false);
    const chosen = window.getSelection();
    chosen.removeAllRanges();
    chosen.addRange(range);
  };
  SHEET.take = take;
  window.addEventListener('keydown', take, true);
  requestAnimationFrame(take);
}

function refreshSheet() {
  if (!SHEET.root || !S.panel) return;
  SHEET.grid = sheetRead(S.panel.model.body);
  drawSheet();
}

function closeSheet() {
  sheetFlush();
  if (SHEET.root && S.panel && SHEET.root.contains(document.activeElement)) readSheet();
  if (SHEET.drag && SHEET.drag.ghost) SHEET.drag.ghost.node.remove();
  if (SHEET.root) {
    if (sheetMenuOpen()) closeMenu();
    if (typeof flowSheetRoom === 'function') flowSheetRoom(SHEET.root.parentNode, 0);
    if (SHEET.mode !== 'below' && SHEET.root.offsetParent && SHEET.root.offsetParent === SHEET.root.parentNode) {
      const { offsetTop, offsetLeft, offsetWidth } = SHEET.root;
      [['position', 'absolute'], ['top', `${offsetTop}px`], ['left', `${offsetLeft}px`], ['width', `${offsetWidth}px`], ['margin', '0']].forEach(([name, value]) => SHEET.root.style.setProperty(name, value, 'important'));
    }
    conceal(SHEET.root, true);
    markEditing(null);
    document.querySelectorAll('#pages > .page.sheeting').forEach((page) => page.classList.remove('sheeting'));
  }
  if (SHEET.watch) SHEET.watch.disconnect();
  if (SHEET.steady) {
    clearTimeout(SHEET.steady);
    SHEET.steady = 0;
    const scroll = document.querySelector('#scroll');
    if (scroll) scroll.style.removeProperty('overflow-anchor');
  }
  if (SHEET.glide) cancelAnimationFrame(SHEET.glide.frame);
  cancelAnimationFrame(SHEET.foldFrame);
  cancelAnimationFrame(SHEET.hoverFrame);
  document.removeEventListener('pointermove', sheetPointer);
  document.removeEventListener('keydown', sheetLooseKeys, true);
  document.removeEventListener('copy', sheetCopy, true);
  document.removeEventListener('cut', sheetCopy, true);
  document.removeEventListener('paste', sheetPaste, true);
  document.removeEventListener('pointerout', sheetPointerOut);
  document.removeEventListener('pointerdown', sheetPointerDown, { capture: true });
  SHEET.watch = null;
  SHEET.take = null;
  SHEET.root = null;
  SHEET.tied = null;
  flowPaintSoon();
  SHEET.range = null;
  SHEET.picked = new Set();
  SHEET.active = null;
  SHEET.layer = null;
  SHEET.glide = null;
  SHEET.pill = null;
  SHEET.plus = [];
  SHEET.guide = null;
  SHEET.geo = null;
  SHEET.drag = null;
  SHEET.sizing = null;
  SHEET.selecting = false;
  SHEET.hoverFrame = 0;
}

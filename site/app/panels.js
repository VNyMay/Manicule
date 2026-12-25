const PLACES = { countries: [], regions: [], cities: [], loaded: false };
const openLayers = new WeakSet();
let moreOpen = false;

async function loadPlaces() {
  if (PLACES.loaded) return;
  try {
    const data = await (await fetch('/api/places')).json();
    PLACES.countries = data.countries || [];
    PLACES.regions = data.regions || [];
    PLACES.cities = data.cities || [];
    PLACES.loaded = true;
    if (S.panel && S.panel.range.kind === 'map') renderPanel();
  } catch (error) {
    PLACES.loaded = false;
  }
}

function textLine(label, model, key, { placeholder = '', delay = 700, stack = false } = {}) {
  const field = h('div', { class: 'field' }, wrapText(rowGet(model, key), (text) => {
    rowSet(model, key, text);
    commitPanel(delay);
  }, placeholder));
  return stack ? stackLine(label, field) : line(label, field);
}

function plainInput(value, onInput, placeholder = '') {
  const input = h('input', { type: 'text', spellcheck: 'false', placeholder });
  input.value = value;
  input.addEventListener('input', () => onInput(input.value));
  return h('div', { class: 'field' }, input);
}

function bodyArea(model, { label, placeholder = '', mono = false, rows = 7 }) {
  const area = h('textarea', { spellcheck: 'false', placeholder, rows, class: mono ? 'mono' : '' });
  area.value = model.body.join('\n');
  area.addEventListener('input', () => {
    model.body = area.value.split('\n');
    commitPanel(700);
  });
  return stackLine(label, area);
}

function yesNoLine(label, model, key, { defaultOn = false, title = '' } = {}) {
  const value = rowGet(model, key).toLowerCase();
  const on = value ? !['no', 'off', 'false', 'none'].includes(value) : defaultOn;
  return line(label, switchField(on, (checked) => {
    if (defaultOn) rowSet(model, key, checked ? '' : 'no');
    else rowSet(model, key, checked ? 'yes' : '');
    commitPanel(150);
  }, title));
}

const CAPTION_SIDE_ART = {
  above: '<path d="M6 4.5h12"/><rect x="4" y="9" width="16" height="11" rx="2"/>',
  below: '<rect x="4" y="4" width="16" height="11" rx="2"/><path d="M6 19.5h12"/>',
  left: '<path d="M3 6h4.5M3 10h4.5"/><rect x="11" y="4" width="10" height="16" rx="2"/>',
  right: '<rect x="3" y="4" width="10" height="16" rx="2"/><path d="M16.5 6h4.5M16.5 10h4.5"/>',
};

function captionSideNatural(model) {
  const whole = String((S.settings && S.settings['caption-side']) || '').toLowerCase();
  if (whole in CAPTION_SIDE_ART) return whole;
  return CAPTION_ABOVE.has(model.kind) ? 'above' : 'below';
}

function captionSideOf(model) {
  const given = rowGet(model, 'caption-side').toLowerCase();
  return given in CAPTION_SIDE_ART ? given : captionSideNatural(model);
}

function captionSides(model) {
  const sides = ['code', 'fence', 'run'].includes(model.kind) ? ['above', 'below'] : ['above', 'below', 'left', 'right'];
  const seg = segmented(sides.map((side) => ({
    value: side,
    title: prettyKey(side),
    label: `<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${CAPTION_SIDE_ART[side]}</svg>`,
  })), captionSideOf(model), (side) => {
    rowSet(model, 'caption-side', side === captionSideNatural(model) ? '' : side, S.panel && S.panel.range);
    commitPanel(150);
  });
  seg.classList.add('cap-sides');
  seg.querySelectorAll('button').forEach((button, index) => button.setAttribute('aria-label', prettyKey(sides[index])));
  return seg;
}

const CAPTION_LABEL_OFF = ['none', 'off', 'no', 'hide', 'hidden'];

function captionLabelled(model) {
  const given = rowGet(model, 'caption-label').toLowerCase();
  if (given) return !CAPTION_LABEL_OFF.includes(given);
  return !CAPTION_LABEL_OFF.includes(String((S.settings && S.settings['caption-label']) || '').toLowerCase());
}

function captionLabelWord(kind) {
  return ['table', 'pipetable'].includes(kind) ? 'Table' : ['code', 'fence', 'run'].includes(kind) ? 'Listing' : 'Figure';
}

function captionBuilt(model) {
  const here = S.panel && S.panel.range;
  const id = rowGet(model, 'id').trim();
  const labels = S.labels || {};
  if (id) return ['fig', 'tbl', 'code'].map((kind) => labels[`${kind}:${id}`]).find(Boolean) || '';
  if (!here || here.start === undefined) return '';
  const found = (S.unnamed || []).find((item) => item.line >= here.start && item.line <= here.end);
  return found && found.label ? found.label : '';
}

function captionNumber(model) {
  const here = S.panel && S.panel.range;
  const word = captionLabelWord(model.kind);
  if (!here || !Array.isArray(S.ranges)) return '';
  let count = 0;
  for (const range of S.ranges) {
    if (range.start >= here.start) break;
    if (captionLabelWord(range.kind) !== word || !captionable(range.kind)) continue;
    const other = captionModel(linesOf(range).join('\n'), range.kind);
    if (other && captionOn(other) && captionLabelled(other)) count += 1;
  }
  return String(count + 1);
}

function captionLabelChip(model, area) {
  const word = captionLabelWord(model.kind);
  let name = '';
  try {
    name = captionBuilt(model) || `${word} ${captionNumber(model)}`.trim();
  } catch (error) {
    name = word;
  }
  const text = h('span', { text: `${name}:` });
  const chip = h('button', { type: 'button', class: `cap-label${captionLabelled(model) ? ' on' : ''}`, title: 'Label' }, text);
  chip.setAttribute('aria-pressed', String(captionLabelled(model)));
  chip.addEventListener('mousedown', (event) => event.preventDefault());
  chip.addEventListener('click', () => {
    const next = !captionLabelled(model);
    const whole = !CAPTION_LABEL_OFF.includes(String((S.settings && S.settings['caption-label']) || '').toLowerCase());
    rowSet(model, 'caption-label', next === whole ? '' : next ? 'show' : 'none', S.panel && S.panel.range);
    chip.classList.toggle('on', next);
    chip.setAttribute('aria-pressed', String(next));
    commitPanel(150);
  });
  const seat = () => {
    const box = area.citeView || area;
    if (!box.isConnected || !box.clientWidth) return;
    const look = getComputedStyle(box);
    chip.style.font = `600 ${look.fontSize} / ${look.lineHeight} ${look.fontFamily}`;
    chip.style.setProperty('--cap-top', `${box.offsetTop + parseFloat(look.paddingTop) + parseFloat(look.borderTopWidth)}px`);
    chip.style.setProperty('--cap-left', `${box.offsetLeft + parseFloat(look.paddingLeft) + parseFloat(look.borderLeftWidth)}px`);
    const start = box.getBoundingClientRect().left + parseFloat(look.paddingLeft) + parseFloat(look.borderLeftWidth);
    const zoom = box.offsetWidth ? box.getBoundingClientRect().width / box.offsetWidth : 1;
    box.style.textIndent = `${Math.ceil((chip.getBoundingClientRect().right - start) / zoom) + 5}px`;
  };
  requestAnimationFrame(seat);
  new ResizeObserver(seat).observe(area);
  return chip;
}

function captionSection(model, { source = true } = {}) {
  const on = captionOn(model);
  const area = wrapText(on ? rowGet(model, 'caption') : '', (text) => {
    rowSet(model, 'caption', text);
    commitPanel(700);
  }, 'Caption');
  const field = stackLine('', h('div', { class: 'field cap-field' }, area, captionLabelChip(model, area)));
  field.classList.add('cap-text');
  field.hidden = !on;
  const sides = captionSides(model);
  const flip = switchField(on, (checked) => {
    if (!checked) rowSet(model, 'caption-side', '');
    captionTurn(model, checked, S.panel && S.panel.range);
    commitPanel(150);
    foldTo(field, checked);
    ctl.classList.toggle('on', checked);
    sides.inert = !checked;
    if (!checked) return;
    area.value = '';
    area.focus({ preventScroll: true });
  });
  const ctl = h('div', { class: `cap-ctl${on ? ' on' : ''}` }, sides, flip);
  sides.inert = !on;
  const toggle = line('Caption', ctl);
  toggle.classList.add('cap-switch');
  const from = source ? textLine('Source', model, 'source') : null;
  if (from && !rowGet(model, 'source')) from.dataset.rare = 'yes';
  return h('div', { class: 'sec cap-sec' }, toggle, field, from);
}

const MORE_OPTIONS = {
  figure: [{ key: 'alt', label: 'Alt text' }],
  table: [
    { key: 'note', label: 'Note below' },
    { key: 'thousands', label: 'Thousands separators', type: 'y' },
    { key: 'split', label: 'Split across pages', type: 'y' },
  ],
  chart: [
    { key: 'xlog', label: 'Log scale on X', type: 'y' },
    { key: 'ylog', label: 'Log scale on Y', type: 'y' },
    { key: 'xmin', label: 'X from', type: 'n' },
    { key: 'xmax', label: 'X to', type: 'n' },
    { key: 'ymin', label: 'Y from', type: 'n' },
    { key: 'ymax', label: 'Y to', type: 'n' },
  ],
  map: [
    { key: 'units', label: 'Scale units', type: [{ value: '', label: 'Kilometres' }, { value: 'mi', label: 'Miles' }] },
    { key: 'alt', label: 'Alt text' },
  ],
  code: [
    { key: 'name', label: 'File name' },
    { key: 'start', label: 'First line number', type: 'n' },
  ],
  fence: [{ key: 'name', label: 'File name' }],
};

function numberLine(label, model, key, range) {
  const input = h('input', { type: 'number', step: 'any', inputmode: 'decimal', 'aria-label': label });
  input.value = rowGet(model, key);
  input.addEventListener('input', () => {
    const value = input.value.trim();
    if (value !== '' && !Number.isFinite(Number(value))) return;
    rowSet(model, key, value, range);
    commitPanel(500);
  });
  return line(label, h('div', { class: 'field' }, input));
}

function optionLine(model, option, range) {
  if (option.type === 'y') return yesNoLine(option.label, model, option.key);
  if (option.type === 'n') return numberLine(option.label, model, option.key, range);
  if (Array.isArray(option.type)) {
    return line(option.label, h('div', { class: 'field' }, dropdown({
      choices: option.type,
      value: rowGet(model, option.key),
      onPick: (value) => {
        rowSet(model, option.key, value, range);
        commitPanel(150);
      },
    })));
  }
  return textLine(option.label, model, option.key, { placeholder: option.placeholder || '' });
}

function moreSection(body, model, kind, shown) {
  const name = { pipetable: 'table', image: 'figure' }[kind] || kind;
  const list = (MORE_OPTIONS[name] || []).filter((option) => !shown.includes(option.key));
  if (!list.length) return;
  const holder = h('div', { class: 'more' });
  const content = h('div', { class: 'more-body' }, ...list.map((option) => optionLine(model, option, S.panel && S.panel.range)));
  content.hidden = !moreOpen;
  const head = h('button', {
    type: 'button',
    class: `list-row more-head${moreOpen ? ' open' : ''}`,
    html: `<span>More options</span>${icon('chevron', 16)}`,
    onclick: () => {
      moreOpen = !moreOpen;
      foldTo(content, moreOpen);
      head.classList.toggle('open', moreOpen);
    },
  });
  holder.append(head, content);
  body.append(holder);
}

function moreFlat(holder) {
  const head = holder.querySelector(':scope > .more-head');
  const content = holder.querySelector(':scope > .more-body');
  if (head) head.remove();
  if (content) content.hidden = false;
}

function onTab(node, tab) {
  node.dataset.tab = tab;
  return node;
}

function imagePanel(model, body, range) {
  body.append(
    section('Image', fileChooser({
      value: rowGet(model, 'src'),
      accept: 'image/*',
      onPick: (path) => {
        rowSet(model, 'src', path);
        commitPanel(150);
        renderPanel();
      },
    })),
    section(null, yesNoLine('Border', model, 'border')),
    captionSection(model),
    layoutSection(model, 'figure', range),
  );
  moreSection(body, model, 'figure', ['src', 'caption', 'source', 'border', 'width', 'align', 'wrap']);
}

function tableCsvRows(text, sep) {
  const rows = [];
  let row = [];
  let cell = '';
  let quoted = false;
  for (let i = 0; i < text.length; i += 1) {
    const char = text[i];
    if (quoted) {
      if (char === '"' && text[i + 1] === '"') {
        cell += '"';
        i += 1;
      } else if (char === '"') quoted = false;
      else cell += char;
    } else if (char === '"' && !cell.trim()) {
      quoted = true;
      cell = '';
    } else if (char === sep) {
      row.push(cell.trim());
      cell = '';
    } else if (char === '\n' || char === '\r') {
      if (char === '\r' && text[i + 1] === '\n') i += 1;
      row.push(cell.trim());
      if (row.some(Boolean)) rows.push(row);
      row = [];
      cell = '';
    } else cell += char;
  }
  row.push(cell.trim());
  if (row.some(Boolean)) rows.push(row);
  return rows.map((items) => items.map((item) => item.replace(/\|/g, '/').replace(/\s+/g, ' ')));
}

function panelGrid(model, range) {
  const grid = parseGrid(model.body);
  const save = () => {
    model.body = serializeGrid(grid);
    commitPanel(600);
    if (typeof refreshSheet === 'function' && typeof SHEET !== 'undefined' && SHEET.range === range) refreshSheet();
  };
  const open = () => dataDialog('Data', () => gridEditor(grid, save, { full: true }), { wide: true, onClose: () => {
    if (S.panel && S.panel.model === model) renderPanel();
  } });
  return gridEditor(grid, save, { onWide: open });
}

function dataFileChooser(model, range) {
  const src = rowGet(model, 'src');
  const chooser = fileChooser({
    value: src,
    accept: '.csv,.tsv,.xlsx,.json',
    onPick: (path) => {
      rowSet(model, 'src', path);
      commitPanel(150);
      renderPanel();
    },
  });
  const edit = fileUrl(src) && (range.kind !== 'chart' || /\.(csv|tsv|txt)$/i.test(src))
    ? h('button', { type: 'button', class: 'pill ghost small table-edit-data', html: `${icon('table', 15)}<span>Edit data</span>`, onclick: () => tableEditData(model, range) })
    : null;
  const tools = chooser.querySelector('.chooser-text');
  if (edit && tools) {
    chooser.querySelector('.thumb').remove();
    tools.append(edit);
  }
  return chooser;
}

function tableSet(model, key, value, range, delay = 150) {
  const live = SHEET.root && SHEET.mode === 'over';
  if (live) sheetCommit(delay);
  rowSet(model, key, value, range);
  commitPanel(delay);
  if (live) refreshSheet();
}

function decimalsLine(model, range) {
  const spec = rowGet(model, 'decimals').trim();
  const { rows } = rowGet(model, 'src') ? { rows: [] } : sheetRead(model.body);
  const head = rows[0] || [];
  const places = head.length ? sheetPlaces(model, 'decimals', head) : { all: /^\d+$/.test(spec) ? Number(spec) : null, cols: new Map(), rest: spec && !/^\d+$/.test(spec) ? [spec] : [] };
  if (!head.length && places.rest.length) return line('Decimal places', plainInput(spec, (value) => {
    rowSet(model, 'decimals', value, range);
    commitPanel(500);
  }));
  const columns = head.map((_, c) => c).filter((c) => rows.slice(1).some((row) => sheetNumber(row[c]) !== null));
  const key = range.uid || String(range.start);
  let at = S.decimalsAt && S.decimalsAt.key === key && columns.includes(S.decimalsAt.at) ? S.decimalsAt.at : -1;
  const now = () => (at < 0 ? places.all : places.cols.has(at) ? places.cols.get(at) : null);
  const input = h('input', { type: 'number', min: 0, max: 20, step: 1, class: 'num', placeholder: 'Auto', 'aria-label': 'Decimal places' });
  const paint = () => {
    const value = now();
    input.value = value === null ? '' : value;
    input.placeholder = at >= 0 && places.all !== null ? String(places.all) : 'Auto';
  };
  input.addEventListener('input', () => {
    if (input.value === '' && input.validity.badInput) return;
    const value = input.value === '' ? null : Math.max(0, Math.min(20, Math.round(Number(input.value))));
    if (at < 0) places.all = value;
    else if (value === null) places.cols.delete(at);
    else places.cols.set(at, value);
    const parts = [...(places.all === null ? [] : [String(places.all)]), ...[...places.cols].sort((a, b) => a[0] - b[0]).map(([c, digits]) => `#${c + 1}=${digits}`)];
    tableSet(model, 'decimals', parts.join(', '), range, 250);
  });
  paint();
  if (columns.length < 2) return line('Decimal places', input);
  const pick = dropdown({
    choices: [{ value: -1, label: 'All columns' }, ...columns.map((c) => ({ value: c, label: h('i', { text: inlinePlain(splitFill(head[c]).text) || `Column ${colLetter(c)}` }).innerHTML }))],
    value: at,
    className: 'places-col',
    onPick: (value) => {
      at = value;
      S.decimalsAt = { key, at };
      paint();
    },
  });
  return line('Decimal places', h('div', { class: 'places' }, pick, input));
}

function tablePanel(model, body, range) {
  const src = rowGet(model, 'src');
  const looks = [
    { value: 'classic', label: 'Classic', art: LOOK_ART.classic },
    { value: 'grid', label: 'Grid', art: LOOK_ART.grid },
    { value: 'striped', label: 'Striped', art: LOOK_ART.striped },
    { value: 'minimal', label: 'Minimal', art: LOOK_ART.minimal },
    { value: 'grouped', label: 'Grouped', title: 'Rows grouped by the first column', art: LOOK_ART.grouped },
  ];
  if (src) body.append(section('Data', dataFileChooser(model, range)));
  body.append(onTab(section(
    'Look',
    cards(looks, rowGet(model, 'group').trim() ? 'grouped' : rowGet(model, 'style') || 'classic', (value) => {
      const live = SHEET.root && SHEET.mode === 'over';
      if (live) sheetCommit(150);
      if (value !== 'grouped' || !rowGet(model, 'group').trim()) rowSet(model, 'group', value === 'grouped' ? '#1' : '', range);
      rowSet(model, 'style', ['classic', 'grouped'].includes(value) ? '' : value, range);
      commitPanel(150);
      if (live) refreshSheet();
    }, 5),
    yesNoLine('Header row', model, 'header', { defaultOn: true }),
    src ? null : line('Data', h('button', { type: 'button', class: 'pill ghost small table-from-file', html: `${icon('upload', 15)}<span>From a file</span>`, onclick: () => tableFill(range) })),
  ), 'content'));
  const align = rowGet(model, 'align');
  const alignChoices = [
    { value: '', label: 'Auto', title: 'Numbers right, text left' },
    { value: 'left', icon: 'alignLeft', title: 'Left' },
    { value: 'center', icon: 'alignCenter', title: 'Centre' },
    { value: 'right', icon: 'alignRight', title: 'Right' },
  ];
  body.append(
    onTab(section(
      'Options',
      yesNoLine('Total row', model, 'total'),
      stackLine('Number alignment', /\s/.test(align.trim()) ? plainInput(align, (value) => {
        rowSet(model, 'align', value, range);
        commitPanel(500);
      }) : segmented(alignChoices, align, (value) => {
        rowSet(model, 'align', value, range);
        commitPanel(150);
      })),
      decimalsLine(model, range),
      line('Space long decimals', switchField(parseInt(rowGet(model, 'group-digits'), 10) > 0, (on) => {
        tableSet(model, 'group-digits', on ? '5' : '', range);
      })),
      stackLine('Size', segmented([
        { value: '', label: 'Normal' },
        { value: 'small', label: 'Small' },
        { value: 'tiny', label: 'Tiny' },
      ], rowGet(model, 'size'), (value) => {
        rowSet(model, 'size', value, range);
        commitPanel(150);
      })),
      yesNoLine('Swap rows and columns', model, 'transpose'),
    ), 'more'),
    captionSection(model),
    layoutSection(model, 'table', range),
  );
  moreSection(body, model, 'table', ['src', 'style', 'header', 'total', 'transpose', 'decimals', 'align', 'size', 'width', 'place', 'wrap', 'caption', 'source']);
}

function bodyHeader(model) {
  const first = model.body.find((item) => item.trim());
  if (!first) return [];
  return parseGrid([first]).rows[0];
}

function columnsOf(header) {
  return header.map((name, at) => ({ value: name || String(at + 1), label: name || `Column ${colLetter(at)}` }));
}

function columnValue(columns, name) {
  if (columns.some((column) => column.value === name)) return name;
  const column = /^\d+$/.test(name) && columns[Number(name) - 1];
  return column ? column.value : name;
}

function yPicker(model, columns, xcol) {
  const current = rowGet(model, 'y');
  const shown = columns.filter((column) => column.value !== xcol);
  const names = shown.map((column) => column.value);
  if (/=/.test(current) || !names.length) return plainInput(current, (value) => {
    rowSet(model, 'y', value);
    commitPanel(500);
  });
  const picked = current ? current.split(',').map((part) => columnValue(columns, part.trim())).filter(Boolean) : [];
  const box = h('div', { class: 'chips wide' });
  shown.forEach(({ value: name, label }) => {
    const on = picked.length ? picked.includes(name) : true;
    box.append(h('button', {
      type: 'button',
      class: `pill soft small chip${on ? ' on' : ''}`,
      text: label,
      onclick: () => {
        let next = picked.length ? picked.slice() : names.slice();
        next = next.includes(name) ? next.filter((item) => item !== name) : [...next, name];
        if (!next.length) return;
        rowSet(model, 'y', next.length === names.length ? '' : next.join(', '));
        commitPanel(250);
        renderPanel();
      },
    }));
  });
  return box;
}

function errorBarLine(label, model, key, src) {
  const field = h('div', { class: 'field err-field' });
  let want = null;
  const paint = (header, fresh = false) => {
    const value = rowGet(model, key).trim();
    const amount = /^\d*\.?\d+\s*%?$/.test(value);
    const mode = want ?? (!value ? '' : amount ? (value.endsWith('%') ? '%' : '#') : `col:${value}`);
    const choices = [{ value: '', label: 'None' }, ...header.map((name) => ({ value: `col:${name}`, label: name })), { value: '#', label: 'Same for every point' }, { value: '%', label: 'Percent of each value' }];
    if (mode.startsWith('col:') && !header.includes(mode.slice(4))) choices.splice(1, 0, { value: mode, label: mode.slice(4) });
    const pick = dropdown({
      choices,
      value: mode,
      onPick: (next) => {
        want = next === '#' || next === '%' ? next : null;
        rowSet(model, key, next.startsWith('col:') ? next.slice(4) : '');
        commitPanel(200);
        paint(header, true);
        const input = field.querySelector('.err-amount input');
        if (input) input.focus();
      },
    });
    const parts = [pick];
    if (mode === '#' || mode === '%') {
      const input = h('input', { type: 'text', inputmode: 'decimal', spellcheck: 'false', autocomplete: 'off', placeholder: mode === '%' ? '5' : '0.1', 'aria-label': label });
      input.value = amount ? value.replace('%', '').trim() : '';
      input.addEventListener('input', () => {
        const number = input.value.trim().replace(',', '.');
        want = mode;
        rowSet(model, key, /^\d*\.?\d+$/.test(number) ? `${number}${mode === '%' ? '%' : ''}` : '');
        commitPanel(500);
      });
      parts.push(h('span', { class: `err-amount${fresh ? ' fresh' : ''}` }, input, mode === '%' ? h('span', { class: 'unit-note', text: '%' }) : null));
    }
    field.replaceChildren(...parts);
  };
  if (src) {
    paint([]);
    headerOf(src).then((header) => {
      if (header.length) paint(header);
    });
  } else paint(bodyHeader(model).filter(Boolean));
  return line(label, field);
}

function chartPanel(model, body, range) {
  const type = rowGet(model, 'type') || 'line';
  const types = ['line', 'scatter', 'bar', 'hbar', 'hist', 'pie', 'donut', 'function'].map((value) => ({
    value,
    label: { hbar: 'Sideways', hist: 'Histogram', function: 'Formula' }[value] || value.charAt(0).toUpperCase() + value.slice(1),
    art: CHART_ART[value],
  }));
  const typeSection = onTab(section('Type', cards(types, type, (value) => {
    rowSet(model, 'type', value === 'line' ? '' : value);
    if (value === 'function' && !model.rows.some((row) => row.key === 'f')) model.rows.push({ key: 'f', value: 'x^2' });
    commitPanel(150);
    renderPanel();
    if (typeof openSheet === 'function') openSheet(S.panel.range);
  }, 4)), 'content');
  const src = rowGet(model, 'src');
  const xAxis = [];
  if (type === 'function') {
    const formulas = model.rows.filter((row) => row.key === 'f');
    const list = h('div', { class: 'stackcol' });
    formulas.forEach((row) => {
      list.append(h(
        'div',
        { class: 'inline-row' },
        plainInput(row.value, (value) => {
          row.value = value;
          commitPanel(700);
        }, 'sin(x)'),
        h('button', { type: 'button', class: 'round small danger', html: icon('close', 13), title: 'Remove formula', onclick: () => {
          model.rows.splice(model.rows.indexOf(row), 1);
          commitPanel(250);
          renderPanel();
        } }),
      ));
    });
    list.append(h('button', { type: 'button', class: 'pill ghost small', html: `${icon('plus', 14)}<span>Formula</span>`, onclick: () => {
      model.rows.push({ key: 'f', value: 'x^2' });
      commitPanel(250);
      renderPanel();
    } }));
    body.append(section('Formulas', list), typeSection, section(null, textLine('Range of x', model, 'domain', { placeholder: '-6..6' })));
  } else {
    const dataBody = [];
    if (src) dataBody.push(dataFileChooser(model, range));
    else if (model.body.some((item) => item.trim())) {
      if (document.documentElement.classList.contains('phone')) dataBody.push(panelGrid(model, range));
    } else {
      dataBody.push(h('div', { class: 'inline-row' },
        fileChooser({ value: '', accept: '.csv,.tsv,.xlsx,.json', label: 'Choose data file', onPick: (path) => {
          rowSet(model, 'src', path);
          commitPanel(150);
          renderPanel();
        } }),
        h('button', { type: 'button', class: 'pill ghost small', html: `${icon('table', 14)}<span>Type data</span>`, onclick: () => {
          model.body = ['|  |  |', '|---|---|', '|  |  |', '|  |  |', '|  |  |'];
          commitPanel(250);
          renderPanel();
          if (typeof openSheet === 'function') openSheet(S.panel.range);
        } }),
      ));
    }
    const holder = h('div', { class: 'stackcol' });
    const across = h('div', { class: 'stackcol' });
    if (dataBody.length && !src && model.body.some((item) => item.trim())) body.append(h('div', { class: 'sec data-sec', 'aria-label': 'Data' }, ...dataBody));
    else if (dataBody.length) body.append(section('Data', ...dataBody));
    body.append(typeSection, holder);
    xAxis.push(across);
    const paint = (header) => {
      const columns = columnsOf(header);
      const xcol = columnValue(columns, rowGet(model, 'x').trim());
      const xField = header.length
        ? dropdown({
          choices: [{ value: '', label: 'First column' }, ...columns],
          value: xcol,
          onPick: (value) => {
            rowSet(model, 'x', value);
            commitPanel(250);
            renderPanel();
          },
        })
        : plainInput(xcol, (value) => {
          rowSet(model, 'x', value);
          commitPanel(500);
        });
      across.replaceChildren(line('X axis', h('div', { class: 'field' }, xField)));
      holder.replaceChildren(...(header.length === 2 && !rowGet(model, 'y') ? [] : [stackLine('Values', yPicker(model, columns, xcol || (columns[0] || {}).value))]));
    };
    if (src) {
      paint([]);
      headerOf(src, true).then((header) => {
        if (header.length) paint(header);
      });
    } else paint(bodyHeader(model));
  }
  const legend = rowGet(model, 'legend');
  const showValues = ['bar', 'hbar', 'hist'].includes(type);
  const titles = [
    textLine('X title', model, 'xlabel'),
    textLine('Y title', model, 'ylabel'),
  ];
  const show = [
    yesNoLine('Grid lines', model, 'grid', { defaultOn: true }),
    stackLine('Legend', segmented([
      { value: '', label: 'Auto' },
      { value: 'show', label: 'Show' },
      { value: 'none', label: 'Hide' },
    ], legend, (value) => {
      rowSet(model, 'legend', value);
      commitPanel(150);
    })),
  ];
  if (showValues) show.push(yesNoLine('Value labels', model, 'labels'));
  if (type === 'pie' || type === 'donut') {
    show.push(stackLine('Labels', segmented([
      { value: '', label: 'Percent' },
      { value: 'value', label: 'Value' },
    ], rowGet(model, 'labels'), (value) => {
      rowSet(model, 'labels', value);
      commitPanel(150);
    })));
  }
  const xy = ['', 'line', 'scatter'].includes(type);
  const science = [];
  if (xy || type === 'bar' || type === 'hbar') science.push(errorBarLine('Error bars', model, 'yerr', src));
  if (xy) science.push(errorBarLine('Sideways error bars', model, 'xerr', src), yesNoLine('Best-fit line', model, 'trendline'));
  body.append(
    onTab(section('Labels', ...titles), 'content'),
    captionSection(model),
    onTab(section('Show', ...xAxis, ...show), 'more'),
    ...(science.length ? [section('Uncertainty', ...science)] : []),
    section('Shape', segmented([
      { value: '', label: 'Auto' },
      { value: '16:9', label: 'Wide' },
      { value: '4:3', label: 'Standard' },
      { value: '1:1', label: 'Square' },
    ], rowGet(model, 'ratio'), (value) => {
      rowSet(model, 'ratio', value);
      commitPanel(150);
    })),
    layoutSection(model, 'chart', range),
  );
  moreSection(body, model, 'chart', ['type', 'src', 'x', 'y', 'xlabel', 'ylabel', 'grid', 'legend', 'labels', 'yerr', 'xerr', 'trendline', 'f', 'domain', 'ratio', 'width', 'align', 'wrap', 'caption', 'source']);
}

const SHAPES = ['circle', 'square', 'triangle', 'diamond', 'star', 'cross'];
const LABEL_SIDES = [
  { value: '', label: 'Automatic' },
  { value: 'left', label: 'Left' },
  { value: 'right', label: 'Right' },
  { value: 'top', label: 'Above' },
  { value: 'bottom', label: 'Below' },
  { value: 'none', label: 'Hidden' },
];
const METHODS = [
  { value: '', label: 'Equal count' },
  { value: 'equal', label: 'Equal steps' },
  { value: 'jenks', label: 'Natural breaks' },
  { value: 'log', label: 'Logarithmic' },
];
const PALETTES = [
  { value: '', label: 'Document', art: ['#eef3f7', '#1f4e79'] },
  { value: 'blues', label: 'Blues', art: ['#eff3ff', '#08519c'] },
  { value: 'greens', label: 'Greens', art: ['#edf8e9', '#006d2c'] },
  { value: 'oranges', label: 'Oranges', art: ['#feedde', '#a63603'] },
  { value: 'reds', label: 'Reds', art: ['#fee5d9', '#a50f15'] },
  { value: 'purples', label: 'Purples', art: ['#f2f0f7', '#54278f'] },
  { value: 'greys', label: 'Greys', art: ['#f7f7f7', '#252525'] },
  { value: 'blue-green', label: 'Teal', art: ['#ffffcc', '#0c2c84'] },
  { value: 'heat', label: 'Heat', art: ['#ffffb2', '#bd0026'] },
  { value: 'red-blue', label: 'Red-blue', art: ['#b2182b', '#2166ac'] },
  { value: 'red-green', label: 'Red-green', art: ['#d73027', '#1a9850'] },
  { value: 'brown-teal', label: 'Brown-teal', art: ['#8c510a', '#01665e'] },
  { value: 'orange-purple', label: 'Orange-purple', art: ['#b35806', '#542788'] },
];
const LAYER_TYPES = {
  point: { name: 'Marker', icon: 'pin' },
  points: { name: 'Markers from a table', icon: 'table' },
  route: { name: 'Route', icon: 'route' },
  line: { name: 'Line', icon: 'minus' },
  area: { name: 'Study area', icon: 'area' },
  circle: { name: 'Radius circle', icon: 'circleIcon' },
  label: { name: 'Text label', icon: 'textIcon' },
  shade: { name: 'Colour by data', icon: 'shade' },
  highlight: { name: 'Highlight countries', icon: 'highlight' },
  flows: { name: 'Flow arrows', icon: 'flows' },
  geojson: { name: 'Shapes file', icon: 'shapes' },
};
const LAYER_KEYS = Object.keys(LAYER_TYPES);
const LAYER_STARTS = {
  route: (at) => `${at(0.3, 0.6)} -> ${at(0.7, 0.4)}`,
  line: (at) => `${at(0.3, 0.6)}; ${at(0.7, 0.4)}`,
  area: (at) => `${at(0.4, 0.35)}; ${at(0.62, 0.4)}; ${at(0.6, 0.62)}; ${at(0.38, 0.58)} | Study area`,
  circle: (at) => `${at(0.5, 0.5)} | 50 km`,
  label: (at) => `${at(0.5, 0.4)} | Text`,
  highlight: (at, model) => `${rowGet(model, 'focus').split(',')[0].trim() || 'Egypt'} | color=#c0392b`,
};
const FILE_LAYERS = { points: 'classes=5', shade: 'classes=5', flows: '', geojson: '' };

function splitFields(text) {
  const parts = [];
  let current = '';
  let quote = '';
  for (let i = 0; i < text.length; i += 1) {
    const c = text[i];
    if (quote) {
      if (c === quote) quote = '';
      current += c;
    } else if ((c === '"' || c === "'") && text[i - 1] === '=') {
      quote = c;
      current += c;
    } else if (c === '|') {
      parts.push(current);
      current = '';
    } else current += c;
  }
  parts.push(current);
  return parts.map((part) => part.trim());
}

const PAIR = /([A-Za-z][\w-]*)=("[^"]*"|'[^']*'|[^\s"']+)/g;

function parseLayer(kind, value) {
  const parts = splitFields(value);
  let target = parts[0];
  const fields = [];
  const style = [];
  const take = (part) => {
    for (const match of part.matchAll(PAIR)) style.push([match[1].toLowerCase().replace(/_/g, '-'), match[2].replace(/^["']|["']$/g, '')]);
    return part.replace(PAIR, '').trim();
  };
  if (['shade', 'points', 'flows'].includes(kind) && /[A-Za-z][\w-]*=/.test(target)) target = take(target);
  parts.slice(1).forEach((part) => {
    const rest = take(part);
    if (rest) fields.push(rest);
  });
  return { kind, target, fields, style };
}

function serializeLayer(layer) {
  const parts = [layer.target, ...layer.fields];
  if (layer.style.length) parts.push(layer.style.map(([key, value]) => (/\s/.test(value) || value === '' ? `${key}="${value}"` : `${key}=${value}`)).join(' '));
  return parts.filter((part, index) => index === 0 || part !== '').join(' | ');
}

const styleGet = (layer, key, fallback = '') => {
  const hit = layer.style.find((pair) => pair[0] === key);
  return hit ? hit[1] : fallback;
};

function styleSet(layer, key, value) {
  const index = layer.style.findIndex((pair) => pair[0] === key);
  if (value === '' || value === null || value === undefined) {
    if (index >= 0) layer.style.splice(index, 1);
  } else if (index >= 0) layer.style[index][1] = String(value);
  else layer.style.push([key, String(value)]);
}

function shapeIcons() {
  return SHAPES.map((shape) => ({ value: shape, icon: `shape${shape.charAt(0).toUpperCase()}${shape.slice(1)}`, title: shape.charAt(0).toUpperCase() + shape.slice(1) }));
}

function mapShown() {
  const range = S.panel && S.panel.range;
  const host = range && typeof flowDomFor === 'function' ? flowDomFor(range.uid) : null;
  if (!host) return null;
  const piece = [...host.querySelectorAll('.fb-map')].find((node) => node.mapFrame);
  if (piece) {
    const { x, y, w, h: tall, left, top, scale, grid } = piece.mapFrame;
    const box = piece.getBoundingClientRect();
    const k = (scale * box.width) / parseFloat(piece.style.width);
    return { host, left: box.left + (x - left) * k, top: box.top + (y - top) * k, width: w * k, height: tall * k, grid: mapGrid(piece, grid) };
  }
  const svg = host.querySelector('svg[data-geo]');
  if (!svg || !svg.dataset.geo) return null;
  const box = svg.getBoundingClientRect();
  const grid = mapGrid(svg, svg.dataset.geo);
  return { host, left: box.left, top: box.top, width: box.width, height: (box.width * grid.height) / grid.width, grid };
}

function mapGrid(node, whole) {
  if (node.mapGrid) return node.mapGrid;
  const [size, text] = whole.split(':');
  const [cols, rows, width, height] = size.split(',').map(Number);
  const spots = text.split(';').map((pair) => (pair ? pair.split(',').map(Number) : null));
  node.mapGrid = { cols, rows, width, height, spots };
  return node.mapGrid;
}

function mapSpot(grid, across, down) {
  if (across < 0 || down < 0 || across > 1 || down > 1) return '';
  const x = across * grid.cols;
  const y = down * grid.rows;
  const c = Math.min(grid.cols - 1, Math.floor(x));
  const r = Math.min(grid.rows - 1, Math.floor(y));
  const corner = (dc, dr) => grid.spots[(r + dr) * (grid.cols + 1) + c + dc];
  const four = [corner(0, 0), corner(1, 0), corner(0, 1), corner(1, 1)];
  if (four.some((spot) => !spot)) return '';
  const [a, b, d, e] = four.map(([lon, lat]) => [lon - four[0][0] > 180 ? lon - 360 : lon - four[0][0] < -180 ? lon + 360 : lon, lat]);
  const mix = (at) => (a[at] * (1 - (x - c)) + b[at] * (x - c)) * (1 - (y - r)) + (d[at] * (1 - (x - c)) + e[at] * (x - c)) * (y - r);
  const lon = ((mix(0) + 540) % 360) - 180;
  const digits = Math.abs(b[0] - a[0]) < 0.4 ? 4 : Math.abs(b[0] - a[0]) < 4 ? 3 : 2;
  return `${Number(mix(1).toFixed(digits))}, ${Number(lon.toFixed(digits))}`;
}

function mapPress(event) {
  const input = document.activeElement;
  if (!input || !input.matches || !input.matches('#panel .place-in')) return;
  const shown = mapShown();
  if (!shown || !shown.host.contains(event.target) || event.target.closest('button, .fb-bar')) return;
  const spot = mapSpot(shown.grid, (event.clientX - shown.left) / shown.width, (event.clientY - shown.top) / shown.height);
  event.preventDefault();
  event.stopPropagation();
  if (!spot || event.type !== 'pointerdown') return;
  input.value = spot;
  input.dispatchEvent(new Event('input', { bubbles: true }));
  const next = input.closest('.rw-row') && input.closest('.rw-row').querySelector('.rw-in:not(.place-in)');
  if (next) next.focus();
}

['pointerdown', 'mousedown', 'click'].forEach((name) => document.addEventListener(name, mapPress, true));
document.addEventListener('focusin', (event) => document.documentElement.classList.toggle('map-aim', Boolean(event.target.matches && event.target.matches('#panel .place-in'))));
document.addEventListener('focusout', () => document.documentElement.classList.remove('map-aim'));

function placeMatches(text) {
  const words = text.trim().toLowerCase();
  if (words.length < 2) return [];
  const all = [...PLACES.cities, ...PLACES.countries];
  const starts = all.filter((name) => name.toLowerCase().startsWith(words));
  return starts.length > 7 ? starts.slice(0, 8) : [...starts, ...all.filter((name) => name.toLowerCase().includes(` ${words}`))].slice(0, 8);
}

function placeInput(value, onInput, name = 'Place') {
  const list = h('datalist', { id: `places-${placeInput.count = (placeInput.count || 0) + 1}` });
  const input = h('input', { type: 'text', class: 'rw-in place-in', spellcheck: 'false', autocomplete: 'off', list: list.id, placeholder: 'Search or click the map', 'aria-label': name });
  input.value = value;
  input.addEventListener('input', () => {
    list.replaceChildren(...placeMatches(input.value).map((text) => h('option', { value: text })));
    onInput(input.value);
  });
  return h('div', { class: 'place-field' }, input, list);
}

function placeCell(item, field, ctx) {
  const cell = placeInput(item[field.key] || '', (value) => {
    item[field.key] = value;
    ctx.changed(false);
  }, field.label);
  cell.querySelector('input').dataset.k = field.key;
  return cell;
}

const MARK_LAYERS = new WeakMap();

function markCell(item, field, ctx) {
  const layer = () => {
    if (!MARK_LAYERS.has(item)) MARK_LAYERS.set(item, { layer: { kind: 'point', target: '', fields: [], style: [] }, row: null });
    return MARK_LAYERS.get(item).layer;
  };
  const button = h('button', { type: 'button', class: 'mark-look', title: 'Marker style', 'aria-label': 'Marker style' });
  const paint = () => {
    const shape = styleGet(layer(), 'shape', 'circle');
    button.innerHTML = icon(`shape${shape.charAt(0).toUpperCase()}${shape.slice(1)}`, 14);
    button.style.color = styleGet(layer(), 'color') || '#c0392b';
  };
  const put = (key, value) => {
    styleSet(layer(), key, value);
    paint();
    ctx.changed(false);
  };
  button.addEventListener('click', () => {
    const row = button.closest('.rw-row');
    const old = row.querySelector('.mark-tools');
    if (old) {
      growOut(old, () => old.remove());
      return;
    }
    const tools = h('div', { class: 'mark-tools' },
      colourPicker(styleGet(layer(), 'color'), (value) => put('color', value)),
      segmented(shapeIcons(), styleGet(layer(), 'shape', 'circle'), (value) => put('shape', value === 'circle' ? '' : value)),
      line('Size', slider({ min: 3, max: 14, value: Number(styleGet(layer(), 'size', 5)), onInput: (value) => put('size', value) })),
      line('Label', dropdown({ choices: LABEL_SIDES, value: styleGet(layer(), 'label'), onPick: (value) => put('label', value) })));
    row.append(tools);
    growIn(tools);
  });
  paint();
  return button;
}

const MARK_SPEC = {
  types: { item: { fields: [{ key: 'look', kind: 'mark', size: 'xs' }, { key: 'target', label: 'Place', kind: 'place', grow: 1 }, { key: 'name', label: 'Label', placeholder: 'Label', grow: 1 }] } },
  add: [{ type: 'item', label: 'Marker' }],
  blank: () => ({ type: 'item', target: '', name: '' }),
};

function mapMarkers(model) {
  const items = model.rows.filter((row) => row.key === 'point').map((row) => {
    const layer = parseLayer('point', row.value);
    const item = { type: 'item', target: layer.target, name: layer.fields[0] || '' };
    MARK_LAYERS.set(item, { layer, row, was: serializeLayer(layer) });
    return item;
  });
  return rowsEditor({ items, spec: MARK_SPEC, model, onChange: (structural) => {
    const rows = items.filter((item) => item.target.trim()).map((item) => {
      if (!MARK_LAYERS.has(item)) MARK_LAYERS.set(item, { layer: { kind: 'point', target: '', fields: [], style: [] }, row: null });
      const held = MARK_LAYERS.get(item);
      held.layer.target = item.target.replace(/\|/g, ' ').trim();
      held.layer.fields[0] = item.name.replace(/\|/g, ' ').trim();
      const now = serializeLayer(held.layer);
      if (!held.row) held.row = { key: 'point', value: now };
      else if (now !== held.was) held.row.value = now;
      held.was = now;
      return held.row;
    });
    const first = model.rows.findIndex((row) => row.key === 'point');
    const spots = model.rows.filter((row) => row.key === 'point').length;
    if (spots === rows.length) {
      let at = 0;
      model.rows = model.rows.map((row) => (row.key === 'point' ? rows[(at += 1) - 1] : row));
    } else {
      const rest = model.rows.filter((row) => row.key !== 'point');
      rest.splice(first < 0 ? rest.length : model.rows.slice(0, first).length, 0, ...rows);
      model.rows = rest;
    }
    commitPanel(structural ? 150 : 600);
  } });
}

function placeList(values, onChange, label) {
  const items = values.map((target) => ({ type: 'item', target }));
  return rowsEditor({ items, spec: {
    types: { item: { fields: [{ key: 'target', kind: 'place', grow: 1 }] } },
    add: [{ type: 'item', label }],
    blank: () => ({ type: 'item', target: '' }),
  }, model: { rows: [] }, onChange: () => onChange(items.map((item) => item.target.trim()).filter(Boolean)) });
}

function layerFields(layer, ctx) {
  const { save, again, model } = ctx;
  const style = (key, fallback) => styleGet(layer, key, fallback);
  const put = (key, value) => {
    styleSet(layer, key, value);
    save(500);
  };
  const colour = (label = 'Colour', key = 'color') => line(label, colourPicker(style(key), (value) => put(key, value)));
  const dashed = () => yesNoToggle('Dashed', Boolean(style('dash')), (on) => put('dash', on ? '6 3' : ''));
  const nameField = (index, label = 'Name') => line(label, plainInput(layer.fields[index] || '', (value) => {
    layer.fields[index] = value;
    while (layer.fields.length && layer.fields[layer.fields.length - 1] === '') layer.fields.pop();
    save(600);
  }));
  const targetField = (label) => line(label, h('div', { class: 'field' }, placeInput(layer.target, (value) => {
    layer.target = value;
    save(700);
  }, label)));
  const targetList = (label, add, split, join) => stackLine(label, placeList(layer.target.split(split).map((part) => part.trim()).filter(Boolean), (values) => {
    layer.target = values.join(join);
    save(600);
  }, add));
  const dataFile = (accept) => {
    if (layer.target.toLowerCase() === 'here') {
      const grid = parseGrid(model.body.length ? model.body : ['| Name | Value |', '|---|---|', '| A | 1 |']);
      return stackLine('Table', gridEditor(grid, () => {
        model.body = serializeGrid(grid);
        save(700);
      }));
    }
    return stackLine('Data', fileChooser({
      value: layer.target,
      accept,
      onPick: (path) => {
        layer.target = path;
        save(150);
        again();
      },
    }));
  };
  const column = (label, key, none = 'Automatic', extra = []) => {
    const holder = h('div', { class: 'field' });
    const text = plainInput(style(key), (value) => put(key, value));
    holder.append(text);
    headerOf(layer.target).then((header) => {
      if (!header.length) return;
      const choices = [{ value: '', label: none }, ...extra, ...header.map((name) => ({ value: name, label: name }))];
      const current = style(key);
      if (current && !choices.some((item) => item.value === current)) choices.push({ value: current, label: current });
      holder.replaceChildren(dropdown({ choices, value: current, onPick: (value) => put(key, value) }));
    });
    return line(label, holder);
  };
  switch (layer.kind) {
    case 'points':
      return [
        dataFile('.csv,.tsv,.xlsx,.json'),
        column('Name', 'label', 'Automatic', [{ value: 'none', label: 'No labels' }]),
        column('Size by', 'size', 'Same size'),
        line('Colour', colourPicker(/^#/.test(style('color')) ? style('color') : '', (value) => put('color', value))),
        column('Colour by', 'color', 'One colour'),
        stackLine('Shape', segmented(shapeIcons(), style('shape', 'circle'), (value) => put('shape', value === 'circle' ? '' : value))),
        line('Key title', plainInput(style('legend'), (value) => put('legend', value))),
      ];
    case 'route':
      return [
        targetList('Stops', 'Stop', /\s*(?:->|→|=>)\s*/, ' -> '),
        nameField(0),
        colour(),
        line('Width', slider({ min: 1, max: 6, step: 0.5, value: Number(style('width', 2)), decimals: 1, onInput: (value) => put('width', value) })),
        dashed(),
        yesNoToggle('Arrow', style('arrow') !== 'no', (on) => put('arrow', on ? '' : 'no')),
        yesNoToggle('Mark stops', style('stops') === 'yes', (on) => put('stops', on ? 'yes' : '')),
      ];
    case 'line':
      return [
        targetList('Points', 'Point', ';', '; '),
        nameField(0),
        colour(),
        line('Width', slider({ min: 1, max: 6, step: 0.5, value: Number(style('width', 2)), decimals: 1, onInput: (value) => put('width', value) })),
        dashed(),
      ];
    case 'area':
      return [
        targetList('Corners', 'Corner', ';', '; '),
        nameField(0),
        colour(),
        line('Fill', slider({ min: 0.05, max: 0.8, step: 0.05, value: Number(style('opacity', 0.22)), decimals: 2, onInput: (value) => put('opacity', value) })),
      ];
    case 'circle': {
      const match = (layer.fields[0] || '').match(/^(\d+(?:\.\d+)?)\s*(km|mi|m)?$/i);
      const radius = { value: match ? Number(match[1]) : 50, unit: match && match[2] ? match[2].toLowerCase() : 'km' };
      const write = () => {
        layer.fields[0] = `${radius.value} ${radius.unit}`;
        save(500);
      };
      return [
        targetField('Place'),
        line('Radius', h('div', { class: 'inline-row' }, stepper({ value: radius.value, min: 1, max: 5000, step: 5, onChange: (value) => {
          radius.value = value;
          write();
        } }), segmented([{ value: 'km', label: 'km' }, { value: 'mi', label: 'mi' }], radius.unit, (value) => {
          radius.unit = value;
          write();
        }))),
        nameField(1),
        colour(),
      ];
    }
    case 'label':
      return [
        targetField('Place'),
        nameField(0, 'Text'),
        colour('Colour'),
        line('Size', slider({ min: 8, max: 22, value: Number(style('size', 11)), onInput: (value) => put('size', value) })),
        yesNoToggle('Italic', style('italic') !== 'no', (on) => put('italic', on ? '' : 'no')),
        line('Angle', slider({ min: -90, max: 90, step: 5, value: Number(style('angle', 0)), unit: '°', onInput: (value) => put('angle', value || '') })),
      ];
    case 'shade': {
      const palette = style('palette');
      return [
        dataFile('.csv,.tsv,.xlsx,.json'),
        column('Value', 'value'),
        column('Names', 'join'),
        line('Classes', stepper({ value: Number(style('classes', 5)), min: 2, max: 9, onChange: (value) => put('classes', value) })),
        line('Method', dropdown({ choices: METHODS, value: style('method'), onPick: (value) => put('method', value) })),
        stackLine('Colours', cards(PALETTES.map((item) => ({
          value: item.value,
          label: item.label,
          art: `<i class="ramp" style="background:linear-gradient(90deg,${item.art[0]},${item.art[1]})"></i>`,
        })), palette, (value) => put('palette', value), 3)),
        yesNoToggle('Reverse colours', style('reverse') === 'yes', (on) => put('reverse', on ? 'yes' : '')),
        line('Key title', plainInput(style('legend'), (value) => put('legend', value))),
      ];
    }
    case 'highlight':
      return [
        stackLine('Countries', tagPicker(layer.target, [...PLACES.regions.map((r) => r.charAt(0).toUpperCase() + r.slice(1)), ...PLACES.countries], (value) => {
          layer.target = value;
          save(250);
          again();
        })),
        colour(),
        line('Key text', plainInput(style('legend') || layer.fields[0] || '', (value) => {
          layer.fields = [];
          put('legend', value);
        })),
      ];
    case 'flows':
      return [
        dataFile('.csv,.tsv,.xlsx,.json'),
        column('From', 'from'),
        column('To', 'to'),
        column('Value', 'value'),
        colour(),
        line('Key title', plainInput(style('legend'), (value) => put('legend', value))),
      ];
    case 'geojson':
      return [
        dataFile('.geojson,.json'),
        line('Name', plainInput(style('label'), (value) => put('label', value), 'Automatic')),
        line('Colour by', plainInput(style('value'), (value) => put('value', value), 'One colour')),
        colour(),
      ];
    default:
      return [];
  }
}

function yesNoToggle(label, on, onChange) {
  return line(label, switchField(on, onChange));
}

function layerSummary(layer) {
  const target = layer.target.toLowerCase() === 'here' ? 'Typed table' : layer.target.split(/[\\/]/).pop();
  return layer.fields[0] ? `${layer.fields[0]}` : target;
}

function layerCard(model, row, index) {
  const layer = parseLayer(row.key, row.value);
  const type = LAYER_TYPES[row.key];
  const card = h('div', { class: 'layer' });
  const open = openLayers.has(row);
  const save = (delay) => {
    row.value = serializeLayer(layer);
    commitPanel(delay);
  };
  const again = () => renderPanel();
  const head = h(
    'div',
    { class: `layer-head${open ? ' open' : ''}` },
    h('button', {
      type: 'button',
      class: 'layer-title',
      html: `<span class="layer-icon">${icon(type.icon, 16)}</span><span class="layer-name">${type.name}</span><span class="layer-sub">${layerSummary(layer).replace(/</g, '&lt;')}</span>${icon('chevron', 15)}`,
      onclick: () => {
        if (openLayers.has(row)) {
          openLayers.delete(row);
          growOut(card.querySelector('.layer-body'), again);
          return;
        }
        openLayers.add(row);
        openLayers.fresh = row;
        again();
      },
    }),
    h('button', { type: 'button', class: 'rw-cut', html: icon('close', 11), title: 'Remove', 'aria-label': 'Remove', onclick: () => {
      model.rows.splice(model.rows.indexOf(row), 1);
      commitPanel(250);
      if (motionCalm()) again();
      else growOut(card, again);
    } }),
  );
  card.append(head);
  if (!open) return card;
  const inside = h('div', { class: 'layer-body' }, ...layerFields(layer, { save, again, model }));
  card.append(inside);
  if (openLayers.fresh === row) requestAnimationFrame(() => growIn(inside));
  openLayers.fresh = null;
  return card;
}

async function addLayer(model, kind) {
  const svg = mapShown();
  const at = (x, y) => (svg && mapSpot(svg, x, y)) || `${Number((30 - y).toFixed(2))}, ${Number((31 + x).toFixed(2))}`;
  let value = LAYER_STARTS[kind] ? LAYER_STARTS[kind](at, model) : undefined;
  if (value === undefined) {
    const accept = kind === 'geojson' ? '.geojson,.json' : '.csv,.tsv,.xlsx,.json';
    const [file] = (await chooseFiles({ accept, title: 'Add map data', purpose: 'data', bytes: true })) || [];
    if (!file) return;
    const path = await upload(file);
    if (!path || !S.panel || S.panel.model !== model) return;
    value = FILE_LAYERS[kind] ? `${path} | ${FILE_LAYERS[kind]}` : path;
  }
  const row = { key: kind, value };
  model.rows.push(row);
  openLayers.add(row);
  openLayers.fresh = row;
  commitPanel(250);
  renderPanel();
}

function mapPanel(model, body, range) {
  loadPlaces();
  const focus = rowGet(model, 'focus');
  const choices = [...PLACES.regions.map((r) => r.charAt(0).toUpperCase() + r.slice(1)), ...PLACES.countries];
  body.append(
    section(
      'Place',
      tagPicker(focus, choices, (value) => {
        rowSet(model, 'focus', value);
        commitPanel(250);
        renderPanel();
      }),
    ),
    onTab(section(
      null,
      line('Zoom to', h('div', { class: 'field' }, placeInput(rowGet(model, 'center'), (value) => {
        rowSet(model, 'center', value);
        commitPanel(700);
      }, 'Zoom to'))),
      line('Area width', plainInput(rowGet(model, 'span'), (value) => {
        rowSet(model, 'span', value);
        commitPanel(700);
      }, '3 km')),
    ), 'more'),
  );
  const bases = [
    { value: 'world', label: 'Countries', art: BASE_ART.world },
    { value: 'none', label: 'Blank', art: BASE_ART.none },
    { value: 'osm', label: 'Street', art: BASE_ART.osm },
    { value: 'topo', label: 'Terrain', art: BASE_ART.topo },
    { value: 'light', label: 'Light', art: BASE_ART.light },
  ];
  const baseSection = section('Style', cards(bases, rowGet(model, 'basemap') || 'world', (value) => {
    rowSet(model, 'basemap', value === 'world' ? '' : value);
    commitPanel(150);
  }, 3));
  const level = rowGet(model, 'level');
  const detailSection = section(
    'Detail',
    segmented([
      { value: '', label: 'Countries' },
      { value: '1', label: 'Provinces', disabled: !focus, title: focus ? 'Provinces, states or governorates' : 'Pick a country first' },
      { value: '2', label: 'Districts', disabled: !focus, title: focus ? 'Smaller districts' : 'Pick a country first' },
    ], ['states'].includes(level) ? '1' : ['counties'].includes(level) ? '2' : level, (value) => {
      rowSet(model, 'level', value);
      commitPanel(150);
    }),
    line('Projection', dropdown({
      choices: PROJECTION_CHOICES,
      value: rowGet(model, 'projection'),
      onPick: (value) => {
        rowSet(model, 'projection', value);
        commitPanel(150);
      },
    })),
  );
  const cities = rowGet(model, 'cities');
  const names = rowGet(model, 'names');
  const showRows = [
    line('City names', switchField(cities !== '' && cities !== '0', (on) => {
      rowSet(model, 'cities', on ? '8' : '');
      commitPanel(150);
      renderPanel();
    })),
  ];
  if (cities !== '' && cities !== '0') {
    showRows.push(line('How many', stepper({ value: Number(cities), min: 1, max: 30, onChange: (value) => {
      rowSet(model, 'cities', String(value));
      commitPanel(300);
    } })));
  }
  showRows.push(
    yesNoLine('Capitals', model, 'capitals'),
    line('Country names', switchField(names !== 'none', (on) => {
      rowSet(model, 'names', on ? '' : 'none');
      commitPanel(150);
    })),
    yesNoLine('Scale bar', model, 'scale', { defaultOn: true }),
    yesNoLine('North arrow', model, 'north', { defaultOn: true }),
    yesNoLine('Locator map', model, 'inset'),
    yesNoLine('Grid lines', model, 'graticule'),
    yesNoLine('Numbered markers', model, 'numbered'),
    yesNoLine('Key', model, 'legend', { defaultOn: true }),
  );
  const showSection = section('Show', ...showRows);
  const layerRows = model.rows.filter((row) => row.key !== 'point' && LAYER_KEYS.includes(row.key));
  const layers = h('div', { class: 'layers' });
  layerRows.forEach((row, index) => layers.append(layerCard(model, row, index)));
  const markers = mapMarkers(model);
  markers.querySelector('.rw-foot').append(dropdown({
    choices: LAYER_KEYS.filter((key) => key !== 'point').map((key) => ({ value: key, label: LAYER_TYPES[key].name })),
    value: '',
    label: 'Other',
    keep: true,
    className: 'rw-more-kinds',
    leading: icon('plus', 14),
    onPick: (key) => addLayer(model, key),
  }));
  body.append(h('div', { class: 'sec data-sec', 'aria-label': 'Markers' }, markers, layerRows.length ? layers : null), baseSection, detailSection);
  body.append(
    captionSection(model),
    showSection,
    section('Shape', segmented([
      { value: '', label: 'Auto' },
      { value: '16:9', label: 'Wide' },
      { value: '4:3', label: 'Standard' },
      { value: '1:1', label: 'Square' },
    ], rowGet(model, 'ratio'), (value) => {
      rowSet(model, 'ratio', value);
      commitPanel(150);
    })),
    layoutSection(model, 'map', range),
  );
  const shown = ['focus', 'center', 'span', 'basemap', 'level', 'projection', 'cities', 'capitals', 'names', 'scale', 'north', 'inset', 'graticule', 'numbered', 'legend', 'ratio', 'width', 'align', 'wrap', 'caption', 'source', ...LAYER_KEYS];
  moreSection(body, model, 'map', shown);
}

const PROJECTION_CHOICES = [
  { value: '', label: 'Automatic' },
  { value: 'natural-earth', label: 'World, balanced' },
  { value: 'equal-earth', label: 'World, equal area' },
  { value: 'mercator', label: 'Web map (Mercator)' },
  { value: 'orthographic', label: 'Globe' },
  { value: 'robinson', label: 'Robinson' },
  { value: 'winkel-tripel', label: 'Winkel tripel' },
  { value: 'mollweide', label: 'Mollweide' },
  { value: 'conic', label: 'Conic, equal area' },
  { value: 'conic-conformal', label: 'Conic, true shape' },
  { value: 'albers', label: 'Albers' },
  { value: 'albers-usa', label: 'United States' },
  { value: 'azimuthal', label: 'Polar view' },
  { value: 'stereographic', label: 'Stereographic' },
  { value: 'equirectangular', label: 'Plain grid' },
  { value: 'transverse-mercator', label: 'Transverse Mercator' },
];

function diagramPanel(model, body, range) {
  const kind = range.kind;
  body.append(blockData(model, (MERMAID_KINDS.includes(kind) || kind === 'diagram') && !dataKnown(kind) ? 'mermaid' : kind, ROW_TITLES[kind] || 'Content'));
  if (kind === 'timeline') body.append(section(null, textLine('Title', model, 'title')));
  body.append(captionSection(model));
  if (['flow', 'tree'].includes(kind)) {
    body.append(section('Direction', segmented([
      { value: '', label: 'Top to bottom' },
      { value: 'LR', label: 'Left to right' },
    ], rowGet(model, 'direction').toUpperCase() === 'LR' ? 'LR' : '', (value) => {
      rowSet(model, 'direction', value);
      commitPanel(150);
    })));
  }
  body.append(layoutSection(model, 'diagram', range));
  moreSection(body, model, kind, ['caption', 'source', 'width', 'align', 'wrap', 'direction', ...(kind === 'timeline' ? ['title'] : [])]);
}

function gridPanel(model, body, range) {
  const kind = range.kind;
  const names = { grid: 'Boxes', swot: 'Boxes', figures: 'Images' };
  body.append(
    blockData(model, kind, names[kind]),
    section(null, line('Columns', stepper({ value: Number(rowGet(model, 'cols', kind === 'figures' ? 2 : 2)), min: 1, max: 4, onChange: (value) => {
      rowSet(model, 'cols', String(value));
      commitPanel(250);
    } }))),
    captionSection(model),
    layoutSection(model, 'diagram', range),
  );
  moreSection(body, model, kind, ['cols', 'caption', 'source', 'width', 'align', 'wrap']);
}

function moleculePanel(model, body, range) {
  const state = { text: rowGet(model, 'smiles') };
  const structure = textView(state, () => {
    rowSet(model, 'smiles', state.text.replace(/\s+/g, ''));
    commitPanel(700);
  }, { editor: { label: 'Structure', picks: TEXT_PICKS.molecule, exact: true }, model });
  const colour = rowGet(model, 'color', 'yes');
  const stereo = rowGet(model, 'stereo', 'no');
  body.append(
    h('div', { class: 'sec data-sec', 'aria-label': 'Structure' }, structure),
    section(
      null,
      line('Colours', switchField(!/^(no|off|false)$/i.test(colour), (on) => {
        rowSet(model, 'color', on ? '' : 'no');
        commitPanel(150);
      })),
      line('R / S labels', switchField(/^(yes|on|true)$/i.test(stereo), (on) => {
        rowSet(model, 'stereo', on ? 'yes' : '');
        commitPanel(150);
      })),
    ),
    captionSection(model),
    layoutSection(model, 'figure', range),
  );
  moreSection(body, model, 'molecule', ['smiles', 'color', 'stereo', 'caption', 'source', 'width', 'align', 'wrap']);
}

function musicPanel(model, body, range) {
  const src = rowGet(model, 'src');
  if (src) {
    body.append(section('Score', fileChooser({
      value: src,
      accept: '.abc,.txt',
      onPick: (path) => {
        rowSet(model, 'src', path);
        commitPanel(150);
        renderPanel();
      },
    })));
  } else body.append(bodyText(model, 'Notes', { picks: TEXT_PICKS.music, exact: true }));
  body.append(captionSection(model), layoutSection(model, 'diagram', range));
  moreSection(body, model, 'music', ['src', 'caption', 'source', 'width', 'align', 'wrap']);
}

function bodyText(model, label, more = {}) {
  const made = { editor: textKind({ label, ...more }), state: { text: model.body.join('\n') } };
  return h('div', { class: 'sec data-sec is-text', 'aria-label': label }, dataEditorNode(made, model, '', label));
}

let mathliveReady = null;

function loadMathlive() {
  if (window.MathLive) return Promise.resolve(window.MathLive);
  if (!mathliveReady) {
    mathliveReady = new Promise((resolve, reject) => {
      const script = document.createElement('script');
      script.src = '/Manicule/app/vendor/mathlive/mathlive.min.js';
      script.onload = () => {
        const element = window.MathLive.MathfieldElement;
        element.fontsDirectory = '/Manicule/app/vendor/mathlive/fonts';
        element.soundsDirectory = null;
        element.keypressSound = null;
        element.plonkSound = null;
        resolve(window.MathLive);
      };
      script.onerror = () => {
        mathliveReady = null;
        reject(new Error('MathLive did not load'));
      };
      document.head.append(script);
    });
  }
  return mathliveReady;
}

function mathStartTex(lines) {
  const text = lines.map((line) => line.trim()).filter(Boolean).join(' ');
  if (!text || /\\[A-Za-z\\{}[\],;:!|$&#_]|[\^_]\{/.test(text) || typeof window.AsciiMath !== 'function') return text;
  try {
    return new window.AsciiMath().parse(text);
  } catch (error) {
    return text;
  }
}

function mathField(value, onInput, label) {
  const field = document.createElement('math-field');
  field.className = 'mf-field';
  field.setAttribute('math-virtual-keyboard-policy', 'manual');
  field.setAttribute('aria-label', label);
  field.value = value;
  field.addEventListener('input', () => onInput(mathKeep(field.value)));
  return field;
}

function mathEditor(model, { least = 1, most = Infinity } = {}) {
  const lines = model.body.filter((line) => line.trim());
  const text = lines.join('\n');
  const holder = h('div', { class: 'mf-holder' });
  if (/(^|[^\\])%/.test(text)) {
    holder.append(dataLost('math', model));
    return holder;
  }
  const whole = /\\begin|\\\\|&/.test(text);
  const parts = (whole || !lines.length ? [lines] : lines.map((line) => [line])).map((group) => ({ tex: mathStartTex(group) }));
  const list = h('div', { class: 'mf-list' });
  const shapes = typeof mathShapes === 'function' ? mathShapes() : null;
  let aimed = null;
  const aim = (field) => {
    if (!shapes || aimed === field) return;
    aimed = field;
    shapes.attach(field);
  };
  const save = () => {
    const kept = parts.map((part) => part.tex).filter((tex) => tex.trim());
    model.body = kept.length ? kept : [''];
    commitPanel(500);
  };
  const more = h('button', { type: 'button', class: 'rw-add', html: `${icon('plus', 14)}<span>Line</span>`, onclick: () => add() });
  const cuts = () => {
    list.classList.toggle('many', parts.length > least);
    more.hidden = parts.length >= most;
  };
  const drop = (part, node) => {
    const at = parts.indexOf(part);
    if (at < 0 || parts.length <= least) return;
    parts.splice(at, 1);
    save();
    cuts();
    const gone = () => node.remove();
    node.inert = true;
    if (rowsCalm()) gone();
    else node.animate([{ height: `${node.offsetHeight}px`, minHeight: '0px', opacity: 1 }, { height: '0px', minHeight: '0px', marginBottom: '-6px', opacity: 0 }], { duration: 180, easing: 'cubic-bezier(0.4, 0, 0.2, 1)', fill: 'forwards' }).finished.then(gone, gone);
    const near = [...list.children].filter((item) => item !== node)[Math.max(0, at - 1)];
    if (near) near.querySelector('math-field').focus();
  };
  const lineOf = (part) => {
    const node = h('div', { class: 'mf-line' });
    const field = mathField(part.tex, (tex) => {
      part.tex = tex;
      save();
    }, 'Equation');
    field.addEventListener('focus', () => aim(field));
    field.addEventListener('keydown', (event) => {
      if (whole) return;
      if (event.key === 'Enter' && !/\\begin/.test(field.value)) {
        event.preventDefault();
        event.stopPropagation();
        add(part);
      } else if (event.key === 'Backspace' && !field.value && parts.length > least) {
        event.preventDefault();
        event.stopPropagation();
        drop(part, node);
      }
    }, true);
    node.append(field, h('button', { type: 'button', class: 'rw-cut', tabindex: '-1', title: 'Remove', 'aria-label': 'Remove', html: icon('close', 11), onclick: () => drop(part, node) }));
    return node;
  };
  const add = (after = parts[parts.length - 1]) => {
    if (parts.length >= most) return;
    const part = { tex: '' };
    const at = parts.indexOf(after) + 1;
    parts.splice(at, 0, part);
    const node = lineOf(part);
    list.insertBefore(node, [...list.children].filter((item) => !item.inert)[at] || null);
    cuts();
    if (!rowsCalm()) growIn(node);
    node.querySelector('math-field').focus();
  };
  list.append(...parts.map(() => h('div', { class: 'mf-line' })));
  holder.append(list);
  loadMathlive().then(() => {
    list.replaceChildren(...parts.map(lineOf));
    cuts();
    const first = list.querySelector('math-field');
    const foot = h('div', { class: 'rw-foot' });
    if (!whole) foot.append(more);
    if (shapes) {
      holder.prepend(shapes);
      aim(first);
      foot.append(shapes.querySelector('.mf-next'));
    }
    holder.append(foot);
    if (!text && FLOW.fresh && Date.now() < FLOW.fresh) first.focus();
    FLOW.fresh = 0;
  }).catch(() => holder.replaceChildren(dataLost('math', model)));
  return holder;
}

function mathFreeId() {
  const taken = new Set(Object.keys(S.labels || {}).map((key) => key.split(':').slice(1).join(':')));
  for (const match of String(S.source || '').matchAll(/\{#([\w:.-]+)/g)) taken.add(match[1]);
  let n = 1;
  while (taken.has(`eq${n}`)) n += 1;
  return `eq${n}`;
}

function mathPanel(model, body, range) {
  const numbered = Boolean(rowGet(model, 'id') || rowGet(model, 'tag')) || rowGet(model, 'n') === 'yes' || rowGet(model, 'numbered') === 'yes';
  const tag = h('div', { class: 'fold-line' }, line('Number as', plainInput(rowGet(model, 'tag'), (value) => {
    rowSet(model, 'tag', value.trim());
    commitPanel(600);
  }, 'Automatic')));
  tag.hidden = !numbered;
  body.append(
    section(null, mathEditor(model)),
    section(
      null,
      line('Numbered', switchField(numbered, (on) => {
        const id = rowGet(model, 'id');
        rowSet(model, 'numbered', '');
        if (on) {
          rowSet(model, 'n', '');
          if (!id) rowSet(model, 'id', mathFreeId());
        } else if (id && new RegExp(`@eq:${id.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}\\b`).test(String(S.source))) {
          toast('This equation is referred to in your document');
          setTimeout(() => S.panel && S.panel.model === model && renderPanel(), 260);
          return;
        } else {
          rowSet(model, 'id', '');
          rowSet(model, 'n', '');
          rowSet(model, 'tag', '');
        }
        commitPanel(150);
        foldTo(tag, on);
      })),
      tag,
    ),
  );
}

const LANGUAGES = ['python', 'javascript', 'java', 'c', 'cpp', 'csharp', 'html', 'css', 'sql', 'bash', 'json', 'r', 'matlab', 'text'];

function codePanel(model, body, range) {
  const language = (model.args || '').split(/\s+/)[0] || '';
  const choices = [{ value: '', label: 'Auto' }, ...LANGUAGES.map((name) => ({ value: name, label: name }))];
  if (language && !LANGUAGES.includes(language)) choices.push({ value: language, label: language });
  const src = rowGet(model, 'src');
  const parts = [line('Language', dropdown({
    choices,
    value: language,
    onPick: (value) => {
      model.args = value;
      commitPanel(150);
    },
  }))];
  if (range.kind === 'code') parts.push(yesNoLine('Line numbers', model, 'numbers', { defaultOn: true }));
  parts.push(textLine('Highlight lines', model, 'highlight', { placeholder: '3, 7-9' }));
  if (src) {
    body.append(section('File', fileChooser({
      value: src,
      accept: '.py,.js,.java,.c,.cpp,.html,.css,.sql,.sh,.json,.txt',
      onPick: (path) => {
        rowSet(model, 'src', path);
        commitPanel(150);
        renderPanel();
      },
    })), section('Code', ...parts));
  } else body.append(bodyText(model, 'Code', { exact: true }), section(null, ...parts));
  body.append(captionSection(model, { source: false }));
  moreSection(body, model, range.kind, ['numbers', 'highlight', 'caption', 'src']);
}

const TITLED = new Set(['definition', 'theorem', 'lemma', 'proposition', 'corollary', 'example', 'remark']);

function calloutPanel(model, body, range) {
  body.append(calloutKindSection(model, range));
  if (calloutTitled(model.name)) body.append(section(null, calloutTitleLine(model)));
  if (isProse(range) && !range.uid) body.append(section(null, proseHint()));
  else body.append(bodyText(model, 'Text'));
}

function spacerPanel(model, body) {
  body.append(section(null, line('Height', spacerControl(model))));
}

function spacerControl(model) {
  const given = String(model.args || '').trim();
  const match = given.match(/^(\d+(?:\.\d+)?)\s*mm$/i) || (given ? null : ['', '10']);
  const control = match
    ? h('div', { class: 'inline-row' }, stepper({ value: Number(match[1]), min: 1, max: 250, step: 2, onChange: (value) => {
      model.args = `${value}mm`;
      commitPanel(250);
    } }), h('span', { class: 'unit-note', text: 'mm' }))
    : plainInput(given, (value) => {
      model.args = value.trim();
      commitPanel(500);
    }, '12mm');
  return control;
}

const PANELS = {
  figure: imagePanel,
  image: imagePanel,
  table: tablePanel,
  pipetable: tablePanel,
  chart: chartPanel,
  map: mapPanel,
  flow: diagramPanel,
  tree: diagramPanel,
  mindmap: diagramPanel,
  timeline: diagramPanel,
  diagram: diagramPanel,
  grid: gridPanel,
  swot: gridPanel,
  figures: gridPanel,
  molecule: moleculePanel,
  music: musicPanel,
  math: mathPanel,
  'eq-pair': (model, body) => body.append(section(null, mathEditor(model, { least: 2, most: 3 }))),
  code: codePanel,
  fence: codePanel,
  spacer: spacerPanel,
};
MERMAID_KINDS.forEach((name) => {
  PANELS[name] = diagramPanel;
});
['box', 'note', 'proof', 'question', ...TITLED].forEach((name) => {
  PANELS[name] = calloutPanel;
});

function curatedPanel(kind, model, body, range) {
  const make = PANELS[kind];
  if (!make) return false;
  $('#panel').classList.add('wide');
  make(model, body, range);
  return true;
}

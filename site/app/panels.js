const PLACES = { countries: [], regions: [], loaded: false };
const openLayers = new WeakSet();
let moreOpen = false;

async function loadPlaces() {
  if (PLACES.loaded) return;
  try {
    const data = await (await fetch('/api/places')).json();
    PLACES.countries = data.countries || [];
    PLACES.regions = data.regions || [];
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
  let number = '';
  try {
    number = captionNumber(model);
  } catch (error) {
    number = '';
  }
  const text = h('span', { text: `${word}${number ? ` ${number}` : ''}:` });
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
    if (!area.isConnected || !area.clientWidth) return;
    const look = getComputedStyle(area);
    chip.style.font = `600 ${look.fontSize} / ${look.lineHeight} ${look.fontFamily}`;
    chip.style.setProperty('--cap-top', `${area.offsetTop + parseFloat(look.paddingTop) + parseFloat(look.borderTopWidth)}px`);
    chip.style.setProperty('--cap-left', `${area.offsetLeft + parseFloat(look.paddingLeft) + parseFloat(look.borderLeftWidth)}px`);
    const start = area.getBoundingClientRect().left + parseFloat(look.paddingLeft) + parseFloat(look.borderLeftWidth);
    const zoom = area.offsetWidth ? area.getBoundingClientRect().width / area.offsetWidth : 1;
    area.style.textIndent = `${Math.ceil((chip.getBoundingClientRect().right - start) / zoom) + 5}px`;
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
  return h('div', { class: 'sec cap-sec' }, toggle, field, source ? textLine('Source', model, 'source') : null);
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

async function tableEditData(model, range) {
  const src = rowGet(model, 'src');
  let text = '';
  try {
    const answer = await fetch(fileUrl(src));
    if (!answer.ok) throw new Error(String(answer.status));
    text = await answer.text();
  } catch (error) {
    toast('Could not open the data', true);
    return;
  }
  const rows = tableCsvRows(text.replace(/^\uFEFF/, ''), /\.tsv$/i.test(src) || (!text.includes(',') && text.includes('\t')) ? '\t' : ',');
  if (!rows.length || !S.panel || S.panel.model !== model) return;
  model.body = serializeGrid({ rows, sep: null, csv: false });
  rowSet(model, 'src', '', range);
  commitPanel(150);
  renderPanel();
  if (typeof openSheet === 'function') openSheet(S.panel.range);
}

function panelGrid(model, range) {
  const grid = parseGrid(model.body);
  const width = Math.max(0, ...grid.rows.map((row) => row.length));
  if (!grid.rows.length || grid.rows.length > 12 || width > 4) return null;
  return miniSheet(grid, () => {
    model.body = serializeGrid(grid);
    commitPanel(600);
    if (typeof refreshSheet === 'function' && typeof SHEET !== 'undefined' && SHEET.range === range) refreshSheet();
  });
}

function miniSheet(grid, emit) {
  const box = h('div', { class: 'msheet' });
  const hi = h('span', { class: 'ms-hi', 'aria-hidden': 'true' });
  const calm = () => typeof motionCalm === 'function' && motionCalm();
  const numeric = (c) => {
    const filled = grid.rows.slice(1).map((row) => String(row[c] || '').trim()).filter(Boolean);
    return filled.length > 0 && filled.every((text) => /^[-+]?[\d.,]+\s*%?$/.test(text));
  };
  const wide = () => Math.max(1, ...grid.rows.map((row) => row.length));
  const glide = (cell) => {
    if (!cell) {
      hi.classList.remove('on');
      return;
    }
    const outer = box.getBoundingClientRect();
    const r = cell.getBoundingClientRect();
    const k = box.offsetWidth ? outer.width / box.offsetWidth : 1;
    hi.style.transform = `translate(${(r.left - outer.left) / k}px, ${(r.top - outer.top) / k}px)`;
    hi.style.width = `${r.width / k}px`;
    hi.style.height = `${r.height / k}px`;
    hi.classList.add('on');
  };
  const focusCell = (r, c) => {
    const cell = box.querySelector(`input[data-r="${r}"][data-c="${c}"]`);
    if (cell) cell.focus();
  };
  const grow = (r) => {
    const row = box.querySelector(`.ms-row[data-r="${r}"]`);
    if (row && !calm()) row.animate([{ height: '0px', opacity: 0 }, { height: `${row.offsetHeight}px`, opacity: 1 }], { duration: 280, easing: 'cubic-bezier(0.16, 1, 0.3, 1)' });
  };
  const addRow = (at) => {
    grid.rows.splice(at, 0, Array(wide()).fill(''));
    draw();
    grow(at);
    emit();
    focusCell(at, 0);
  };
  const paste = (r, c, text) => {
    const lines = text.replace(/\r/g, '').replace(/\n+$/, '').split('\n').map((line) => line.split('\t'));
    lines.forEach((cells, i) => {
      while (grid.rows.length <= r + i) grid.rows.push(Array(wide()).fill(''));
      cells.forEach((value, j) => {
        grid.rows.forEach((row, k) => {
          while (row.length <= c + j) row.push(k === 0 ? `Column ${row.length + 1}` : '');
        });
        if (grid.sep) while (grid.sep.length < wide()) grid.sep.push('---');
        grid.rows[r + i][c + j] = value.replace(/\|/g, '/').trim();
      });
    });
    draw();
    emit();
    focusCell(r, c);
  };
  const drag = (event, from) => {
    event.preventDefault();
    const rows = [...box.querySelectorAll('.ms-row:not(.head)')];
    const row = rows[from - 1];
    if (!row) return;
    let to = from;
    row.classList.add('lifted');
    const move = (next) => {
      const y = next.clientY;
      to = 1 + rows.filter((item) => item !== row && item.getBoundingClientRect().top + item.offsetHeight / 2 < y).length;
      const shift = y - row.getBoundingClientRect().top - row.offsetHeight / 2;
      row.style.translate = `0 ${shift + (parseFloat(row.style.translate.split(' ')[1]) || 0)}px`;
      rows.forEach((item, index) => {
        if (item === row) return;
        const at = index + 1;
        const push = from < to && at > from && at <= to ? -row.offsetHeight : from > to && at >= to && at < from ? row.offsetHeight : 0;
        item.style.translate = push ? `0 ${push}px` : '';
      });
    };
    const up = () => {
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
      rows.forEach((item) => {
        item.style.translate = '';
      });
      row.classList.remove('lifted');
      if (to === from) return;
      const [taken] = grid.rows.splice(from, 1);
      grid.rows.splice(to, 0, taken);
      draw();
      emit();
    };
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
  };
  const draw = () => {
    const w = wide();
    grid.rows = grid.rows.map((row) => [...row, ...Array(w - row.length).fill('')]);
    const lines = grid.rows.map((row, r) => {
      const line = h('div', { class: `ms-row${r === 0 ? ' head' : ''}`, 'data-r': String(r) });
      const grab = r === 0 ? h('span', { class: 'ms-grab', 'aria-hidden': 'true' }) : h('button', { type: 'button', class: 'ms-grab', tabindex: '-1', title: 'Drag to move', 'aria-label': 'Move row' });
      if (r > 0) grab.addEventListener('pointerdown', (event) => drag(event, r));
      line.append(grab);
      row.forEach((value, c) => {
        const cell = h('input', { type: 'text', class: `ms-cell${numeric(c) ? ' num' : ''}`, spellcheck: 'false', 'data-r': String(r), 'data-c': String(c), 'aria-label': r === 0 ? `Column ${c + 1} name` : `Row ${r}, ${grid.rows[0][c] || `column ${c + 1}`}` });
        cell.value = value;
        cell.addEventListener('focus', () => glide(cell));
        cell.addEventListener('input', () => {
          grid.rows[r][c] = cell.value.replace(/\|/g, '/');
          box.querySelectorAll(`input[data-c="${c}"]`).forEach((item) => item.classList.toggle('num', numeric(c)));
          emit();
        });
        cell.addEventListener('keydown', (event) => {
          if (event.key === 'Tab' && !event.shiftKey && r === grid.rows.length - 1 && c === w - 1) {
            event.preventDefault();
            addRow(grid.rows.length);
          } else if (event.key === 'Enter') {
            event.preventDefault();
            if (r === grid.rows.length - 1) addRow(grid.rows.length);
            else focusCell(r + 1, c);
          }
        });
        cell.addEventListener('paste', (event) => {
          const text = (event.clipboardData || window.clipboardData).getData('text/plain');
          if (!/[\t\n]/.test(text.trim())) return;
          event.preventDefault();
          paste(r, c, text);
        });
        const wrap = h('div', { class: 'ms-c' }, cell);
        if (r === 0 && w > 1) {
          const drop = h('button', { type: 'button', class: 'ms-hcut', tabindex: '-1', html: icon('close', 10), title: 'Remove column', 'aria-label': `Remove column ${c + 1}` });
          drop.addEventListener('click', () => {
            grid.rows.forEach((items) => items.splice(c, 1));
            if (grid.sep) grid.sep.splice(c, 1);
            draw();
            emit();
          });
          wrap.append(drop);
        }
        line.append(wrap);
      });
      if (r === 0) line.append(h('span', { class: 'ms-cut', 'aria-hidden': 'true' }));
      else {
        const cut = h('button', { type: 'button', class: 'ms-cut', tabindex: '-1', html: icon('close', 11), title: 'Remove row', 'aria-label': 'Remove row', disabled: grid.rows.length < 3 });
        cut.addEventListener('click', () => {
          grid.rows.splice(r, 1);
          draw();
          emit();
        });
        line.append(cut);
      }
      if (r > 0) {
        const add = h('button', { type: 'button', class: 'ms-ins', tabindex: '-1', html: icon('plus', 11), title: 'Add a row here', 'aria-label': 'Add a row here' });
        add.addEventListener('click', () => addRow(r + 1));
        line.append(add);
      }
      return line;
    });
    const col = h('button', { type: 'button', class: 'ms-col', tabindex: '-1', html: icon('plus', 11), title: 'Add a column', 'aria-label': 'Add a column' });
    col.addEventListener('click', () => {
      grid.rows.forEach((row, r) => row.push(r === 0 ? `Column ${w + 1}` : ''));
      if (grid.sep) grid.sep.push('---');
      draw();
      emit();
      focusCell(0, w);
    });
    box.style.setProperty('--cols', String(w));
    box.replaceChildren(hi, ...lines, col);
    hi.classList.remove('on');
  };
  box.addEventListener('focusout', (event) => {
    if (!box.contains(event.relatedTarget)) glide(null);
  });
  draw();
  return box;
}

function tableEditCells(range) {
  if (typeof openSheet !== 'function') return;
  if (typeof SHEET === 'undefined' || !SHEET.root || SHEET.range !== range) {
    openSheet(range);
    return;
  }
  const td = SHEET.root.querySelector('td[data-r="1"][data-c="0"]:not(.merged-in)') || SHEET.root.querySelector('td[data-r]:not(.merged-in)');
  if (!td) return;
  td.scrollIntoView({ block: 'nearest' });
  moveTo(Number(td.dataset.r), Number(td.dataset.c));
}

function tablePanel(model, body, range) {
  const src = rowGet(model, 'src');
  const looks = [
    { value: 'classic', label: 'Classic', art: LOOK_ART.classic },
    { value: 'grid', label: 'Grid', art: LOOK_ART.grid },
    { value: 'striped', label: 'Striped', art: LOOK_ART.striped },
    { value: 'minimal', label: 'Minimal', art: LOOK_ART.minimal },
  ];
  if (src) {
    const chooser = fileChooser({
      value: src,
      accept: '.csv,.tsv,.xlsx,.json',
      onPick: (path) => {
        rowSet(model, 'src', path);
        commitPanel(150);
        renderPanel();
      },
    });
    const edit = fileUrl(src) && /\.(csv|tsv|txt)$/i.test(src)
      ? h('button', { type: 'button', class: 'pill ghost small table-edit-data', html: `${icon('table', 15)}<span>Edit data</span>`, onclick: () => tableEditData(model, range) })
      : null;
    const tools = chooser.querySelector('.chooser-text');
    if (edit && tools) tools.append(edit);
    body.append(section('Data', chooser));
  }
  body.append(onTab(section(
    'Look',
    cards(looks, rowGet(model, 'style') || 'classic', (value) => {
      rowSet(model, 'style', value === 'classic' ? '' : value, range);
      commitPanel(150);
    }, 4),
    yesNoLine('Header row', model, 'header', { defaultOn: true }),
  ), 'content'));
  const decimals = rowGet(model, 'decimals');
  const numeric = decimals === '' || /^\d+$/.test(decimals);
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
      line('Decimal places', numeric
        ? stepper({ value: decimals, min: 0, max: 8, onChange: (value) => {
          rowSet(model, 'decimals', String(value), range);
          commitPanel(250);
        } })
        : plainInput(decimals, (value) => {
          rowSet(model, 'decimals', value, range);
          commitPanel(500);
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
  return parseGrid([first]).rows[0].filter(Boolean);
}

function yPicker(model, header, xcol) {
  const current = rowGet(model, 'y');
  const names = header.filter((name) => name !== xcol);
  if (/=/.test(current) || !names.length) return plainInput(current, (value) => {
    rowSet(model, 'y', value);
    commitPanel(500);
  });
  const picked = current ? current.split(',').map((part) => part.trim()).filter(Boolean) : [];
  const box = h('div', { class: 'chips wide' });
  names.forEach((name) => {
    const on = picked.length ? picked.includes(name) : true;
    box.append(h('button', {
      type: 'button',
      class: `pill soft small chip${on ? ' on' : ''}`,
      text: name,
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
  } else paint(bodyHeader(model));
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
  body.append(typeSection);
  const src = rowGet(model, 'src');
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
    body.append(section('Formulas', list, textLine('Range of x', model, 'domain', { placeholder: '-6..6' })));
  } else {
    const dataBody = [];
    if (src) {
      dataBody.push(fileChooser({
        value: src,
        accept: '.csv,.tsv,.xlsx,.json',
        onPick: (path) => {
          rowSet(model, 'src', path);
          commitPanel(150);
          renderPanel();
        },
      }));
    } else if (model.body.some((item) => item.trim())) {
      dataBody.push(panelGrid(model, range) || h('div', { class: 'inline-row' }, h('button', { type: 'button', class: 'pill ghost small chart-edit-data', html: `${icon('table', 15)}<span>Edit data</span>`, onclick: () => tableEditCells(range) })));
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
    body.append(section('Data', ...dataBody, holder));
    const paint = (header) => {
      const xcol = rowGet(model, 'x');
      const xField = header.length
        ? dropdown({
          choices: [{ value: '', label: 'First column' }, ...header.map((name) => ({ value: name, label: name }))],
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
      holder.replaceChildren(line('X axis', h('div', { class: 'field' }, xField)), stackLine('Values', yPicker(model, header, xcol || header[0])));
    };
    if (src) {
      paint([]);
      headerOf(src).then((header) => {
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
    onTab(section('Show', ...show), 'more'),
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
const LAYER_TEMPLATES = {
  point: 'Cairo | Cairo',
  route: 'Cairo -> Alexandria | Route',
  line: '30.0, 31.0; 30.1, 31.2 | Line',
  area: '30.0, 31.0; 30.0, 31.3; 30.2, 31.2 | Study area',
  circle: 'Cairo | 50 km | Zone',
  label: '30.0, 31.0 | Label text',
  highlight: 'Egypt | color=#c0392b',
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
  const targetField = (label, placeholder = '') => line(label, plainInput(layer.target, (value) => {
    layer.target = value;
    save(700);
  }, placeholder));
  const dataFile = (accept) => {
    if (layer.target.toLowerCase() === 'here') {
      return stackLine('Typed table', dataGrid(model.body.length ? model.body : ['| Name | Value |', '|---|---|', '| A | 1 |'], (lines) => {
        model.body = lines;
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
    case 'point':
      return [
        targetField('Place', 'Cairo or 30.04, 31.23'),
        nameField(0),
        colour(),
        line('Size', slider({ min: 3, max: 14, value: Number(style('size', 5)), onInput: (value) => put('size', value) })),
        stackLine('Shape', segmented(shapeIcons(), style('shape', 'circle'), (value) => put('shape', value === 'circle' ? '' : value))),
        line('Label', dropdown({ choices: LABEL_SIDES, value: style('label'), onPick: (value) => put('label', value) })),
      ];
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
    case 'route': {
      const stops = layer.target.split(/\s*(?:->|→|=>)\s*/).filter((item) => item !== '');
      const list = h('div', { class: 'stackcol' });
      const write = () => {
        layer.target = stops.join(' -> ');
        save(600);
      };
      stops.forEach((stop, index) => {
        list.append(h(
          'div',
          { class: 'inline-row' },
          plainInput(stop, (value) => {
            stops[index] = value;
            write();
          }, 'Place'),
          h('button', { type: 'button', class: 'round small danger', html: icon('close', 13), title: 'Remove stop', disabled: stops.length < 3, onclick: () => {
            stops.splice(index, 1);
            write();
            again();
          } }),
        ));
      });
      list.append(h('button', { type: 'button', class: 'pill ghost small', html: `${icon('plus', 14)}<span>Stop</span>`, onclick: () => {
        stops.push('');
        write();
        again();
      } }));
      return [
        stackLine('Stops', list),
        nameField(0),
        colour(),
        line('Width', slider({ min: 1, max: 6, step: 0.5, value: Number(style('width', 2)), decimals: 1, onInput: (value) => put('width', value) })),
        dashed(),
        yesNoToggle('Arrow', style('arrow') !== 'no', (on) => put('arrow', on ? '' : 'no')),
        yesNoToggle('Mark stops', style('stops') === 'yes', (on) => put('stops', on ? 'yes' : '')),
      ];
    }
    case 'line':
      return [
        targetField('Points', 'lat, lon; lat, lon'),
        nameField(0),
        colour(),
        line('Width', slider({ min: 1, max: 6, step: 0.5, value: Number(style('width', 2)), decimals: 1, onInput: (value) => put('width', value) })),
        dashed(),
      ];
    case 'area':
      return [
        targetField('Corners', 'lat, lon; lat, lon; ...'),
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
        targetField('Place', 'Cairo'),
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
        targetField('Position', 'lat, lon or a place'),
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
        line('Names from', plainInput(style('label'), (value) => put('label', value), 'property')),
        line('Shade by', plainInput(style('value'), (value) => put('value', value), 'property')),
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
        if (openLayers.has(row)) openLayers.delete(row);
        else openLayers.add(row);
        again();
      },
    }),
    h('button', { type: 'button', class: 'round small danger', html: icon('trash', 14), title: 'Remove layer', onclick: () => {
      model.rows.splice(model.rows.indexOf(row), 1);
      commitPanel(250);
      again();
    } }),
  );
  card.append(head);
  if (open) card.append(h('div', { class: 'layer-body' }, ...layerFields(layer, { save, again, model })));
  return card;
}

async function addLayer(model, kind) {
  let value = LAYER_TEMPLATES[kind];
  if (value === undefined) {
    const accept = kind === 'geojson' ? '.geojson,.json' : '.csv,.tsv,.xlsx,.json';
    const [file] = (await chooseFiles({ accept, title: 'Add map data', purpose: 'data', bytes: true })) || [];
    if (!file) return;
    const path = await upload(file);
    if (!path) return;
    value = FILE_LAYERS[kind] ? `${path} | ${FILE_LAYERS[kind]}` : path;
  }
  const row = { key: kind, value };
  model.rows.push(row);
  openLayers.add(row);
  commitPanel(250);
  renderPanel();
}

function mapPanel(model, body, range) {
  loadPlaces();
  const focus = rowGet(model, 'focus');
  const choices = [...PLACES.regions.map((r) => r.charAt(0).toUpperCase() + r.slice(1)), ...PLACES.countries];
  body.append(
    section(
      'Where',
      tagPicker(focus, choices, (value) => {
        rowSet(model, 'focus', value);
        commitPanel(250);
        renderPanel();
      }),
    ),
    onTab(section(
      null,
      line('Zoom to', plainInput(rowGet(model, 'center'), (value) => {
        rowSet(model, 'center', value);
        commitPanel(700);
      }, 'a place')),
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
  const baseSection = section('Base map', cards(bases, rowGet(model, 'basemap') || 'world', (value) => {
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
    yesNoLine('Palestine', model, 'palestine'),
    yesNoLine('Grid lines', model, 'graticule'),
    yesNoLine('Numbered markers', model, 'numbered'),
    yesNoLine('Key', model, 'legend', { defaultOn: true }),
  );
  const showSection = section('Show', ...showRows);
  const layerRows = model.rows.filter((row) => LAYER_KEYS.includes(row.key));
  const layers = h('div', { class: 'layers' });
  layerRows.forEach((row, index) => layers.append(layerCard(model, row, index)));
  layers.append(dropdown({
    choices: LAYER_KEYS.map((key) => ({ value: key, label: LAYER_TYPES[key].name })),
    value: '',
    label: 'Add layer',
    keep: true,
    className: 'add',
    leading: icon('plus', 15),
    onPick: (key) => addLayer(model, key),
  }));
  body.append(onTab(section('Layers', layers), 'content'), baseSection, detailSection);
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
  const shown = ['focus', 'center', 'span', 'basemap', 'level', 'projection', 'cities', 'capitals', 'names', 'scale', 'north', 'inset', 'palestine', 'graticule', 'numbered', 'legend', 'ratio', 'width', 'align', 'wrap', 'caption', 'source', ...LAYER_KEYS];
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

const DIAGRAM_HINTS = {
  flow: 'Start -> Step -> End',
  tree: 'Root\n  Branch\n    Leaf',
  mindmap: 'Centre\n  Idea\n  Idea',
  timeline: '2000: Event\n2010: Event',
  diagram: 'graph TD\n  A --> B',
};

function diagramPanel(model, body, range) {
  const kind = range.kind;
  const hint = DIAGRAM_HINTS[kind] || 'Mermaid notation';
  if (typeof rowSpec === 'function' && rowSpec(kind)) body.append(rowsSection(model, kind, ROW_TITLES[kind] || 'Content', { placeholder: hint }));
  else body.append(section('Content', bodyArea(model, { label: '', placeholder: hint, mono: true, rows: 9 })));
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
  const hints = { grid: 'Title:\n- point', swot: 'Strengths:\n- point\nWeaknesses:\n- point', figures: 'images/one.png | First\nimages/two.png | Second' };
  body.append(
    typeof rowSpec === 'function' && rowSpec(kind) ? rowsSection(model, kind, names[kind], { placeholder: hints[kind], rows: 8 }) : section('Content', bodyArea(model, { label: names[kind], placeholder: hints[kind], mono: true, rows: 8 })),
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
  const area = h('textarea', { spellcheck: 'false', rows: 3, class: 'mono', placeholder: 'CC(=O)Oc1ccccc1C(=O)O' });
  area.value = rowGet(model, 'smiles');
  area.addEventListener('input', () => {
    rowSet(model, 'smiles', area.value.replace(/\s+/g, ''));
    commitPanel(700);
  });
  const colour = rowGet(model, 'color', 'yes');
  const stereo = rowGet(model, 'stereo', 'no');
  body.append(
    section(
      'Structure',
      stackLine('', area),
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
  } else body.append(section('Score', bodyArea(model, { label: '', placeholder: 'X:1\nK:C\nCDEF|GABc|', mono: true, rows: 8 })));
  body.append(captionSection(model), layoutSection(model, 'diagram', range));
  moreSection(body, model, 'music', ['src', 'caption', 'source', 'width', 'align', 'wrap']);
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
  if (!text || /\\[A-Za-z\\{}[\],;:!|]|[\^_]\{/.test(text) || typeof window.AsciiMath !== 'function') return text;
  try {
    return new window.AsciiMath().parse(text);
  } catch (error) {
    return text;
  }
}

function mathEditor(model) {
  const lines = model.body.filter((line) => line.trim());
  const code = bodyArea(model, { label: '', placeholder: 'E = mc^2', mono: true, rows: 5 });
  const area = code.querySelector('textarea');
  if (lines.length > 1) return code;
  const holder = h('div', { class: 'mf-holder' });
  let field = null;
  const paint = () => {
    code.hidden = Boolean(field);
  };
  area.addEventListener('input', () => {
    if (field) field.value = mathStartTex(model.body);
  });
  loadMathlive().then(() => {
    field = document.createElement('math-field');
    field.className = 'mf-field';
    field.setAttribute('math-virtual-keyboard-policy', 'manual');
    field.value = mathStartTex(lines);
    field.addEventListener('input', () => {
      const tex = field.value.replace(/\\placeholder(?:\[[^\]]*\])?\{[^{}]*\}/g, '');
      model.body = [tex];
      area.value = tex;
      commitPanel(500);
    });
    holder.prepend(field);
    paint();
  }).catch(() => paint());
  paint();
  holder.append(code);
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
  const numbered = Boolean(rowGet(model, 'id')) || rowGet(model, 'n') === 'yes' || rowGet(model, 'numbered') === 'yes';
  const tag = h('div', { class: 'fold-line' }, line('Number as', plainInput(rowGet(model, 'tag'), (value) => {
    rowSet(model, 'tag', value.trim());
    commitPanel(600);
  }, 'Automatic')));
  tag.hidden = !numbered;
  body.append(
    section('Equation', mathEditor(model)),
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
  } else body.append(section('Code', bodyArea(model, { label: '', placeholder: 'print("hello")', mono: true, rows: 10 }), ...parts));
  body.append(captionSection(model, { source: false }));
  moreSection(body, model, range.kind, ['numbers', 'highlight', 'caption', 'src']);
}

const TITLED = new Set(['definition', 'theorem', 'lemma', 'proposition', 'corollary', 'example', 'remark']);

function calloutPanel(model, body, range) {
  body.append(calloutKindSection(model, range));
  if (calloutTitled(model.name)) body.append(section(null, calloutTitleLine(model)));
  if (isProse(range) && !range.uid) body.append(section(null, proseHint()));
  else body.append(section('Text', bodyArea(model, { label: '', placeholder: 'Write it here', rows: 7 })));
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

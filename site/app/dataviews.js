const DATA_FULL = 14;

if (typeof ICONS === 'object' && !ICONS.pencil) ICONS.pencil = '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>';

function dataEase() {
  return typeof MOTION_EASE === 'string' ? MOTION_EASE : 'cubic-bezier(0.16, 1, 0.3, 1)';
}

function dataWide(open) {
  return h('button', { type: 'button', class: 'data-wide', title: 'Open large', 'aria-label': 'Open large', html: icon('expand', 13), onclick: open });
}

function dataDialog(title, build, { wide = false, done = 'Done', onClose = null } = {}) {
  const focus = document.activeElement;
  const view = h('div', { class: 'data-dialog', role: 'dialog', 'aria-modal': 'true', 'aria-label': title });
  const close = () => {
    document.removeEventListener('keydown', keys, true);
    conceal(view, true);
    if (onClose) onClose();
    if (focus && focus.isConnected) focus.focus({ preventScroll: true });
  };
  const keys = (event) => {
    if (event.key !== 'Escape' || (typeof openMenu !== 'undefined' && openMenu)) return;
    event.preventDefault();
    event.stopPropagation();
    close();
  };
  const finish = h('button', { type: 'button', class: 'pill solid data-done', text: done });
  finish.onclick = close;
  const foot = h('div', { class: 'data-dialog-foot' }, finish);
  const card = h('div', { class: `data-card rowsview${wide ? ' wide' : ''}` },
    h('div', { class: 'data-dialog-head' }, h('span', { text: title }), h('button', { type: 'button', class: 'round', title: 'Close', html: icon('close', 16), onclick: close })),
    h('div', { class: 'data-dialog-body' }, build({ close, foot, finish })),
    foot,
  );
  view.append(card);
  view.addEventListener('mousedown', (event) => {
    event.stopPropagation();
    if (event.target === view) close();
  });
  document.addEventListener('keydown', keys, true);
  document.body.append(view);
  const first = card.querySelector('.data-dialog-body :is(input, textarea):not([readonly])');
  if (first) requestAnimationFrame(() => first.focus({ preventScroll: true }));
  return close;
}

function chipsSplit(text, sep) {
  if (sep === '()') return [...String(text || '').matchAll(/\(([^()]*)\)/g)].map((found) => found[1].trim()).filter(Boolean);
  return String(text || '').split(sep === '[ ]' ? /\[\s?\]/ : sep).map((part) => part.trim()).filter(Boolean);
}

function chipsJoin(list, sep) {
  if (sep === '[ ]') return list.map((part) => `[ ] ${part}`).join(' ');
  if (sep === '()') return list.map((part) => `(${part})`).join(', ');
  return list.join(sep === '|' ? ' | ' : `${sep} `);
}

function chipsField(item, field, ctx) {
  const box = h('div', { class: 'chips-edit', 'data-k': field.key });
  const bad = field.sep === '[ ]' ? /[[\]]/g : field.sep === '()' ? /[()]/g : new RegExp(`\\${field.sep}`, 'g');
  let list = chipsSplit(item[field.key], field.sep);
  const save = (structural) => {
    item[field.key] = chipsJoin(list.map((part) => part.replace(bad, ' ').trim()).filter(Boolean), field.sep);
    ctx.changed(structural);
  };
  const size = (input) => {
    if (!ROWS_GROW) input.style.width = `${Math.max(3, input.value.length + 1)}ch`;
  };
  const appear = (node) => {
    if (node && !rowsCalm()) node.animate([{ opacity: 0, transform: 'scale(0.86)' }, { opacity: 1, transform: 'none' }], { duration: 220, easing: dataEase() });
  };
  const add = (text) => {
    const parts = chipsSplit(text, /[;\n\t]/).map((part) => part.replace(bad, ' ').trim()).filter(Boolean);
    if (!parts.length) return;
    list.push(...parts);
    save(true);
    draw();
    appear(box.children[list.length - 1]);
    box.querySelector('.chip-add').focus();
  };
  const drop = (index) => {
    list.splice(index, 1);
    save(true);
    draw();
  };
  const draw = () => {
    box.replaceChildren(...list.map((text, index) => {
      const input = h('input', { type: 'text', class: 'chip-in', spellcheck: 'false', 'aria-label': `${field.add} ${index + 1}` });
      input.value = text;
      size(input);
      input.addEventListener('input', () => {
        list[index] = input.value;
        size(input);
        save(false);
      });
      input.addEventListener('keydown', (event) => {
        if (event.key === 'Enter') {
          event.preventDefault();
          box.querySelector('.chip-add').focus();
        } else if (event.key === 'Backspace' && !input.value) {
          event.preventDefault();
          drop(index);
          const near = box.querySelectorAll('.chip-in')[Math.max(0, index - 1)] || box.querySelector('.chip-add');
          near.focus();
        }
      });
      input.addEventListener('blur', () => {
        if (input.value.trim() || list[index] !== input.value) return;
        drop(index);
      });
      return h('span', { class: 'chip-one' }, input, h('button', { type: 'button', class: 'chip-cut', tabindex: '-1', title: 'Remove', 'aria-label': 'Remove', html: icon('close', 9), onclick: () => drop(index) }));
    }), adder(), ...(known ? [known] : []));
  };
  const known = (field.suggest || []).length ? h('datalist', { id: `chip-list-${(rowsListId += 1)}` }, field.suggest.map((text) => h('option', { value: text }))) : null;
  const adder = () => {
    const input = h('input', { type: 'text', class: 'chip-add', ...(known ? { list: known.id } : {}), spellcheck: 'false', placeholder: `+ ${field.add || 'Add'}`, 'aria-label': `Add ${(field.add || '').toLowerCase()}`.trim() });
    input.addEventListener('keydown', (event) => {
      if ((event.key === 'Enter' || event.key === ';' || (event.key === ',' && field.sep === ',')) && input.value.trim()) {
        event.preventDefault();
        event.stopPropagation();
        add(input.value);
      } else if (event.key === 'Backspace' && !input.value && list.length) {
        event.preventDefault();
        event.stopPropagation();
        drop(list.length - 1);
        box.querySelector('.chip-add').focus();
      }
    });
    input.addEventListener('paste', (event) => {
      const text = (event.clipboardData || window.clipboardData).getData('text/plain');
      if (!/[\n\t;]/.test(text.trim())) return;
      event.preventDefault();
      event.stopPropagation();
      add(text);
    });
    input.addEventListener('blur', () => {
      if (input.value.trim()) add(input.value);
    });
    return input;
  };
  draw();
  return box;
}

const BOX_PART = /^(.*?)(?:\s*\*\s*(\d+(?:\.\d+)?))?\s*(?::\s*(\d+)\s*lines?)?\s*$/i;

function boxesSplit(text, sep = '|') {
  return String(text || '').split(sep).map((part) => {
    const found = part.trim().match(BOX_PART);
    return { label: found[1].trim(), share: Number(found[2]) || 1, lines: Number(found[3]) || 1 };
  });
}

function boxesJoin(list, sep = '|') {
  const bad = sep === ',' ? /[,|*]/g : /[|*]/g;
  return list.map((box) => `${box.label.replace(bad, ' ').trim()}${box.share !== 1 ? ` *${box.share}` : ''}${box.lines > 1 ? `: ${box.lines} lines` : ''}`).join(sep === ',' ? ', ' : ' | ');
}

function boxesField(item, field, ctx) {
  const whole = h('div', { class: `boxes-edit${field.under ? ' under' : ''}`, 'data-k': field.key });
  const row = h('div', { class: 'boxes-row' });
  const tools = h('div', { class: 'boxes-tools' });
  const list = boxesSplit(item[field.key], field.sep);
  let now = -1;
  const save = (structural) => {
    item[field.key] = boxesJoin(list, field.sep);
    ctx.changed(structural);
  };
  const shape = (node, box) => {
    node.style.flexGrow = String(box.share);
    node.style.setProperty('--n', String(Math.min(3, box.lines)));
  };
  const paint = () => {
    const box = list[now];
    tools.replaceChildren(...(box ? [
      h('span', { class: 'boxes-word', text: 'Width' }),
      slider({ min: 1, max: 6, value: box.share, onInput: (value) => {
        box.share = value;
        shape(row.children[now], box);
        save(false);
      } }),
      ...(field.under ? [] : [h('span', { class: 'boxes-word', text: 'Lines' }), stepper({ value: box.lines, min: 1, max: 12, onChange: (value) => {
        box.lines = value;
        shape(row.children[now], box);
        save(false);
      } })]),
    ] : []));
  };
  const pick = (index) => {
    if (now === index && tools.childElementCount) return;
    const fresh = now < 0;
    now = index;
    [...row.children].forEach((node, at) => node.classList.toggle('on', at === index));
    paint();
    if (fresh && !rowsCalm()) growIn(tools);
  };
  const draw = () => {
    row.replaceChildren(...list.map((box, index) => {
      const area = growArea({ class: 'rw-in', placeholder: 'Label', 'aria-label': `Box ${index + 1}` }, box.label);
      area.addEventListener('input', () => {
        if (/\n/.test(area.value)) area.value = area.value.replace(/\s*\n\s*/g, ' ');
        box.label = area.value;
        save(false);
      });
      area.addEventListener('focus', () => pick(index));
      const node = h('div', { class: 'boxes-one' }, area, list.length > 1 ? h('button', { type: 'button', class: 'chip-cut', tabindex: '-1', title: 'Remove box', 'aria-label': 'Remove box', html: icon('close', 9), onclick: () => {
        list.splice(index, 1);
        now = -1;
        tools.replaceChildren();
        save(true);
        draw();
      } }) : null);
      shape(node, box);
      return node;
    }), h('button', { type: 'button', class: 'boxes-add', tabindex: '-1', title: 'Add a box', 'aria-label': 'Add a box', html: icon('plus', 12), onclick: () => {
      list.push({ label: '', share: 1, lines: 1 });
      draw();
      const node = row.children[list.length - 1];
      if (!rowsCalm()) node.animate([{ opacity: 0, transform: 'scaleX(0.6)' }, { opacity: 1, transform: 'none' }], { duration: 260, easing: dataEase() });
      node.querySelector('textarea').focus();
    } }));
  };
  whole.addEventListener('focusout', (event) => {
    if (whole.contains(event.relatedTarget) || now < 0 || event.relatedTarget === null) return;
    now = -1;
    [...row.children].forEach((node) => node.classList.remove('on'));
    tools.replaceChildren();
  });
  draw();
  whole.append(row, tools);
  return whole;
}

function dotsField(item, field, ctx) {
  const names = dataNames(rowRead(ctx.model, field.option));
  const box = h('div', { class: 'dots-edit', 'data-k': field.key });
  const state = new Map();
  const other = [];
  String(item[field.key] || '').split(',').map((part) => part.trim()).filter(Boolean).forEach((part) => {
    const word = part.replace(/\+$/, '').trim();
    const at = /^\d+$/.test(word) ? Number(word) - 1 : names.findIndex((name) => name.toLowerCase() === word.toLowerCase());
    if (at >= 0 && at < names.length) state.set(at, part.endsWith('+') ? 2 : 1);
    else other.push(part);
  });
  names.forEach((name, index) => {
    const button = h('button', { type: 'button', class: 'dot-one', text: name, title: name });
    const paint = () => {
      const value = state.get(index) || 0;
      button.dataset.on = String(value);
      button.setAttribute('aria-pressed', String(value > 0));
    };
    button.addEventListener('click', () => {
      state.set(index, ((state.get(index) || 0) + 1) % 3);
      item[field.key] = [...names.keys()].filter((at) => state.get(at)).map((at) => `${at + 1}${state.get(at) === 2 ? '+' : ''}`).concat(other).join(', ');
      paint();
      ctx.changed(true);
    });
    paint();
    box.append(button);
  });
  return box;
}

function gridEditor(state, emit, { spec = {}, full = false, onWide = null } = {}) {
  const grid = state;
  const fixed = (spec.fixed || []).length;
  const box = h('div', { class: `msheet${spec.wide ? ' texts' : ''}` });
  const inner = h('div', { class: 'ms-inner' });
  const scroll = h('div', { class: 'ms-scroll' }, inner);
  const hi = h('span', { class: 'ms-hi', 'aria-hidden': 'true' });
  const share = h('div', { class: 'ms-share' });
  const foot = h('div', { class: 'rw-foot' });
  let shown = full ? 200 : DATA_FULL;
  const calm = () => rowsCalm();
  const wide = () => Math.max(1, ...grid.rows.filter((row) => !row.note && !row.section).map((row) => row.length));
  const numeric = (c) => {
    if (wide() < 2) return false;
    const filled = grid.rows.slice(1, 60).filter((row) => !row.note && !row.section).map((row) => String(row[c] ?? '').trim()).filter(Boolean);
    return filled.length > 0 && filled.every((text) => /^[-+\u2212]?[$\u00a3\u20ac]?[\d.,]+\s*%?$/.test(text));
  };
  const glide = (cell) => {
    if (!cell) {
      hi.classList.remove('on');
      return;
    }
    const outer = inner.getBoundingClientRect();
    const r = cell.closest('.ms-c').getBoundingClientRect();
    const k = inner.offsetWidth ? outer.width / inner.offsetWidth : 1;
    hi.style.transform = `translate(${(r.left - outer.left) / k}px, ${(r.top - outer.top) / k}px)`;
    hi.style.width = `${r.width / k}px`;
    hi.style.height = `${r.height / k}px`;
    hi.classList.add('on');
  };
  const cellAt = (r, c) => inner.querySelector(`.ms-cell[data-r="${r}"][data-c="${c}"]`);
  const focusCell = (r, c, all = true) => {
    if (r >= shown && r < grid.rows.length) {
      shown = r + 40;
      draw();
    }
    const cell = cellAt(r, c);
    if (!cell) return false;
    cell.focus({ preventScroll: true });
    cell.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    if (all) cell.select();
    return true;
  };
  const step = (r, c, by) => {
    let next = r + by;
    while (next >= 0 && next < grid.rows.length && !cellAt(next, c) && next < shown) next += by;
    return focusCell(next, c);
  };
  const blankRow = () => Array(wide()).fill('');
  const appear = (r) => {
    const row = inner.querySelector(`.ms-row[data-r="${r}"]`);
    if (row && !calm()) row.animate([{ height: '0px', minHeight: '0px', opacity: 0 }, { height: `${row.offsetHeight}px`, minHeight: '0px', opacity: 1 }], { duration: 240, easing: dataEase() });
  };
  const addRow = (at, c = 0) => {
    grid.rows.splice(at, 0, blankRow());
    if (at >= shown) shown = at + 1;
    draw();
    appear(at);
    emit(true);
    focusCell(at, c);
  };
  const addColumn = () => {
    const w = wide();
    grid.rows.forEach((row, r) => {
      if (row.note || row.section) return;
      while (row.length < w) row.push('');
      row.push(r === 0 && spec.col ? `${spec.col} ${w - fixed + (spec.lead ? 0 : 1)}` : '');
    });
    if (grid.sep) grid.sep.push('---');
    draw();
    emit(true);
    const cells = [...inner.querySelectorAll(`.ms-cell[data-c="${w}"]`)].map((cell) => cell.closest('.ms-c'));
    if (!calm()) cells.forEach((cell) => cell.animate([{ opacity: 0, transform: 'translateX(-10px)' }, { opacity: 1, transform: 'none' }], { duration: 240, easing: dataEase() }));
    focusCell(0, w);
  };
  const dropRow = (r) => {
    const row = inner.querySelector(`.ms-row[data-r="${r}"]`);
    const done = () => {
      grid.rows.splice(r, 1);
      if (grid.rows.length < 2) grid.rows.push(blankRow());
      draw();
      emit(true);
    };
    if (!row || calm()) {
      done();
      return;
    }
    row.inert = true;
    row.animate([{ height: `${row.offsetHeight}px`, minHeight: '0px', opacity: 1 }, { height: '0px', minHeight: '0px', opacity: 0 }], { duration: 180, easing: 'cubic-bezier(0.4, 0, 0.2, 1)', fill: 'forwards' }).finished.then(done, done);
  };
  const dropColumn = (c) => {
    grid.rows.forEach((row) => {
      if (!row.note && !row.section) row.splice(c, 1);
    });
    if (grid.rows[0].shares) grid.rows[0].shares.splice(c, 1);
    if (grid.sep) grid.sep.splice(c, 1);
    draw();
    emit(true);
  };
  const fixedName = (r, c) => r === 0 && (spec.lockHead && !(c === 0 && spec.firstFrom) || c === 0 && spec.lockFirst || c > 0 && c <= fixed);
  const clean = (value, r, c) => {
    const text = String(value).replace(/\s*\n\s*/g, ' ');
    if (!spec.sep || spec.sep === '|' || spec.lead === '|') return text.replace(/\|/g, '/');
    if (spec.across ? c === 0 && r > 0 : r === 0) return text.replace(/:(?=\d)/g, '.').replace(/:/g, '');
    if (spec.sep !== ',') return text.split(spec.sep).join(',');
    if (/^[^\d,]*\d{1,3}(,\d{3})+(\.\d+)?[^\d,]*$/.test(text)) return text.replace(/,/g, '');
    return text.replace(/(\d),(?=\d)/g, '$1.').replace(/,/g, ' ');
  };
  const paste = (r, c, text) => {
    const table = tableCsvRows(text, '\t');
    if (!table.length) return;
    table.forEach((cells, i) => {
      const at = r + i;
      while (grid.rows.length <= at) grid.rows.push(blankRow());
      if (grid.rows[at].note || grid.rows[at].section) grid.rows.splice(at, 0, blankRow());
      cells.forEach((value, j) => {
        if (spec.lockHead && c + j >= wide()) return;
        grid.rows.forEach((row, k) => {
          if (row.note || row.section) return;
          while (row.length <= c + j) row.push(k === 0 && spec.col ? `${spec.col} ${row.length + 1}` : '');
        });
        if (grid.sep) while (grid.sep.length < wide()) grid.sep.push('---');
        if (fixedName(at, c + j)) return;
        grid.rows[at][c + j] = clean(value, at, c + j).trim();
      });
    });
    shown = Math.max(shown, Math.min(grid.rows.length, r + table.length + 1));
    draw();
    emit(true);
    focusCell(Math.min(grid.rows.length - 1, r + table.length - 1), c);
  };
  const drag = (event, from) => {
    if (event.button) return;
    event.preventDefault();
    const rows = [...inner.querySelectorAll('.ms-row:not(.head)')];
    const row = rows.find((node) => Number(node.dataset.r) === from);
    if (!row) return;
    const index = rows.indexOf(row);
    const tops = rows.map((node) => node.getBoundingClientRect());
    const k = inner.offsetWidth ? inner.getBoundingClientRect().width / inner.offsetWidth : 1;
    const y0 = event.clientY;
    const top0 = inner.getBoundingClientRect().top;
    let to = index;
    row.classList.add('lifted');
    const move = (next) => {
      const y = next.clientY - inner.getBoundingClientRect().top + top0;
      to = rows.filter((node, at) => at !== index && tops[at].top + tops[at].height / 2 < tops[index].top + tops[index].height / 2 + y - y0).length;
      row.style.translate = `0 ${(y - y0) / k}px`;
      rows.forEach((node, at) => {
        if (node === row) return;
        const push = index < to && at > index && at <= to ? -row.offsetHeight : index > to && at >= to && at < index ? row.offsetHeight : 0;
        node.style.translate = push ? `0 ${push}px` : '';
      });
    };
    const off = grabFollow(move);
    const up = (last) => {
      off();
      if (to !== index) move(last);
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
      window.removeEventListener('pointercancel', up);
      rows.forEach((node) => {
        node.style.translate = '';
      });
      row.classList.remove('lifted');
      if (to === index || last.type === 'pointercancel') return;
      const goal = Number(rows[to].dataset.r);
      const [taken] = grid.rows.splice(from, 1);
      grid.rows.splice(goal, 0, taken);
      draw();
      emit(true);
    };
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
    window.addEventListener('pointercancel', up);
  };
  const keys = (event, r, c) => {
    const cell = event.currentTarget;
    const w = wide();
    const last = grid.rows.length - 1;
    const whole = cell.selectionStart === 0 && cell.selectionEnd === cell.value.length;
    const start = cell.selectionStart === 0 && cell.selectionEnd === 0;
    const end = cell.selectionStart === cell.value.length && cell.selectionEnd === cell.value.length;
    const go = (done) => {
      if (done) event.preventDefault();
    };
    if (event.key === 'Tab' && !event.shiftKey && r === last && c === w - 1) {
      event.preventDefault();
      addRow(last + 1, 0);
    } else if (event.key === 'Tab') {
      event.preventDefault();
      const across = c + (event.shiftKey ? -1 : 1);
      if (across >= 0 && across < w) focusCell(r, across);
      else if (event.shiftKey) step(r, w - 1, -1);
      else step(r, 0, 1);
    } else if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      if (r === last) addRow(last + 1, c);
      else step(r, c, 1);
    } else if (event.key === 'ArrowDown' && !event.altKey) go(step(r, c, 1));
    else if (event.key === 'ArrowUp' && !event.altKey) go(step(r, c, -1));
    else if (event.key === 'ArrowLeft' && (whole || start) && c > 0) go(focusCell(r, c - 1));
    else if (event.key === 'ArrowRight' && (whole || end) && c < w - 1) go(focusCell(r, c + 1));
    else if (event.key === 'Backspace' && !cell.value && r > 0 && grid.rows.length > 2 && grid.rows[r].every((text) => !String(text ?? '').trim())) {
      event.preventDefault();
      dropRow(r);
      setTimeout(() => focusCell(Math.max(1, r - 1), c), calm() ? 0 : 200);
    }
  };
  const width = (c) => {
    if (!spec.share || !grid.rows[0].shares) return;
    const shares = grid.rows[0].shares;
    const name = grid.rows[0][c];
    share.replaceChildren(h('span', { class: 'boxes-word', text: `Width of ${String(name || '').trim() || 'column'}` }), slider({ min: 1, max: 6, value: Number(shares[c]) || 1, onInput: (value) => {
      shares[c] = value === 1 ? '' : String(value);
      emit(false);
    } }));
  };
  const cellFor = (row, r, c) => {
    const head = r === 0;
    const locked = fixedName(r, c);
    const props = { class: `ms-cell${!head && numeric(c) || head && numeric(c) ? ' num' : ''}`, 'data-r': String(r), 'data-c': String(c), 'aria-label': head ? `Column ${c + 1} name` : `Row ${r}, ${grid.rows[0][c] || `column ${c + 1}`}` };
    if (head && spec.name) props.placeholder = spec.name;
    const cell = spec.wide && !head ? growArea(props, String(row[c] ?? '')) : h('input', { type: 'text', spellcheck: 'false', ...props });
    cell.value = row[c] ?? '';
    if (locked) {
      cell.readOnly = true;
      cell.tabIndex = -1;
    }
    cell.addEventListener('focus', () => {
      if (locked) return;
      glide(cell);
      width(c);
    });
    cell.addEventListener('input', () => {
      if (/\n/.test(cell.value)) cell.value = cell.value.replace(/\s*\n\s*/g, ' ');
      row[c] = clean(cell.value, r, c);
      const right = numeric(c);
      inner.querySelectorAll(`.ms-cell[data-c="${c}"]`).forEach((other) => other.classList.toggle('num', right));
      if (spec.wide) glide(cell);
      emit(false);
    });
    cell.addEventListener('blur', () => {
      if (cell.value !== String(row[c] ?? '')) cell.value = row[c] ?? '';
    });
    cell.addEventListener('keydown', (event) => keys(event, r, c));
    cell.addEventListener('paste', (event) => {
      const text = (event.clipboardData || window.clipboardData).getData('text/plain');
      if (!/[\t\n]/.test(text.trim())) return;
      event.preventDefault();
      paste(r, c, text);
    });
    const wrap = h('div', { class: 'ms-c' }, cell);
    if (head && !locked && wide() > 1 && c > fixed - (fixed ? 0 : 1) && (c > 0 || !spec.lead)) wrap.append(h('button', { type: 'button', class: 'ms-hcut', tabindex: '-1', html: icon('close', 10), title: 'Remove column', 'aria-label': `Remove column ${c + 1}`, onclick: () => dropColumn(c) }));
    return wrap;
  };
  const line = (row, r) => {
    const node = h('div', { class: `ms-row${r === 0 ? ' head' : ''}${row.section ? ' group' : ''}`, 'data-r': String(r), hidden: Boolean(row.note) });
    if (r === 0) node.append(h('span', { class: 'ms-grab', 'aria-hidden': 'true' }));
    else node.append(h('button', { type: 'button', class: 'ms-grab', tabindex: '-1', title: 'Drag to move', 'aria-label': 'Move row', html: icon('grip', 13), onpointerdown: (event) => drag(event, r) }));
    if (row.section) {
      const cell = h('input', { type: 'text', class: 'ms-cell', spellcheck: 'false', 'data-r': String(r), 'data-c': '0', 'aria-label': 'Heading' });
      cell.value = row[0];
      cell.addEventListener('focus', () => glide(cell));
      cell.addEventListener('input', () => {
        row[0] = cell.value.replace(/:/g, '');
        emit(false);
      });
      cell.addEventListener('keydown', (event) => {
        if (event.key !== 'Enter' && event.key !== 'ArrowDown') return;
        event.preventDefault();
        if (!step(r, 0, 1)) addRow(r + 1);
      });
      node.append(h('div', { class: 'ms-c' }, cell));
    } else for (let c = 0; c < wide(); c += 1) node.append(cellFor(row, r, c));
    if (r === 0) node.append(h('span', { class: 'ms-cut', 'aria-hidden': 'true' }));
    else node.append(h('button', { type: 'button', class: 'ms-cut', tabindex: '-1', html: icon('close', 11), title: 'Remove row', 'aria-label': 'Remove row', onclick: () => dropRow(r) }));
    return node;
  };
  const widths = (w) => {
    const sample = grid.rows.slice(0, 80).filter((row) => !row.note && !row.section);
    const made = Array.from({ length: w }, (_, c) => {
      const texts = sample.map((row, r) => (r ? String(row[c] ?? '') : String(row[c] ?? '').slice(0, 9)));
      const longest = Math.max(3, ...texts.map((text) => text.length));
      const word = Math.max(...texts.map((text) => Math.max(...text.split(/\s+/).map((part) => part.length))));
      if (spec.wide && c) return [spec.wide, Math.min(40, longest)];
      return [Math.round(Math.min(c ? 96 : 118, Math.max(c ? 44 : 64, (spec.wide ? word : longest) * 7.4 + 21))), Math.min(26, longest)];
    });
    const figures = made.map((_, c) => c).filter((c) => c && !spec.wide && numeric(c));
    const even = Math.max(0, ...figures.map((c) => made[c][0]));
    const rest = made.reduce((total, [least], c) => total + (figures.includes(c) ? even : least), 0);
    figures.forEach((c) => {
      if (rest <= ROWS_ROOM) made[c][0] = even;
      made[c][1] = 6;
    });
    return { tracks: made.map(([least, share]) => `minmax(${least}px, ${share}fr)`).join(' '), room: made.reduce((total, [least]) => total + least, 0) };
  };
  const draw = () => {
    const w = wide();
    grid.rows.forEach((row) => {
      if (row.note || row.section) return;
      while (row.length < w) row.push('');
    });
    const { tracks, room } = widths(w);
    inner.style.setProperty('--tracks', tracks);
    inner.style.minWidth = `${room + 26}px`;
    inner.replaceChildren(hi, ...grid.rows.slice(0, shown).map(line));
    hi.classList.remove('on');
    const more = grid.rows.length - shown;
    foot.replaceChildren(...[
      more > 0 ? h('button', { type: 'button', class: 'rw-add ms-more', html: `<span>Show all ${grid.rows.length - 1} rows</span>`, onclick: () => {
        if (onWide) onWide();
        else {
          shown += 200;
          draw();
        }
      } }) : null,
      h('button', { type: 'button', class: 'rw-add', 'data-add': 'row', html: `${icon('plus', 14)}<span>${spec.row || 'Row'}</span>`, onclick: () => addRow(grid.rows.length) }),
      spec.col === '' ? null : h('button', { type: 'button', class: 'rw-add', 'data-add': 'column', html: `${icon('plus', 14)}<span>${spec.col || 'Column'}</span>`, onclick: addColumn }),
      spec.section ? h('button', { type: 'button', class: 'rw-add', 'data-add': 'section', html: `${icon('plus', 14)}<span>${spec.section}</span>`, onclick: () => {
        grid.rows.push(Object.assign(['Heading'], { section: true }));
        shown = Math.max(shown, grid.rows.length);
        draw();
        emit(true);
        focusCell(grid.rows.length - 1, 0);
      } }) : null,
      onWide ? dataWide(onWide) : null,
    ].filter(Boolean));
  };
  box.addEventListener('focusout', (event) => {
    if (!box.contains(event.relatedTarget)) glide(null);
  });
  draw();
  box.append(scroll);
  return h('div', { class: 'rw-hold' }, box, share, foot);
}

function pairView(state, emit, { editor, model }) {
  const box = h('div', { class: 'pair-edit' });
  editor.names.forEach((name, index) => {
    const option = editor.options[index];
    const label = h('input', { type: 'text', class: 'pair-name', spellcheck: 'false', placeholder: name, 'aria-label': `${name} heading` });
    label.value = option ? rowRead(model, option) : '';
    label.readOnly = !option;
    label.addEventListener('input', () => {
      rowSet(model, option, label.value);
      emit(false);
    });
    const area = growArea({ class: 'data-text', rows: '3', placeholder: 'Type here', 'aria-label': name }, state.parts[index]);
    citeDress(area);
    area.addEventListener('input', () => {
      state.parts[index] = area.value;
      emit(false);
    });
    box.append(h('div', { class: 'pair-one' }, option ? label : h('span', { class: 'pair-name', text: name }), area));
  });
  return box;
}

function textView(state, emit, { editor, model, title }) {
  const area = growArea({ class: `data-text${editor.exact ? ' exact' : ''}`, rows: '3', placeholder: 'Type here', 'aria-label': editor.label || title }, state.text);
  if (!editor.exact) citeDress(area);
  area.addEventListener('input', () => {
    state.text = area.value;
    emit(false);
  });
  return h('div', { class: 'text-edit' }, h('div', { class: 'data-label' }, h('span', { text: editor.label || title }), editor.picks ? textPicks(editor.picks, (value) => {
    area.value = value;
    area.dispatchEvent(new Event('input', { bubbles: true }));
    rowsFit(area);
  }) : null), area);
}

function textPicks(picks, onPick) {
  return dropdown({ choices: picks.map(([label, value]) => ({ value, label })), value: '', label: 'Examples', keep: true, className: 'picks', onPick });
}

function scriptView(state, emit, { editor }) {
  const names = new Map(editor.kinds);
  const list = h('div', { class: 'script-list' });
  const foot = h('div', { class: 'rw-foot' });
  const people = () => [...new Set(state.filter((item) => item.type === 'who' || item.type === 'line').map((item) => String(item.type === 'who' ? item.text : item.who).trim()).filter(Boolean))];
  const listId = `script-${rowsListId += 1}`;
  const data = h('datalist', { id: listId });
  const focus = (index, end = false) => {
    const area = list.querySelector(`.script-row[data-i="${index}"] :is(input, textarea)`);
    if (!area) return;
    area.focus({ preventScroll: true });
    area.scrollIntoView({ block: 'nearest' });
    if (end) area.setSelectionRange(area.value.length, area.value.length);
  };
  const add = (index, type) => {
    state.splice(index, 0, { type, text: '', ...(type === 'line' ? { who: '' } : {}) });
    draw();
    const row = list.querySelector(`.script-row[data-i="${index}"]`);
    if (row && !rowsCalm()) row.animate([{ opacity: 0, transform: 'translateY(-6px)' }, { opacity: 1, transform: 'none' }], { duration: 240, easing: dataEase() });
    emit(true);
    focus(index);
  };
  const cut = (index) => {
    state.splice(index, 1);
    draw();
    emit(true);
    focus(Math.max(0, index - 1), true);
  };
  const after = (item) => {
    if (editor.next[item.type] !== 'line') return editor.next[item.type];
    return 'line';
  };
  const row = (item, index) => {
    const pick = dropdown({ choices: editor.kinds.map(([value, label]) => ({ value, label })), value: item.type, className: 'script-kind', onPick: (value) => {
      item.type = value;
      if (value === 'line' && item.who === undefined) item.who = '';
      draw();
      emit(true);
      focus(index);
    } });
    const parts = [pick];
    if (item.type === 'line') {
      const who = h('input', { type: 'text', class: 'script-who', spellcheck: 'false', placeholder: 'Name', list: listId, 'aria-label': 'Name' });
      who.value = item.who;
      who.addEventListener('input', () => {
        item.who = who.value.replace(/:/g, '');
        emit(false);
      });
      parts.push(who);
    }
    if (item.type !== 'page') {
      const area = item.type === 'who'
        ? h('input', { type: 'text', class: 'script-text', spellcheck: 'false', placeholder: names.get(item.type), list: listId, 'aria-label': names.get(item.type) })
        : growArea({ class: 'script-text', placeholder: names.get(item.type), 'aria-label': names.get(item.type) }, item.text);
      area.value = item.text;
      area.addEventListener('input', () => {
        item.text = item.type === 'say' || item.type === 'act' && editor.next.who ? area.value : area.value.replace(/\n/g, ' ');
        emit(false);
      });
      area.addEventListener('keydown', (event) => {
        if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
          event.preventDefault();
          add(index + 1, after(item));
        } else if (event.key === 'Backspace' && !area.value && !item.who) {
          event.preventDefault();
          cut(index);
        }
      });
      parts.push(area);
    }
    return h('div', { class: `script-row is-${item.type}`, 'data-i': String(index) }, ...parts, h('button', { type: 'button', class: 'rw-cut', tabindex: '-1', title: 'Remove', 'aria-label': 'Remove', html: icon('close', 11), onclick: () => cut(index) }));
  };
  const draw = () => {
    if (!state.length) state.push({ type: editor.buttons[0], text: '' });
    data.replaceChildren(...people().map((name) => h('option', { value: name })));
    list.replaceChildren(...state.map(row));
  };
  foot.append(...editor.buttons.map((type) => h('button', { type: 'button', class: 'rw-add', 'data-add': type, html: `${icon('plus', 14)}<span>${names.get(type)}</span>`, onclick: () => add(state.length, type) })));
  draw();
  return h('div', { class: 'rw-hold' }, h('div', { class: 'script-edit' }, list, data), foot);
}

function chordWords(item) {
  const words = [];
  for (const found of item.text.matchAll(/\S+/g)) words.push({ at: found.index, end: found.index + found[0].length, text: found[0] });
  return words;
}

function chordsView(state, emit) {
  const list = h('div', { class: 'chord-list' });
  const foot = h('div', { class: 'rw-foot' });
  const kinds = { line: 'Line', head: 'Heading', gap: 'Space' };
  let known = null;
  const names = () => {
    if (!known) known = [...new Set(state.flatMap((item) => (item.chords || []).map((chord) => chord.name)))].slice(0, 7);
    return known;
  };
  const ask = (item, word, button) => {
    const within = item.chords.filter((chord) => chord.at >= word.at && chord.at < word.end);
    const input = h('input', { type: 'text', class: 'chord-ask', spellcheck: 'false', autocomplete: 'off', placeholder: 'C', 'aria-label': `Chord above ${word.text}`, list: '' });
    input.value = within[0] ? within[0].name : '';
    let done = false;
    const finish = (keep) => {
      if (done) return;
      done = true;
      if (keep) {
        const name = input.value.replace(/[[\]]/g, '').trim();
        if (within[0]) {
          if (name) within[0].name = name;
          else item.chords.splice(item.chords.indexOf(within[0]), 1);
        } else if (name) item.chords.push({ at: word.at, name });
        known = null;
        emit(true);
      }
      draw();
    };
    input.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' || event.key === 'Tab') {
        event.preventDefault();
        const index = state.indexOf(item);
        const words = chordWords(item);
        const next = words[words.findIndex((one) => one.at === word.at) + (event.shiftKey ? -1 : 1)];
        finish(true);
        if (event.key !== 'Tab' || !next) return;
        const target = list.querySelector(`.chord-row[data-i="${index}"] .chord-word[data-at="${next.at}"]`);
        if (target) target.click();
      } else if (event.key === 'Escape') {
        event.stopPropagation();
        finish(false);
      }
    });
    input.addEventListener('blur', () => finish(true));
    const picks = names().length ? h('span', { class: 'chord-picks' }, ...names().map((name) => h('button', { type: 'button', text: name, onmousedown: (event) => {
      event.preventDefault();
      input.value = name;
      finish(true);
    } }))) : null;
    button.querySelector('.chord-name').replaceChildren(input);
    if (picks) button.append(picks);
    input.focus();
    input.select();
  };
  const row = (item, index) => {
    const cut = h('button', { type: 'button', class: 'rw-cut', tabindex: '-1', title: 'Remove', 'aria-label': 'Remove', html: icon('close', 11), onclick: () => {
      state.splice(index, 1);
      draw();
      emit(true);
    } });
    if (item.type === 'gap') return h('div', { class: 'chord-row is-gap', 'data-i': String(index) }, h('span', { text: 'Space' }), cut);
    const input = growArea({ class: 'chord-text', placeholder: kinds[item.type], 'aria-label': kinds[item.type] }, item.text);
    input.addEventListener('input', () => {
      const text = input.value.replace(/\n/g, ' ').replace(/[[\]]/g, '');
      if (item.chords) {
        let head = 0;
        while (head < text.length && head < item.text.length && text[head] === item.text[head]) head += 1;
        const shift = text.length - item.text.length;
        item.chords.forEach((chord) => {
          if (chord.at >= head + Math.max(0, -shift) && chord.at > head) chord.at = Math.max(head, chord.at + shift);
          else if (chord.at > text.length) chord.at = text.length;
        });
      }
      item.text = text;
      if (item.chords) paint(item, words);
      emit(false);
    });
    input.addEventListener('keydown', (event) => {
      if (event.key === 'Enter' && !event.isComposing) {
        event.preventDefault();
        state.splice(index + 1, 0, { type: 'line', text: '', chords: [] });
        draw();
        emit(true);
        const next = list.querySelector(`.chord-row[data-i="${index + 1}"] .chord-text`);
        if (next) next.focus();
      } else if (event.key === 'Backspace' && !input.value && state.length > 1) {
        event.preventDefault();
        cut.click();
        const near = list.querySelector(`.chord-row[data-i="${Math.max(0, index - 1)}"] .chord-text`);
        if (near) near.focus();
      }
    });
    if (item.type === 'head') return h('div', { class: 'chord-row is-head', 'data-i': String(index) }, input, cut);
    const words = h('div', { class: 'chord-words' });
    paint(item, words);
    const node = h('div', { class: `chord-row${item.text.trim() ? '' : ' typing'}`, 'data-i': String(index) }, words, input, cut, h('button', { type: 'button', class: 'chord-pen', tabindex: '-1', title: 'Edit words', 'aria-label': 'Edit words', html: icon('pencil', 12), onclick: () => {
      node.classList.add('typing');
      input.focus();
      rowsFit(input);
    } }));
    input.addEventListener('blur', () => node.classList.toggle('typing', !item.text.trim()));
    return node;
  };
  const paint = (item, words) => {
    words.replaceChildren(...chordWords(item).map((word) => {
      const chord = item.chords.find((one) => one.at >= word.at && one.at < word.end);
      const button = h('span', { class: `chord-word${chord ? ' on' : ''}`, 'data-at': String(word.at), role: 'button', tabindex: '-1', title: 'Add a chord' }, h('span', { class: 'chord-name', text: chord ? chord.name : '+' }), h('span', { text: word.text }));
      button.addEventListener('click', () => {
        if (!button.querySelector('input')) ask(item, word, button);
      });
      return button;
    }));
  };
  const draw = () => {
    if (!state.length) state.push({ type: 'line', text: '', chords: [] });
    list.replaceChildren(...state.map(row));
  };
  Object.entries(kinds).forEach(([type, label]) => foot.append(h('button', { type: 'button', class: 'rw-add', html: `${icon('plus', 14)}<span>${label}</span>`, onclick: () => {
    state.push({ type, text: '', ...(type === 'line' ? { chords: [] } : {}) });
    draw();
    emit(true);
    const last = list.lastElementChild.querySelector('.chord-text');
    if (last) last.focus();
  } })));
  draw();
  return h('div', { class: 'rw-hold' }, h('div', { class: 'chord-edit' }, list), foot);
}

function recordsView(state, emit, { editor }) {
  const list = h('div', { class: 'records' });
  const draw = () => {
    if (!state.length) state.push(Object.fromEntries(editor.fields.map(([key]) => [key, ''])));
    list.replaceChildren(...state.map((item, index) => h('div', { class: 'record' },
      ...editor.fields.map(([key, label]) => {
        const area = growArea({ class: 'rw-in', placeholder: '', 'aria-label': label }, item[key]);
        area.addEventListener('input', () => {
          item[key] = area.value.replace(/\n/g, ' ');
          emit(false);
        });
        return h('label', { class: 'record-line' }, h('span', { text: label }), area);
      }),
      state.length > 1 ? h('button', { type: 'button', class: 'rw-cut', tabindex: '-1', title: 'Remove', 'aria-label': 'Remove', html: icon('close', 11), onclick: () => {
        state.splice(index, 1);
        draw();
        emit(true);
      } }) : null,
    )));
  };
  draw();
  return h('div', { class: 'rw-hold' }, list, h('div', { class: 'rw-foot' }, h('button', { type: 'button', class: 'rw-add', html: `${icon('plus', 14)}<span>${editor.add}</span>`, onclick: () => {
    state.push(Object.fromEntries(editor.fields.map(([key]) => [key, ''])));
    draw();
    const last = list.lastElementChild;
    if (!rowsCalm()) last.animate([{ opacity: 0, transform: 'translateY(-6px)' }, { opacity: 1, transform: 'none' }], { duration: 240, easing: dataEase() });
    last.querySelector('textarea').focus();
  } })));
}

function partsView(state, emit, { editor }) {
  const list = h('div', { class: 'parts-edit' });
  const foot = h('div', { class: 'rw-foot' });
  const draw = () => {
    list.replaceChildren(...state.map((part, index) => {
      let name;
      if (part.mark) {
        name = h('input', { type: 'text', class: 'pair-name', spellcheck: 'false', placeholder: 'Name', 'aria-label': 'Name' });
        name.value = part.title;
        name.addEventListener('input', () => {
          part.title = name.value;
          emit(false);
        });
      } else name = h('span', { class: 'pair-name', text: part.label || '' });
      const cut = part.mark ? h('button', { type: 'button', class: 'rw-cut', tabindex: '-1', title: 'Remove', 'aria-label': 'Remove', html: icon('close', 11), onclick: () => {
        state.splice(index, 1);
        draw();
        emit(true);
      } }) : null;
      let field;
      if (part.rows) field = gridEditor(part, () => emit(false), { spec: { row: 'Row', col: part.named ? 'Column' : '', lockHead: !part.named } });
      else {
        field = growArea({ class: 'data-text', rows: '2', placeholder: 'Type here', 'aria-label': part.title || part.label || '' }, part.text);
        citeDress(field);
        field.addEventListener('input', () => {
          part.text = field.value;
          emit(false);
        });
      }
      return h('div', { class: 'pair-one' }, h('div', { class: 'pair-head' }, name, cut), field);
    }));
  };
  foot.append(...editor.add.map(([title, kind]) => h('button', { type: 'button', class: 'rw-add', html: `${icon('plus', 14)}<span>${title.replace(/\s\d+$/, '')}</span>`, onclick: () => {
    const part = editor.blank(title, kind);
    const at = editor.place ? editor.place(state) : state.length;
    state.splice(at, 0, part);
    draw();
    emit(true);
    const node = list.children[at];
    if (!rowsCalm()) node.animate([{ opacity: 0, transform: 'translateY(-6px)' }, { opacity: 1, transform: 'none' }], { duration: 240, easing: dataEase() });
    const first = node.querySelector(':is(.data-text, .ms-row:not(.head) .ms-cell)');
    if (first) first.focus();
  } })));
  draw();
  return h('div', { class: 'rw-hold' }, list, foot);
}

function matrixField(item, field, ctx) {
  const box = h('div', { class: 'mx', 'data-k': field.key });
  const comma = String(item[field.key]).includes(',');
  const grid = String(item[field.key] || ' ,;,').split(';').map((row) => (row.includes(',') ? row.split(',') : row.trim().split(/\s+/)).map((cell) => cell.trim()));
  const across = () => Math.max(1, ...grid.map((row) => row.length));
  const save = (structural) => {
    const wide = comma || grid.some((row) => row.some((cell) => /\s/.test(cell.trim())));
    item[field.key] = grid.some((row) => row.some((cell) => cell.trim())) ? grid.map((row) => row.map((cell) => cell.replace(/[,;[\]]/g, ' ').trim() || '0').join(wide ? ', ' : ' ')).join('; ') : '';
    ctx.changed(structural);
  };
  const cells = h('div', { class: 'mx-cells' });
  const at = (r, c) => cells.querySelector(`[data-r="${r}"][data-c="${c}"]`);
  const draw = () => {
    const w = across();
    grid.forEach((row) => {
      while (row.length < w) row.push('');
    });
    cells.style.setProperty('--n', String(w));
    cells.replaceChildren(...grid.flatMap((row, r) => row.map((text, c) => {
      const input = h('input', { type: 'text', class: 'rw-in mx-in', spellcheck: 'false', 'data-r': String(r), 'data-c': String(c), 'aria-label': `Row ${r + 1}, column ${c + 1}` });
      input.value = text;
      input.addEventListener('focus', () => input.select());
      input.addEventListener('input', () => {
        row[c] = input.value;
        save(false);
      });
      input.addEventListener('keydown', (event) => {
        const next = event.key === 'ArrowDown' ? at(r + 1, c) : event.key === 'ArrowUp' ? at(r - 1, c) : null;
        if (!next) return;
        event.preventDefault();
        event.stopPropagation();
        next.focus();
      });
      input.addEventListener('paste', (event) => {
        const table = tableCsvRows((event.clipboardData || window.clipboardData).getData('text/plain'), '\t');
        if (table.length < 2 && (table[0] || []).length < 2) return;
        event.preventDefault();
        event.stopPropagation();
        table.forEach((line, i) => {
          while (grid.length <= r + i) grid.push([]);
          line.forEach((value, j) => {
            grid[r + i][c + j] = value;
          });
        });
        grid.forEach((line) => {
          for (let j = 0; j < line.length; j += 1) line[j] = line[j] ?? '';
        });
        save(true);
        draw();
      });
      return input;
    })));
  };
  const size = (label, less, more) => h('span', { class: 'mx-size' }, h('span', { text: prettyKey(label) }),
    h('button', { type: 'button', class: 'rw-tool', title: `Fewer ${label}`, 'aria-label': `Fewer ${label}`, html: icon('minus', 12), onclick: less }),
    h('button', { type: 'button', class: 'rw-tool', title: `More ${label}`, 'aria-label': `More ${label}`, html: icon('plus', 12), onclick: more }));
  const change = (work) => () => {
    work();
    save(true);
    draw();
  };
  box.append(cells, h('div', { class: 'mx-sizes' },
    size('columns', change(() => across() > 1 && grid.forEach((row) => row.pop())), change(() => across() < 8 && grid.forEach((row) => row.push('')))),
    size('rows', change(() => grid.length > 1 && grid.pop()), change(() => grid.length < 8 && grid.push(Array(across()).fill(''))))));
  draw();
  return box;
}

Object.assign(ROW_FIELDS, { matrix: matrixField, chips: chipsField, boxes: boxesField, dots: dotsField, mark: markCell, place: placeCell });

function bagView(state, save, { editor }) {
  return h('div', { class: 'opt-chips' }, chipsField(state, { key: 'value', sep: ',', add: editor.spec.add }, { changed: save }));
}

const DATA_VIEWS = { bag: bagView, pair: pairView, text: textView, script: scriptView, chords: chordsView, records: recordsView, parts: partsView };

function dataFirst(kind) {
  const template = TEMPLATES.find((item) => item.id === kind && item.kind === kind && item.lines) || TEMPLATES.find((item) => item.kind === kind && item.lines);
  return template && template.lines ? template.lines.slice() : null;
}

function dataAgain(kind, model) {
  const range = S.panel && S.panel.range;
  const fresh = dataFirst(kind);
  if (!range || !fresh) return;
  const before = linesOf(range).slice();
  const sample = parseBlock(kind, fresh);
  if (model.kind === 'raw' || sample.kind === 'raw') setRangeLines(range, fresh);
  else {
    model.body = sample.body.slice();
    setRangeLines(range, serializeBlock(model));
  }
  S.panel.model = parseBlock(range.kind, linesOf(range));
  schedule(150);
  renderPanel();
  toast('Started again', false, [{ label: 'Undo', run: () => {
    setRangeLines(range, before);
    schedule(150);
    if (!S.panel || S.panel.range !== range) return;
    S.panel.model = parseBlock(range.kind, before);
    renderPanel();
  } }]);
}

function dataFix(kind, model, whole) {
  const range = S.panel && S.panel.range;
  if (!range) return;
  const source = whole ? linesOf(range).slice() : model.body.slice();
  dataDialog('Fix it as text', ({ close, foot, finish }) => {
    const area = h('textarea', { class: 'data-text data-fix', rows: '14', spellcheck: 'false', 'aria-label': 'Text' });
    area.value = source.join('\n');
    finish.textContent = 'Save';
    finish.onclick = () => {
      const lines = area.value.split('\n');
      if (whole) {
        setRangeLines(range, lines);
        S.panel.model = parseBlock(range.kind, lines);
        schedule(150);
      } else {
        model.body = lines;
        commitPanel(150);
      }
      close();
      renderPanel();
    };
    foot.prepend(h('button', { type: 'button', class: 'pill ghost', text: 'Cancel', onclick: close }));
    return area;
  });
}

function dataLost(kind, model, whole = model.kind === 'raw') {
  return h('div', { class: 'data-lost' },
    h('strong', { text: 'This part could not be read' }),
    h('div', { class: 'data-lost-do' },
      h('button', { type: 'button', class: 'pill solid small', text: 'Fix it as text', onclick: () => dataFix(kind, model, whole) }),
      dataFirst(kind) ? h('button', { type: 'button', class: 'pill ghost small', text: 'Start again', onclick: () => dataAgain(kind, model) }) : null,
    ),
  );
}

function dataEditorNode(made, model, kind, title, { full = false, onWide = null, onSave = null } = {}) {
  const { editor, state } = made;
  const save = (structural) => {
    dataSave(made, model);
    commitPanel(structural ? 200 : 600);
    if (onSave) onSave();
  };
  if (editor.view === 'list') return rowsEditor({ items: state, spec: editor.spec, model, onChange: save, title, onWide, full });
  if (editor.view === 'grid') return gridEditor(state, save, { spec: { ...editor.spec, kind }, full, onWide });
  return DATA_VIEWS[editor.view](state, save, { editor, model, title });
}

function dataRoomy(made) {
  const { editor, state } = made;
  if (editor.view === 'grid') return true;
  if (editor.view !== 'list' || !editor.spec.types.item || editor.spec.inline) return false;
  return editor.spec.types.item.fields.filter((field) => field.key && !field.line).length > 3 || state.length > 12;
}

function blockData(model, kind, title = 'Content') {
  const holder = h('div', { class: 'sec data-sec', 'aria-label': title });
  const known = dataKnown(kind);
  const made = known ? dataOpen(kind, model) : { editor: textKind({ label: title }), state: { text: model.body.join('\n') } };
  if (!made) {
    holder.append(dataLost(kind, model));
    return holder;
  }
  const { editor, state } = made;
  if (editor.view === 'list' && editor.spec.form) {
    holder.append(...rowsForm(editor.spec, state, model, (structural) => {
      dataSave(made, model);
      commitPanel(structural ? 200 : 600);
    }));
    if (!(editor.spec.add || []).length && !state.length) return holder;
  }
  const open = () => dataDialog(title === 'Content' ? 'Data' : title, () => dataEditorNode(dataOpen(kind, model), model, kind, title, { full: true }), { wide: true, onClose: () => {
    if (S.panel && S.panel.model === model) renderPanel();
  } });
  holder.classList.add(`is-${editor.view}`);
  holder.append(dataEditorNode(made, model, kind, title, { onWide: dataRoomy(made) ? open : null }));
  return holder;
}

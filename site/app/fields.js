const FIELDS = {
  calm: window.matchMedia('(prefers-reduced-motion: reduce)'),
  scrolled: 0,
  cal: null,
};

const FIELDS_PICK = 'input[type=number], input[type=date], input[type=range], input[type=checkbox], input[type=search], input[type=file], select, textarea';
const FIELDS_SKIP = '[data-native], .ProseMirror, [contenteditable="true"]';
const FIELDS_EASE = 'cubic-bezier(0.22, 1, 0.36, 1)';
const FIELDS_WEEK = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
const FIELDS_WEEK_LONG = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'];
const FIELDS_MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const FIELDS_HEAD = ['M', 'T', 'W', 'T', 'F', 'S', 'S'];
const FIELDS_CAL_ICON = '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><rect x="3.5" y="5" width="17" height="15.5" rx="3"/><path d="M3.5 10h17M8 3v4M16 3v4"/></svg>';
const FIELDS_TICK = '<svg viewBox="0 0 16 16" width="13" height="13" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><path pathLength="1" d="M3.4 8.7l3 2.9 6.2-6.7"/></svg>';

function fieldsCalm() {
  return FIELDS.calm.matches;
}

function fieldsMove(node, frames, options) {
  if (fieldsCalm() || !node.animate) return null;
  return node.animate(frames, options);
}

function fieldsNative(el, name) {
  for (let proto = Object.getPrototypeOf(el); proto; proto = Object.getPrototypeOf(proto)) {
    const found = Object.getOwnPropertyDescriptor(proto, name);
    if (found) return found;
  }
  return null;
}

function fieldsHook(el, names, after) {
  names.forEach((name) => {
    const native = fieldsNative(el, name);
    if (!native || !native.set) return;
    Object.defineProperty(el, name, {
      configurable: true,
      enumerable: true,
      get() {
        return native.get.call(el);
      },
      set(next) {
        native.set.call(el, next);
        after();
      },
    });
  });
}

function fieldsEmit(el, change = true) {
  el.dispatchEvent(new Event('input', { bubbles: true }));
  if (change) el.dispatchEvent(new Event('change', { bubbles: true }));
}

function fieldsLabel(el) {
  if (el.getAttribute('aria-label')) return el.getAttribute('aria-label');
  const label = el.labels && el.labels[0];
  if (label) {
    const copy = label.cloneNode(true);
    copy.querySelectorAll('input, select, button, textarea, [data-nf-ui]').forEach((node) => node.remove());
    const text = copy.textContent.trim();
    if (text) return text;
  }
  const line = el.closest('.line, .cvnum');
  const named = line && line.querySelector(':scope > label, :scope > span');
  if (named && named.textContent.trim()) return named.textContent.trim();
  return el.title || el.placeholder || '';
}

function fieldsWatchAttrs(el, names, after) {
  new MutationObserver(after).observe(el, { attributes: true, attributeFilter: names });
}

function fieldsUpgrade(root) {
  if (!root || root.nodeType !== 1) return;
  const found = (root.matches(FIELDS_PICK) ? [root] : [...root.querySelectorAll(FIELDS_PICK)]).filter((el) => !el.dataset.nf && el.parentNode && !el.closest(FIELDS_SKIP));
  const looks = new Map(found.filter((el) => el.tagName === 'TEXTAREA').map((el) => [el, fieldsAreaLook(el)]));
  found.forEach((el) => {
    const kind = el.tagName === 'SELECT' ? 'select' : el.tagName === 'TEXTAREA' ? 'textarea' : el.type;
    const make = { number: fieldsNumber, date: fieldsDate, range: fieldsRange, checkbox: fieldsCheck, search: fieldsSearch, file: fieldsFile, select: fieldsSelect, textarea: fieldsArea }[kind];
    if (!make) return;
    el.dataset.nf = kind;
    make(el, looks.get(el));
  });
}

function fieldsDecimals(value) {
  const text = String(value);
  if (/e-/i.test(text)) return Number(text.split(/e-/i)[1]) || 0;
  return (text.split('.')[1] || '').length;
}

function fieldsNumber(input) {
  const compact = Boolean(input.closest('.num-wrap, .cvnum, .rw, .rw-sec')) || input.hasAttribute('data-compact');
  const box = h('span', { class: `nf-num${compact ? ' compact' : ''}`, 'data-nf-ui': 'number' });
  const well = h('span', { class: 'nf-well' });
  const roll = h('span', { class: 'nf-roll', 'aria-hidden': 'true' });
  const less = compact ? null : h('button', { type: 'button', class: 'round small nf-step nf-less', tabindex: '-1', 'aria-label': 'Less', html: icon('minus', 14) });
  const more = compact ? null : h('button', { type: 'button', class: 'round small nf-step nf-more', tabindex: '-1', 'aria-label': 'More', html: icon('plus', 14) });
  input.parentNode.insertBefore(box, input);
  well.append(input, roll);
  box.append(...[less, well, more].filter(Boolean));
  input.classList.add('nf-in');
  input.setAttribute('autocomplete', 'off');
  if (!input.placeholder) input.placeholder = 'Auto';
  if (!input.getAttribute('aria-label')) {
    const name = fieldsLabel(input);
    if (name && !(input.labels && input.labels.length)) input.setAttribute('aria-label', name);
  }
  let shown = null;
  let rollTimer = 0;
  let typed = false;
  const bounds = () => {
    const min = input.min === '' ? -Infinity : Number(input.min);
    const max = input.max === '' ? Infinity : Number(input.max);
    const any = !input.step || input.step === 'any';
    const step = any ? 1 : Number(input.step) || 1;
    return { min, max, step, any, base: Number.isFinite(min) ? min : 0 };
  };
  const cells = (text) => [...text].map((char) => h('span', { class: 'nf-d' }, h('i', { text: char })));
  const bump = () => {
    fieldsMove(roll, [{ transform: 'translateX(0)' }, { transform: 'translateX(3px)' }, { transform: 'translateX(-2px)' }, { transform: 'translateX(0)' }], { duration: 220, easing: 'ease-out' });
  };
  const rolling = () => {
    box.classList.add('rolling');
    clearTimeout(rollTimer);
    rollTimer = setTimeout(() => box.classList.remove('rolling'), 380);
  };
  const paint = (animate) => {
    const next = input.value;
    const old = shown;
    shown = next;
    const { min, max } = bounds();
    const value = Number(next);
    box.classList.toggle('empty', next === '');
    box.classList.toggle('disabled', input.disabled);
    box.hidden = input.hidden;
    if (less) less.disabled = input.disabled || (next !== '' && value <= min);
    if (more) more.disabled = input.disabled || (next !== '' && value >= max);
    if (!animate || old === null || old === next || fieldsCalm() || !box.isConnected) {
      roll.replaceChildren(...cells(next));
      return;
    }
    const up = Number.isFinite(Number(old)) && old !== '' ? value >= Number(old) : true;
    const before = [...old];
    const after = [...next];
    roll.replaceChildren();
    after.forEach((char, index) => {
      const cell = h('span', { class: 'nf-d' }, h('i', { text: char }));
      roll.append(cell);
      const at = before.length - (after.length - index);
      const prev = at >= 0 ? before[at] : '';
      if (prev === char) return;
      const delay = (after.length - 1 - index) * 28;
      const from = up ? 72 : -72;
      fieldsMove(cell.firstChild, [{ transform: `translateY(${from}%)`, opacity: 0 }, { transform: 'translateY(0)', opacity: 1 }], { duration: 300, delay, easing: FIELDS_EASE, fill: 'backwards' });
      if (!prev) return;
      const gone = h('i', { class: 'gone', text: prev });
      cell.append(gone);
      const leave = fieldsMove(gone, [{ transform: 'translateY(0)', opacity: 1 }, { transform: `translateY(${-from}%)`, opacity: 0 }], { duration: 220, delay, easing: 'cubic-bezier(0.4, 0, 1, 1)', fill: 'forwards' });
      if (leave) leave.finished.then(() => gone.remove(), () => gone.remove());
      else gone.remove();
    });
    rolling();
  };
  const nudge = (direction, times = 1, change = true) => {
    if (input.disabled || input.readOnly) return false;
    const { min, max, step, any, base } = bounds();
    const current = input.value === '' || !Number.isFinite(Number(input.value)) ? null : Number(input.value);
    let next = current === null ? (direction > 0 ? (Number.isFinite(min) && min > 0 ? min : step) : 0) : current + direction * step * times;
    if (current !== null && !any) next = base + Math.round((next - base) / step) * step;
    next = Math.min(max, Math.max(min, next));
    const places = Math.min(10, Math.max(fieldsDecimals(any ? 1 : step), fieldsDecimals(Number.isFinite(base) ? base : 0), any && current !== null ? fieldsDecimals(current) : 0));
    const out = String(Number(next.toFixed(places)));
    if (out === input.value) {
      bump();
      return false;
    }
    typed = false;
    input.value = out;
    fieldsEmit(input, change);
    return true;
  };
  box.nudge = nudge;
  const hold = (button, direction) => {
    let timer = 0;
    const stop = () => {
      clearTimeout(timer);
      timer = 0;
      button.classList.remove('pressed');
    };
    button.addEventListener('mousedown', (event) => event.preventDefault());
    button.addEventListener('pointerdown', (event) => {
      if (event.button !== 0 || button.disabled) return;
      event.preventDefault();
      button.classList.add('pressed');
      nudge(direction);
      let wait = 420;
      const again = () => {
        if (!nudge(direction)) return stop();
        wait = Math.max(45, wait * 0.78);
        timer = setTimeout(again, wait);
      };
      timer = setTimeout(again, wait);
      window.addEventListener('pointerup', stop, { once: true });
      button.addEventListener('pointerleave', stop, { once: true });
    });
    button.addEventListener('click', (event) => {
      if (event.detail === 0) nudge(direction);
    });
  };
  if (less) hold(less, -1);
  if (more) hold(more, 1);
  fieldsHook(input, ['value', 'valueAsNumber'], () => paint(!typed));
  input.addEventListener('input', (event) => {
    if (event.isTrusted) {
      typed = true;
      box.classList.remove('rolling');
      paint(false);
    } else if (shown !== input.value) paint(false);
  });
  input.addEventListener('focus', () => box.classList.add('focus'));
  input.addEventListener('blur', () => {
    box.classList.remove('focus');
    typed = false;
    const { min, max } = bounds();
    if (input.value === '' || !Number.isFinite(Number(input.value))) return;
    const value = Number(input.value);
    const fixed = Math.min(max, Math.max(min, value));
    if (fixed !== value) {
      input.value = String(fixed);
      fieldsEmit(input);
    }
  });
  input.addEventListener('keydown', (event) => {
    const keys = { ArrowUp: 1, ArrowDown: -1, PageUp: 10, PageDown: -10 };
    if (!(event.key in keys) || event.altKey || event.ctrlKey || event.metaKey) return;
    event.preventDefault();
    const amount = keys[event.key] * (event.shiftKey ? 10 : 1);
    nudge(Math.sign(amount), Math.abs(amount));
    requestAnimationFrame(() => input.select());
  });
  let hoverAt = 0;
  let wheel = 0;
  well.addEventListener('pointerenter', () => {
    hoverAt = performance.now();
    wheel = 0;
  });
  well.addEventListener(
    'wheel',
    (event) => {
      if (input.disabled || event.ctrlKey || Math.abs(event.deltaY) <= Math.abs(event.deltaX)) return;
      const focused = document.activeElement === input;
      if (!focused && (performance.now() - hoverAt < 240 || performance.now() - FIELDS.scrolled < 400)) return;
      event.preventDefault();
      event.stopPropagation();
      if (event.deltaMode === 1 || Math.abs(event.deltaY) >= 50) {
        wheel = 0;
        nudge(event.deltaY < 0 ? 1 : -1);
        return;
      }
      wheel += event.deltaY;
      if (Math.abs(wheel) < 60) return;
      nudge(wheel < 0 ? 1 : -1);
      wheel = 0;
    },
    { passive: false },
  );
  let pointer = null;
  well.addEventListener('pointerdown', (event) => {
    pointer = event.pointerId;
  });
  well.addEventListener('mousedown', (event) => {
    if (event.button !== 0 || input.disabled || document.activeElement === input) return;
    event.preventDefault();
    const x0 = event.clientX;
    const y0 = event.clientY;
    let moved = false;
    let ticks = 0;
    let changed = false;
    const move = (e) => {
      const dx = e.clientX - x0;
      const dy = e.clientY - y0;
      if (!moved && Math.abs(dx) + Math.abs(dy) < 4) return;
      if (!moved) {
        moved = true;
        box.classList.add('dragging');
        try {
          well.setPointerCapture(pointer);
        } catch {
          pointer = null;
        }
      }
      const now = Math.trunc((dx - dy) / 7);
      if (now === ticks) return;
      if (nudge(Math.sign(now - ticks), Math.abs(now - ticks), false)) changed = true;
      ticks = now;
    };
    const up = () => {
      window.removeEventListener('mousemove', move);
      box.classList.remove('dragging');
      if (moved) {
        if (changed) input.dispatchEvent(new Event('change', { bubbles: true }));
        return;
      }
      input.focus({ preventScroll: true });
      input.select();
    };
    window.addEventListener('mousemove', move);
    window.addEventListener('mouseup', up, { once: true });
  });
  fieldsWatchAttrs(input, ['disabled', 'min', 'max', 'step', 'hidden', 'readonly'], () => paint(false));
  paint(false);
}

function fieldsIso(date) {
  const pad = (value) => String(value).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function fieldsParse(value) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(value || ''));
  if (!match) return null;
  const date = new Date(Number(match[1]), Number(match[2]) - 1, Number(match[3]));
  return Number.isNaN(date.getTime()) ? null : date;
}

function fieldsToday() {
  const now = new Date();
  return new Date(now.getFullYear(), now.getMonth(), now.getDate());
}

function fieldsShift(date, days = 0, months = 0) {
  if (!months) return new Date(date.getFullYear(), date.getMonth(), date.getDate() + days);
  const last = new Date(date.getFullYear(), date.getMonth() + months + 1, 0).getDate();
  return new Date(date.getFullYear(), date.getMonth() + months, Math.min(date.getDate(), last));
}

function fieldsSameDay(a, b) {
  return Boolean(a && b) && a.getFullYear() === b.getFullYear() && a.getMonth() === b.getMonth() && a.getDate() === b.getDate();
}

function fieldsLong(date) {
  return `${FIELDS_WEEK_LONG[date.getDay()]} ${date.getDate()} ${FIELDS_MONTHS[date.getMonth()]} ${date.getFullYear()}`;
}

function fieldsWords(date, always = false) {
  const year = !always && date.getFullYear() === new Date().getFullYear() ? '' : ` ${date.getFullYear()}`;
  return [FIELDS_WEEK[date.getDay()], `${date.getDate()} ${FIELDS_MONTHS[date.getMonth()].slice(0, 3)}${year}`];
}

function fieldsDate(input) {
  const button = h('button', { type: 'button', class: 'nf-date', 'data-nf-ui': 'date', 'aria-haspopup': 'dialog', 'aria-expanded': 'false' });
  const text = h('span', { class: 'nf-date-text' });
  button.append(text, h('span', { class: 'nf-date-icon', html: FIELDS_CAL_ICON }));
  input.parentNode.insertBefore(button, input);
  input.classList.add('nf-held');
  input.tabIndex = -1;
  input.setAttribute('aria-hidden', 'true');
  const name = fieldsLabel(input);
  let words = null;
  const face = (parts) => (parts ? [h('b', { text: parts[0] }), h('span', { text: parts[1] })] : [h('span', { text: 'Set date' })]);
  const paint = (animate) => {
    const date = fieldsParse(input.value);
    const parts = date ? fieldsWords(date, input.dataset.year === 'always') : null;
    const key = parts ? parts.join(' ') : '';
    button.classList.toggle('empty', !date);
    button.disabled = input.disabled;
    button.hidden = input.hidden;
    button.setAttribute('aria-label', `${name ? `${name}: ` : ''}${date ? fieldsLong(date) : 'none'}`);
    if (key === words) return;
    const first = words === null;
    words = key;
    const line = h('span', { class: 'nf-date-line' }, ...face(parts));
    const old = text.querySelector('.nf-date-line:not(.gone)');
    text.querySelectorAll('.nf-date-line.gone').forEach((gone) => gone.remove());
    if (!animate || first || !old || fieldsCalm()) {
      text.replaceChildren(line);
      return;
    }
    old.classList.add('gone');
    text.append(line);
    fieldsMove(line, [{ transform: 'translateY(70%)', opacity: 0 }, { transform: 'translateY(0)', opacity: 1 }], { duration: 320, easing: FIELDS_EASE });
    const leave = fieldsMove(old, [{ transform: 'translateY(0)', opacity: 1 }, { transform: 'translateY(-70%)', opacity: 0 }], { duration: 200, easing: 'cubic-bezier(0.4, 0, 1, 1)', fill: 'forwards' });
    if (leave) leave.finished.then(() => old.remove(), () => old.remove());
    else old.remove();
  };
  fieldsHook(input, ['value', 'valueAsDate', 'valueAsNumber'], () => paint(true));
  input.addEventListener('input', () => paint(true));
  button.addEventListener('click', () => {
    if (FIELDS.cal && FIELDS.cal.input === input) fieldsCalClose();
    else fieldsCalOpen(input, button);
  });
  button.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      if (!FIELDS.cal) fieldsCalOpen(input, button);
    } else if ((event.key === 'Delete' || event.key === 'Backspace') && input.value) {
      event.preventDefault();
      input.value = '';
      fieldsEmit(input);
    }
  });
  fieldsWatchAttrs(input, ['disabled', 'hidden', 'min', 'max'], () => paint(false));
  paint(false);
}

function fieldsCalClose(instant = false) {
  const cal = FIELDS.cal;
  if (!cal) return;
  FIELDS.cal = null;
  cal.stop();
  cal.button.classList.remove('open');
  cal.button.setAttribute('aria-expanded', 'false');
  const inside = cal.node.contains(document.activeElement);
  if (inside && cal.button.isConnected) cal.button.focus({ preventScroll: true });
  const node = cal.node;
  node.classList.add('closing');
  const leave = instant ? null : fieldsMove(node, [{ opacity: 1, transform: 'translateY(0) scale(1)' }, { opacity: 0, transform: `translateY(${cal.above ? 4 : -4}px) scale(0.96)` }], { duration: 150, easing: 'cubic-bezier(0.4, 0, 1, 1)', fill: 'forwards' });
  if (!leave) {
    node.remove();
    return;
  }
  leave.finished.then(() => node.remove(), () => node.remove());
  setTimeout(() => node.remove(), 400);
}

function fieldsPurge(holder) {
  holder.querySelectorAll(':scope > .gone').forEach((node) => {
    node.getAnimations().forEach((animation) => animation.cancel());
    node.remove();
  });
  [...holder.children].forEach((node) => node.getAnimations().forEach((animation) => animation.finish()));
}

function fieldsLeave(node, frames, options) {
  node.classList.add('gone');
  const leave = fieldsMove(node, frames, { ...options, fill: 'forwards' });
  if (!leave) {
    node.remove();
    return;
  }
  leave.finished.then(() => node.remove(), () => node.remove());
}

function fieldsCalOpen(input, button) {
  fieldsCalClose(true);
  const today = fieldsToday();
  const picked = fieldsParse(input.value);
  const min = fieldsParse(input.min);
  const max = fieldsParse(input.max);
  const start = picked || today;
  const cal = { input, button, level: 'days', view: new Date(start.getFullYear(), start.getMonth(), 1), focus: start, above: false };
  const node = h('div', { class: 'nf-cal', role: 'dialog', 'aria-label': fieldsLabel(input) || 'Date', 'data-nf-ui': 'calendar' });
  const title = h('button', { type: 'button', class: 'nf-cal-title' });
  const prev = h('button', { type: 'button', class: 'round small nf-cal-nav prev', html: icon('chevron', 16) });
  const next = h('button', { type: 'button', class: 'round small nf-cal-nav next', html: icon('chevron', 16) });
  const head = h('div', { class: 'nf-cal-head' }, title, h('span', { class: 'nf-cal-navs' }, prev, next));
  const pages = h('div', { class: 'nf-cal-pages' });
  const allowed = (date) => (!min || date >= min) && (!max || date <= max);
  const decade = (year) => Math.floor(year / 10) * 10;
  const pageStart = (date, level = cal.level) => {
    if (level === 'days') return new Date(date.getFullYear(), date.getMonth(), 1);
    if (level === 'months') return new Date(date.getFullYear(), 0, 1);
    return new Date(decade(date.getFullYear()), 0, 1);
  };
  const pageOf = (date, level = cal.level) => {
    if (level === 'days') return date.getFullYear() * 12 + date.getMonth();
    if (level === 'months') return date.getFullYear();
    return decade(date.getFullYear()) / 10;
  };
  const keyOf = (date, level = cal.level) => {
    if (level === 'days') return fieldsIso(date);
    if (level === 'months') return fieldsIso(date).slice(0, 7);
    return String(date.getFullYear());
  };
  const step = { days: 1, months: 12, years: 120 };
  const choose = (date) => {
    if (!allowed(date)) return;
    const value = fieldsIso(date);
    if (input.value !== value) {
      input.value = value;
      fieldsEmit(input);
    }
    pages.querySelectorAll('.nf-day.on').forEach((day) => day.classList.remove('on'));
    const cell = pages.querySelector(`.nf-cal-grid:not(.gone) .nf-day[data-v="${value}"]`);
    if (cell) cell.classList.add('on', 'fresh');
    setTimeout(() => FIELDS.cal === cal && fieldsCalClose(), fieldsCalm() ? 0 : 240);
  };
  const quick = (label, date) => h('button', { type: 'button', class: 'pill quiet small nf-cal-quick', text: label, disabled: !allowed(date), onclick: () => choose(date) });
  const clear = h('button', {
    type: 'button',
    class: 'pill quiet small nf-cal-clear',
    text: 'Clear',
    disabled: !picked,
    onclick: () => {
      if (input.value) {
        input.value = '';
        fieldsEmit(input);
      }
      fieldsCalClose();
    },
  });
  const past = input.dataset.quick === 'past';
  const quicks = past ? [quick('Today', today), quick('Yesterday', fieldsShift(today, -1))] : [quick('In a week', fieldsShift(today, 7)), quick('In a month', fieldsShift(today, 0, 1))];
  const foot = h('div', { class: 'nf-cal-foot' }, ...quicks, h('span', { class: 'nf-cal-gap' }), clear);
  const buildDays = () => {
    const year = cal.view.getFullYear();
    const month = cal.view.getMonth();
    const offset = (new Date(year, month, 1).getDay() + 6) % 7;
    const chosen = fieldsParse(input.value);
    const grid = h('div', { class: 'nf-cal-grid days', role: 'grid', 'aria-label': `${FIELDS_MONTHS[month]} ${year}` });
    grid.append(h('div', { class: 'nf-cal-week', 'aria-hidden': 'true' }, ...FIELDS_HEAD.map((letter) => h('span', { text: letter }))));
    for (let row = 0; row < 6; row += 1) {
      const line = h('div', { class: 'nf-cal-row', role: 'row', style: `--i:${row}` });
      for (let col = 0; col < 7; col += 1) {
        const date = new Date(year, month, 1 - offset + row * 7 + col);
        const on = fieldsSameDay(date, chosen);
        const now = fieldsSameDay(date, today);
        line.append(
          h(
            'button',
            {
              type: 'button',
              role: 'gridcell',
              class: `nf-day${date.getMonth() !== month ? ' out' : ''}${on ? ' on' : ''}${now ? ' today' : ''}`,
              tabindex: fieldsSameDay(date, cal.focus) ? '0' : '-1',
              'data-v': fieldsIso(date),
              'aria-label': fieldsLong(date),
              'aria-selected': on ? 'true' : 'false',
              'aria-current': now ? 'date' : null,
              disabled: !allowed(date),
            },
            h('span', { text: String(date.getDate()) }),
          ),
        );
      }
      grid.append(line);
    }
    return grid;
  };
  const buildCells = () => {
    const chosen = fieldsParse(input.value);
    const months = cal.level === 'months';
    const year = cal.view.getFullYear();
    const first = months ? 0 : year - 1;
    const grid = h('div', { class: `nf-cal-grid ${cal.level}`, role: 'grid', 'aria-label': months ? String(year) : `${year}s` });
    for (let row = 0; row < 4; row += 1) {
      const line = h('div', { class: 'nf-cal-row', role: 'row', style: `--i:${row}` });
      for (let col = 0; col < 3; col += 1) {
        const index = first + row * 3 + col;
        const date = months ? new Date(year, index, 1) : new Date(index, cal.focus.getMonth(), 1);
        const last = months ? new Date(year, index + 1, 0) : new Date(index, 11, 31);
        const span = months ? new Date(year, index, 1) : new Date(index, 0, 1);
        const key = keyOf(date);
        const on = Boolean(chosen) && keyOf(chosen) === key;
        const now = keyOf(today) === key;
        const open = (!min || last >= min) && (!max || span <= max);
        line.append(
          h(
            'button',
            {
              type: 'button',
              role: 'gridcell',
              class: `nf-cell${!months && decade(index) !== year ? ' out' : ''}${on ? ' on' : ''}${now ? ' today' : ''}`,
              tabindex: keyOf(cal.focus) === key ? '0' : '-1',
              'data-v': key,
              'aria-label': months ? `${FIELDS_MONTHS[index]} ${year}` : String(index),
              'aria-selected': on ? 'true' : 'false',
              disabled: !open,
            },
            h('span', { text: months ? FIELDS_MONTHS[index].slice(0, 3) : String(index) }),
          ),
        );
      }
      grid.append(line);
    }
    return grid;
  };
  const caption = () => {
    const year = cal.view.getFullYear();
    if (cal.level === 'days') return h('span', { class: 'nf-cal-caption' }, h('b', { text: FIELDS_MONTHS[cal.view.getMonth()] }), h('span', { text: ` ${year}` }));
    if (cal.level === 'months') return h('span', { class: 'nf-cal-caption' }, h('b', { text: String(year) }));
    return h('span', { class: 'nf-cal-caption' }, h('b', { text: `${year}s` }));
  };
  const label = (text) => {
    const words = { days: ['Previous month', 'Next month', 'Choose month'], months: ['Previous year', 'Next year', 'Choose year'], years: ['Previous decade', 'Next decade', ''] }[cal.level];
    prev.setAttribute('aria-label', words[0]);
    next.setAttribute('aria-label', words[1]);
    title.disabled = cal.level === 'years';
    if (words[2]) title.setAttribute('aria-label', `${words[2]}, ${text}`);
    else title.removeAttribute('aria-label');
    node.dataset.level = cal.level;
  };
  const centre = (cell) => {
    if (!cell) return '50% 50%';
    let x = cell.offsetWidth / 2;
    let y = cell.offsetHeight / 2;
    for (let at = cell; at && at !== pages; at = at.offsetParent) {
      x += at.offsetLeft;
      y += at.offsetTop;
    }
    return `${x.toFixed(1)}px ${y.toFixed(1)}px`;
  };
  const show = (kind = '', direction = 0, from = null) => {
    fieldsPurge(pages);
    fieldsPurge(title);
    const old = pages.querySelector('.nf-cal-grid');
    const oldTitle = title.querySelector('.nf-cal-caption');
    const grid = cal.level === 'days' ? buildDays() : buildCells();
    const fresh = caption();
    pages.append(grid);
    title.append(fresh);
    label(fresh.textContent.trim());
    if (!old || !kind || fieldsCalm()) {
      if (old) old.remove();
      if (oldTitle) oldTitle.remove();
      return;
    }
    if (kind === 'slide') {
      const shift = direction * 46;
      fieldsLeave(old, [{ transform: 'translateX(0)', opacity: 1 }, { transform: `translateX(${-shift}%)`, opacity: 0 }], { duration: 240, easing: FIELDS_EASE });
      fieldsMove(grid, [{ transform: `translateX(${shift}%)`, opacity: 0 }, { transform: 'translateX(0)', opacity: 1 }], { duration: 320, easing: FIELDS_EASE });
      if (oldTitle) fieldsLeave(oldTitle, [{ transform: 'translateX(0)', opacity: 1 }, { transform: `translateX(${-direction * 24}px)`, opacity: 0 }], { duration: 180, easing: FIELDS_EASE });
      fieldsMove(fresh, [{ transform: `translateX(${direction * 24}px)`, opacity: 0 }, { transform: 'translateX(0)', opacity: 1 }], { duration: 280, easing: FIELDS_EASE });
      return;
    }
    const inward = kind === 'in';
    const origin = inward ? centre(from) : centre(grid.querySelector('[tabindex="0"]'));
    old.style.transformOrigin = origin;
    grid.style.transformOrigin = origin;
    fieldsLeave(old, [{ transform: 'scale(1)', opacity: 1 }, { transform: `scale(${inward ? 2.4 : 0.35})`, opacity: 0 }], { duration: 260, easing: FIELDS_EASE });
    fieldsMove(grid, [{ transform: `scale(${inward ? 0.35 : 2.4})`, opacity: 0 }, { transform: 'scale(1)', opacity: 1 }], { duration: 360, easing: FIELDS_EASE });
    if (oldTitle) fieldsLeave(oldTitle, [{ transform: 'translateY(0)', opacity: 1 }, { transform: `translateY(${inward ? -10 : 10}px)`, opacity: 0 }], { duration: 180, easing: FIELDS_EASE });
    fieldsMove(fresh, [{ transform: `translateY(${inward ? 10 : -10}px)`, opacity: 0 }, { transform: 'translateY(0)', opacity: 1 }], { duration: 300, easing: FIELDS_EASE });
  };
  const focusCell = (focus = true) => {
    const grid = pages.querySelector('.nf-cal-grid:not(.gone)');
    const key = keyOf(cal.focus);
    grid.querySelectorAll('[data-v]').forEach((cell) => cell.setAttribute('tabindex', cell.dataset.v === key ? '0' : '-1'));
    const cell = grid.querySelector(`[data-v="${key}"]`);
    if (cell && focus) cell.focus({ preventScroll: true });
  };
  const focusAt = (date) => {
    let target = date;
    if (cal.level === 'days' && min && target < min) target = min;
    if (cal.level === 'days' && max && target > max) target = max;
    const delta = pageOf(target) - pageOf(cal.view);
    cal.focus = target;
    if (delta) {
      cal.view = pageStart(target);
      show('slide', Math.sign(delta));
    }
    focusCell();
  };
  const turn = (direction) => {
    cal.focus = fieldsShift(cal.focus, 0, direction * step[cal.level]);
    cal.view = pageStart(cal.focus);
    show('slide', direction);
    focusCell(node.contains(document.activeElement) && document.activeElement.closest('.nf-cal-grid') !== null);
  };
  const zoomOut = () => {
    if (cal.level === 'years') return;
    cal.level = cal.level === 'days' ? 'months' : 'years';
    cal.view = pageStart(cal.focus);
    show('out');
    focusCell();
  };
  const zoomIn = (cell) => {
    const key = cell.dataset.v;
    if (cal.level === 'months') {
      const [year, month] = key.split('-').map(Number);
      cal.focus = new Date(year, month - 1, Math.min(cal.focus.getDate(), new Date(year, month, 0).getDate()));
      cal.level = 'days';
    } else {
      const year = Number(key);
      cal.focus = new Date(year, cal.focus.getMonth(), Math.min(cal.focus.getDate(), new Date(year, cal.focus.getMonth() + 1, 0).getDate()));
      cal.level = 'months';
    }
    cal.view = pageStart(cal.focus);
    show('in', 0, cell);
    focusCell();
  };
  prev.addEventListener('click', () => turn(-1));
  next.addEventListener('click', () => turn(1));
  title.addEventListener('click', zoomOut);
  pages.addEventListener('click', (event) => {
    const cell = event.target.closest('.nf-day, .nf-cell');
    if (!cell || cell.disabled || cell.closest('.gone')) return;
    if (cell.classList.contains('nf-day')) choose(fieldsParse(cell.dataset.v));
    else zoomIn(cell);
  });
  pages.addEventListener('pointermove', (event) => {
    node.classList.remove('keyed');
    const cell = event.target.closest('.nf-day, .nf-cell');
    if (!cell) return;
    const rect = cell.getBoundingClientRect();
    const scale = rect.width / (cell.offsetWidth || rect.width);
    cell.style.setProperty('--x', `${(event.clientX - rect.left) / scale}px`);
    cell.style.setProperty('--y', `${(event.clientY - rect.top) / scale}px`);
  });
  node.addEventListener('keydown', (event) => {
    event.stopPropagation();
    if (event.key === 'Escape') {
      event.preventDefault();
      fieldsCalClose();
      return;
    }
    const cell = event.target.closest('.nf-day, .nf-cell');
    if (!cell) return;
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      if (cell.disabled) return;
      if (cal.level === 'days') choose(fieldsParse(cell.dataset.v));
      else zoomIn(cell);
      return;
    }
    const at = cal.focus;
    const unit = cal.level === 'days' ? (days) => fieldsShift(at, days) : (count) => fieldsShift(at, 0, count * (cal.level === 'months' ? 1 : 12));
    const rows = cal.level === 'days' ? 7 : 3;
    const moves = {
      ArrowLeft: () => unit(-1),
      ArrowRight: () => unit(1),
      ArrowUp: () => unit(-rows),
      ArrowDown: () => unit(rows),
      PageUp: () => fieldsShift(at, 0, -step[cal.level] * (event.shiftKey && cal.level === 'days' ? 12 : 1)),
      PageDown: () => fieldsShift(at, 0, step[cal.level] * (event.shiftKey && cal.level === 'days' ? 12 : 1)),
    };
    if (cal.level === 'days') {
      moves.Home = () => fieldsShift(at, -((at.getDay() + 6) % 7));
      moves.End = () => fieldsShift(at, 6 - ((at.getDay() + 6) % 7));
    }
    if (!moves[event.key]) return;
    event.preventDefault();
    node.classList.add('keyed');
    focusAt(moves[event.key]());
  });
  node.addEventListener('mousedown', (event) => {
    if (!event.target.closest('button')) event.preventDefault();
  });
  node.addEventListener('focusout', (event) => {
    const to = event.relatedTarget;
    if (to && !node.contains(to) && to !== button && FIELDS.cal === cal) fieldsCalClose();
  });
  node.append(head, pages, foot);
  show();
  if (typeof popLayer === 'function') node.style.zIndex = String(popLayer(button, 130));
  (button.closest('.keys-back') || document.body).append(node);
  const place = () => {
    if (!button.isConnected) {
      fieldsCalClose(true);
      return;
    }
    const rect = button.getBoundingClientRect();
    const box = node.getBoundingClientRect();
    const scale = box.width / (node.offsetWidth || box.width) || 1;
    const room = window.innerHeight - rect.bottom;
    cal.above = room < box.height + 14 && rect.top > room;
    const left = Math.max(12, Math.min(rect.left, window.innerWidth - box.width - 12));
    const top = cal.above ? Math.max(8, rect.top - box.height - 6) : rect.bottom + 6;
    node.style.left = `${left / scale}px`;
    node.style.top = `${top / scale}px`;
    const x = Math.max(16, Math.min(box.width - 16, rect.left + Math.min(rect.width, box.width) / 2 - left));
    node.style.transformOrigin = `${(x / scale).toFixed(1)}px ${cal.above ? `${(box.height / scale).toFixed(1)}px` : '0px'}`;
    node.classList.toggle('above', cal.above);
  };
  place();
  const outside = (event) => {
    if (!node.contains(event.target) && !button.contains(event.target)) fieldsCalClose();
  };
  const scrolled = (event) => {
    if (!node.contains(event.target)) place();
  };
  const escape = (event) => {
    if (event.key !== 'Escape') return;
    event.preventDefault();
    event.stopPropagation();
    fieldsCalClose();
  };
  const watch = () => {
    if (FIELDS.cal !== cal) return;
    if (!button.isConnected) fieldsCalClose(true);
    else requestAnimationFrame(watch);
  };
  document.addEventListener('pointerdown', outside, true);
  window.addEventListener('keydown', escape, true);
  window.addEventListener('resize', place);
  window.addEventListener('scroll', scrolled, true);
  cal.stop = () => {
    document.removeEventListener('pointerdown', outside, true);
    window.removeEventListener('keydown', escape, true);
    window.removeEventListener('resize', place);
    window.removeEventListener('scroll', scrolled, true);
  };
  cal.node = node;
  FIELDS.cal = cal;
  button.classList.add('open');
  button.setAttribute('aria-expanded', 'true');
  node.classList.add('opening');
  setTimeout(() => node.classList.remove('opening'), 600);
  fieldsMove(node, [{ opacity: 0, transform: `translateY(${cal.above ? 8 : -8}px) scale(0.9)` }, { opacity: 1, transform: 'translateY(0) scale(1)' }], { duration: 340, easing: motionEase('spring') });
  focusCell();
  requestAnimationFrame(watch);
}

function fieldsRangeText(input, value) {
  if (input.dataset.format === 'percent') return `${Math.round(value * 100)}%`;
  const places = !input.step || input.step === 'any' ? 2 : fieldsDecimals(input.step);
  return `${Number(value.toFixed(Math.min(4, places)))}${input.dataset.unit || ''}`;
}

function fieldsRange(input) {
  const box = h('span', { class: 'nf-range', 'data-nf-ui': 'range' });
  const fill = h('i', { class: 'nf-fill' });
  const bubble = h('b', { class: 'nf-bubble' });
  const thumb = h('span', { class: 'nf-thumb' }, bubble);
  const track = h('span', { class: 'nf-track', 'aria-hidden': 'true' }, h('span', { class: 'nf-rail' }, fill), thumb);
  input.parentNode.insertBefore(box, input);
  box.append(track, input);
  if (!input.getAttribute('aria-label')) {
    const name = fieldsLabel(input);
    if (name && !(input.labels && input.labels.length)) input.setAttribute('aria-label', name);
  }
  const paint = () => {
    const min = input.min === '' ? 0 : Number(input.min);
    const max = input.max === '' ? 100 : Number(input.max);
    const value = Number(input.value);
    const share = max > min ? (value - min) / (max - min) : 0;
    box.style.setProperty('--p', String(Math.max(0, Math.min(1, share))));
    bubble.textContent = fieldsRangeText(input, value);
    box.classList.toggle('disabled', input.disabled);
    box.hidden = input.hidden;
  };
  fieldsHook(input, ['value', 'valueAsNumber'], paint);
  input.addEventListener('input', paint);
  input.addEventListener('change', paint);
  input.addEventListener('pointerdown', (event) => {
    if (event.button !== 0 || input.disabled) return;
    box.classList.add('held');
    const move = () => box.classList.add('dragging');
    const up = () => {
      box.classList.remove('held', 'dragging');
      window.removeEventListener('pointermove', move);
    };
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up, { once: true });
  });
  fieldsWatchAttrs(input, ['disabled', 'min', 'max', 'step', 'hidden'], paint);
  paint();
}

function fieldsCheck(input) {
  if (input.closest('.field') && !input.closest('.check-tick')) {
    input.setAttribute('role', 'switch');
    input.classList.add('nf-toggle');
    if (!input.getAttribute('aria-label')) {
      const name = fieldsLabel(input);
      if (name) input.setAttribute('aria-label', name);
    }
    return;
  }
  let mark = input.nextElementSibling && input.nextElementSibling.classList.contains('check-box') ? input.nextElementSibling : null;
  if (!mark) {
    const wrap = h('span', { class: 'nf-check', 'data-nf-ui': 'checkbox' });
    input.parentNode.insertBefore(wrap, input);
    mark = h('span', { class: 'check-box' });
    wrap.append(input, mark);
  }
  mark.classList.add('nf-box');
  mark.setAttribute('aria-hidden', 'true');
  mark.innerHTML = FIELDS_TICK;
  input.addEventListener('change', (event) => {
    if (!event.isTrusted || fieldsCalm()) return;
    const from = parseFloat(getComputedStyle(mark).scale);
    mark.style.setProperty('--pop-from', Number.isFinite(from) ? from.toFixed(3) : '1');
    mark.classList.remove('pop');
    void mark.offsetWidth;
    mark.classList.add('pop');
  });
  mark.addEventListener('animationend', () => mark.classList.remove('pop'));
}

function fieldsSearch(input) {
  input.classList.add('nf-search');
  input.setAttribute('autocomplete', 'off');
}

function fieldsFile(input) {
  input.hidden = true;
  input.classList.add('nf-held');
}

function fieldsSelect(select) {
  if (select.multiple || select.size > 1) return;
  const text = h('span', { class: 'drop-text' });
  const button = h('button', { type: 'button', class: 'drop nf-select', 'data-nf-ui': 'select', 'aria-haspopup': 'listbox', 'aria-expanded': 'false' });
  button.append(text, h('span', { class: 'drop-chevron', html: icon('chevron', 16) }));
  select.parentNode.insertBefore(button, select);
  select.classList.add('nf-held');
  select.tabIndex = -1;
  select.setAttribute('aria-hidden', 'true');
  const name = fieldsLabel(select);
  const paint = () => {
    const option = select.options[select.selectedIndex];
    text.textContent = option ? option.textContent : '';
    button.disabled = select.disabled;
    button.hidden = select.hidden;
    button.setAttribute('aria-label', `${name ? `${name}: ` : ''}${text.textContent}`);
  };
  const safe = (value) => value.replace(/&/g, '&amp;').replace(/</g, '&lt;');
  fieldsHook(select, ['value', 'selectedIndex'], paint);
  select.addEventListener('change', paint);
  new MutationObserver(paint).observe(select, { childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ['disabled', 'hidden', 'selected', 'label'] });
  button.addEventListener('click', () => {
    if (openMenu && openMenu.button === button) {
      closeMenu();
      return;
    }
    const choices = [...select.options].filter((option) => !option.hidden && !option.disabled).map((option) => ({ value: String(option.index), label: safe(option.textContent) }));
    showMenu(button, choices, String(select.selectedIndex), (index) => {
      button.setAttribute('aria-expanded', 'false');
      if (Number(index) === select.selectedIndex) return;
      select.selectedIndex = Number(index);
      fieldsEmit(select);
    });
    if (!openMenu) return;
    button.setAttribute('aria-expanded', 'true');
    openMenu.node.classList.add('nf-menu');
  });
  button.addEventListener('keydown', (event) => {
    if (!openMenu && ['ArrowDown', 'ArrowUp', 'Enter', ' '].includes(event.key)) {
      event.preventDefault();
      button.click();
    }
  });
  paint();
}

const FIELDS_AREA_COPY = ['fontFamily', 'fontSize', 'fontWeight', 'fontStyle', 'fontVariantNumeric', 'lineHeight', 'letterSpacing', 'wordSpacing', 'textIndent', 'tabSize', 'textTransform', 'textAlign', 'direction', 'paddingTop', 'paddingRight', 'paddingBottom', 'paddingLeft'];

function fieldsAreaHtml(text, rich) {
  const safe = (value) => value.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const inline = (value) =>
    safe(value)
      .replace(/\*\*([^*\n]+?)\*\*/g, '<span class="nf-mk">**</span><span class="nf-b">$1</span><span class="nf-mk">**</span>')
      .replace(/(^|[^*\w])\*([^*\s][^*\n]*?)\*(?!\*)/g, '$1<span class="nf-mk">*</span><span class="nf-i">$2</span><span class="nf-mk">*</span>');
  const lines = text.split('\n').map((line) => {
    if (!rich) return safe(line);
    const list = /^(\s*)([-*] |\d+[.)] )(.*)$/.exec(line);
    if (!list) return inline(line);
    const bullet = /^[-*] $/.test(list[2]);
    return `${safe(list[1])}<span class="${bullet ? 'nf-bul' : 'nf-ord'}">${list[2]}</span>${inline(list[3])}`;
  });
  return `${lines.join('\n')}\u200b`;
}

const FIELDS_AREAS = { due: new Set(), frame: 0, owners: new WeakMap(), watch: null };

function fieldsAreaLook(area) {
  if (area.classList.contains('editor') || area.style.opacity === '0' || area.closest('.ProseMirror')) return null;
  const style = getComputedStyle(area);
  const parent = area.parentNode;
  return {
    rich: !area.classList.contains('mono') && !/mono|consolas|courier/i.test(style.fontFamily) && !area.hasAttribute('data-plain'),
    boxed: parseFloat(style.borderTopWidth) > 0,
    loose: parent instanceof HTMLElement && getComputedStyle(parent).position === 'static',
  };
}

function fieldsAreaFit(list) {
  const live = list.filter((item) => item.area.isConnected).map((item) => {
    const now = getComputedStyle(item.area);
    const away = now.display === 'none' || item.area.hidden;
    const look = Object.fromEntries(FIELDS_AREA_COPY.map((name) => [name, now[name]]));
    const wide = item.area.clientWidth;
    const sign = `${wide}|${Object.values(look).join('|')}|${item.area.value}`;
    const known = item.sign === sign && performance.now() - item.at < 400;
    return { ...item, item, away, out: away || !item.area.offsetWidth, look, sign, known, top: parseFloat(now.borderTopWidth) || 0, left: parseFloat(now.borderLeftWidth) || 0, foot: parseFloat(now.borderBottomWidth) || 0, wide };
  });
  live.forEach((one) => {
    one.mirror.hidden = one.away;
    if (one.out || one.known) return;
    Object.assign(one.mirror.style, one.look, { width: `${one.wide}px`, height: 'auto' });
    one.sheet.innerHTML = fieldsAreaHtml(one.area.value, one.rich);
  });
  const shown = live.filter((one) => !one.out);
  const fresh = shown.filter((one) => !one.known);
  fresh.forEach((one) => {
    Object.assign(one.item, { sign: one.sign, at: performance.now() });
    one.tall = one.area.offsetHeight;
    if (!one.item.least) one.item.least = one.tall;
    one.need = one.mirror.scrollHeight + one.top + one.foot;
  });
  fresh.forEach((one) => {
    const cap = Math.max(one.item.least, 360);
    const want = Math.max(one.item.least, Math.min(cap, one.need));
    if (Math.abs(one.tall - want) > 1) one.area.style.height = `${want}px`;
    one.area.style.overflowY = one.need > cap ? 'auto' : 'hidden';
  });
  shown.forEach((one) => {
    one.place = { left: one.area.offsetLeft + one.left, top: one.area.offsetTop + one.top, width: one.area.clientWidth, height: one.area.clientHeight, rolled: one.area.scrollTop };
  });
  shown.forEach(({ mirror, sheet, place }) => {
    ['left', 'top', 'width', 'height'].forEach((name) => (mirror.style[name] = `${place[name]}px`));
    sheet.style.transform = `translateY(${-place.rolled}px)`;
  });
}

function fieldsAreaSoon(item) {
  FIELDS_AREAS.due.add(item);
  if (FIELDS_AREAS.frame) return;
  FIELDS_AREAS.frame = requestAnimationFrame(() => {
    FIELDS_AREAS.frame = 0;
    const due = [...FIELDS_AREAS.due];
    FIELDS_AREAS.due.clear();
    fieldsAreaFit(due);
  });
}

function fieldsAreaWatch(node, item) {
  if (typeof ResizeObserver !== 'function') return;
  FIELDS_AREAS.watch = FIELDS_AREAS.watch || new ResizeObserver((entries) => {
    const due = new Set();
    entries.forEach((entry) => (FIELDS_AREAS.owners.get(entry.target) || []).forEach((owner) => due.add(owner)));
    fieldsAreaFit([...due]);
  });
  FIELDS_AREAS.owners.set(node, [...(FIELDS_AREAS.owners.get(node) || []), item]);
  FIELDS_AREAS.watch.observe(node);
}

function fieldsArea(area, look = fieldsAreaLook(area)) {
  if (!look) return;
  const { rich } = look;
  const parent = area.parentNode;
  if (look.loose) parent.style.position = 'relative';
  const mirror = h('div', { class: `nf-area-mirror${rich ? '' : ' measure'}`, 'aria-hidden': 'true' });
  const sheet = h('div', { class: 'nf-area-text' });
  mirror.append(sheet);
  area.after(mirror);
  area.classList.add('nf-ta');
  if (rich) area.classList.add('nf-rich');
  if (look.boxed) area.classList.add('nf-boxed');
  const item = { area, mirror, sheet, rich, least: 0, sign: '', at: 0 };
  const queue = () => fieldsAreaSoon(item);
  fieldsHook(area, ['value'], queue);
  area.addEventListener('input', () => fieldsAreaFit([item]));
  area.addEventListener('scroll', () => {
    sheet.style.transform = `translateY(${-area.scrollTop}px)`;
  });
  area.addEventListener('focus', () => {
    area.classList.remove('nf-breath');
    void area.offsetWidth;
    area.classList.add('nf-breath');
  });
  area.addEventListener('animationend', () => area.classList.remove('nf-breath'));
  area.addEventListener('keydown', (event) => {
    if (event.defaultPrevented || event.isComposing || area.selectionStart !== area.selectionEnd || event.ctrlKey || event.metaKey || event.altKey) return;
    if (event.key !== 'Enter' && event.key !== 'Backspace') return;
    const at = area.selectionStart;
    const begin = area.value.lastIndexOf('\n', at - 1) + 1;
    const line = area.value.slice(begin, area.value.indexOf('\n', at) === -1 ? area.value.length : area.value.indexOf('\n', at));
    const list = /^(\s*)([-*] |(\d+)([.)]) )/.exec(line);
    if (!list) return;
    const mark = list[0].length;
    if (event.key === 'Backspace') {
      if (at - begin !== mark) return;
      event.preventDefault();
      area.setSelectionRange(begin + list[1].length, at);
      document.execCommand('delete');
      return;
    }
    if (event.shiftKey) return;
    event.preventDefault();
    if (line.trim() === list[0].trim() && at - begin >= mark) {
      area.setSelectionRange(begin, begin + line.length);
      document.execCommand('delete');
      return;
    }
    const nextMark = list[3] ? `${list[1]}${Number(list[3]) + 1}${list[4]} ` : list[0];
    document.execCommand('insertText', false, `\n${nextMark}`);
  });
  fieldsAreaWatch(area, item);
  if (parent instanceof HTMLElement) fieldsAreaWatch(parent, item);
  if (parent instanceof HTMLElement) new MutationObserver(queue).observe(parent, { childList: true });
  fieldsWatchAttrs(area, ['hidden'], queue);
  queue();
}

function fieldsStart() {
  fieldsUpgrade(document.body);
  new MutationObserver((records) => {
    records.forEach((record) =>
      record.addedNodes.forEach((node) => {
        if (node.nodeType !== 1 || node.matches('[data-nf-ui]') || node.closest('.ProseMirror')) return;
        fieldsUpgrade(node);
      }),
    );
  }).observe(document.body, { childList: true, subtree: true });
  window.addEventListener(
    'scroll',
    (event) => {
      if (!(event.target instanceof Element) || !event.target.closest('.nf-cal')) FIELDS.scrolled = performance.now();
    },
    { capture: true, passive: true },
  );
}

fieldsStart();

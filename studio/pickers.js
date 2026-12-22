const RECENT_COLOURS = 'studio.colours';
let colourPop = null;
let fontPop = null;
let fontData = null;
const PREVIEWED = new Set();
const POPULAR_FONTS = [
  'Cambria', 'Times New Roman', 'Georgia', 'Garamond', 'Book Antiqua', 'Palatino Linotype', 'Constantia', 'Calibri', 'Arial', 'Segoe UI',
  'Aptos', 'Candara', 'EB Garamond', 'Lora', 'Merriweather', 'Libre Baskerville', 'Crimson Pro', 'Source Serif 4', 'PT Serif', 'Noto Serif',
  'Playfair Display', 'Cormorant Garamond', 'Spectral', 'Alegreya', 'Fraunces', 'Bitter', 'Roboto Slab', 'IBM Plex Serif', 'Inter', 'Roboto',
  'Open Sans', 'Lato', 'Montserrat', 'Poppins', 'Nunito', 'Raleway', 'Source Sans 3', 'Work Sans', 'IBM Plex Sans', 'DM Sans',
  'Manrope', 'Rubik', 'Karla', 'Noto Sans', 'Libre Franklin', 'Space Grotesk', 'Oswald', 'Caveat', 'Patrick Hand', 'Dancing Script',
  'JetBrains Mono', 'Fira Code', 'Source Code Pro', 'IBM Plex Mono',
];

function hexToHsv(hex) {
  const n = parseInt(hex.slice(1), 16);
  const r = ((n >> 16) & 255) / 255;
  const g = ((n >> 8) & 255) / 255;
  const b = (n & 255) / 255;
  const max = Math.max(r, g, b);
  const min = Math.min(r, g, b);
  const d = max - min;
  let hue = 0;
  if (d) {
    if (max === r) hue = ((g - b) / d) % 6;
    else if (max === g) hue = (b - r) / d + 2;
    else hue = (r - g) / d + 4;
    hue *= 60;
    if (hue < 0) hue += 360;
  }
  return [hue, max ? d / max : 0, max];
}

function hsvToHex(hue, sat, val) {
  const c = val * sat;
  const x = c * (1 - Math.abs(((hue / 60) % 2) - 1));
  const m = val - c;
  const [r, g, b] = hue < 60 ? [c, x, 0] : hue < 120 ? [x, c, 0] : hue < 180 ? [0, c, x] : hue < 240 ? [0, x, c] : hue < 300 ? [x, 0, c] : [c, 0, x];
  return `#${[r, g, b].map((part) => Math.round((part + m) * 255).toString(16).padStart(2, '0')).join('')}`;
}

function recentColours() {
  try {
    return JSON.parse(localStorage.getItem(RECENT_COLOURS) || '[]').filter((item) => /^#[0-9a-f]{6}$/i.test(item));
  } catch {
    return [];
  }
}

function rememberColour(colour) {
  if (!/^#[0-9a-f]{6}$/i.test(colour)) return;
  localStorage.setItem(RECENT_COLOURS, JSON.stringify([colour, ...recentColours().filter((item) => item !== colour)].slice(0, 10)));
}

function placePop(node, anchor) {
  const k = typeof UI !== 'undefined' && UI.size ? UI.size : 1;
  const rect = anchor.getBoundingClientRect();
  const box = { width: node.offsetWidth * k, height: node.offsetHeight * k };
  const below = window.innerHeight - rect.bottom > box.height + 12 || rect.top < box.height + 12;
  const left = Math.max(8, Math.min(rect.left, window.innerWidth - box.width - 8));
  const top = below ? rect.bottom + 8 : rect.top - box.height - 8;
  node.style.left = `${left / k}px`;
  node.style.top = `${Math.max(8, top) / k}px`;
  node.classList.toggle('up', !below);
  menuGrow(node, anchor);
}

const COLOUR_EASE = 'cubic-bezier(0.22, 1, 0.36, 1)';

function colourCalm() {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function colourMove(node, frames, options) {
  if (colourCalm() || !node.animate) return null;
  return node.animate(frames, options);
}

function colourParse(text) {
  const raw = String(text || '').trim().toLowerCase();
  const call = raw.match(/^rgba?\(([^)]*)\)$/);
  if (call) {
    const parts = call[1].split(/[\s,/]+/).filter(Boolean);
    if (parts.length < 3 || parts.length > 4) return '';
    const rgb = parts.slice(0, 3).map((part) => (/^\d{1,3}$/.test(part) ? Number(part) : NaN));
    if (rgb.some((part) => !(part <= 255))) return '';
    return `#${rgb.map((part) => part.toString(16).padStart(2, '0')).join('')}`;
  }
  const hex = raw.replace(/^#/, '');
  if (/^[0-9a-f]{3}$/.test(hex)) return `#${hex.replace(/./g, '$&$&')}`;
  if (/^[0-9a-f]{6}$/.test(hex)) return `#${hex}`;
  return '';
}

function colourRgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function colourText(rgb) {
  return `rgb(${rgb.map((part) => Math.round(part)).join(' ')})`;
}

function closeColourPop() {
  if (!colourPop) return;
  const { node, anchor, outside, keys, finish } = colourPop;
  colourPop = null;
  popState(anchor, false);
  document.removeEventListener('pointerdown', outside, true);
  document.removeEventListener('keydown', keys, true);
  const inside = node.contains(document.activeElement);
  finish();
  node.classList.add('leaving');
  node.inert = true;
  if (inside && anchor.isConnected && document.documentElement.classList.contains('kbd')) anchor.focus({ preventScroll: true });
  setTimeout(() => node.remove(), 180);
}

function colourPlace(node, anchor) {
  const k = typeof UI !== 'undefined' && UI.size ? UI.size : 1;
  const rect = anchor.getBoundingClientRect();
  const width = node.offsetWidth * k;
  const height = node.offsetHeight * k;
  const below = window.innerHeight - rect.bottom > height + 12 || rect.top < height + 12;
  const left = Math.max(8, Math.min(rect.left, window.innerWidth - width - 8));
  const top = Math.max(8, below ? rect.bottom + 8 : rect.top - height - 8);
  const x = Math.max(14 * k, Math.min(width - 14 * k, rect.left + rect.width / 2 - left));
  node.style.left = `${left / k}px`;
  node.style.top = `${top / k}px`;
  node.style.transformOrigin = `${(x / k).toFixed(1)}px ${below ? '0px' : `${(height / k).toFixed(1)}px`}`;
  node.classList.toggle('up', !below);
}

function openColourPop(anchor, value, onPick) {
  const again = colourPop && colourPop.anchor === anchor;
  closeColourPop();
  if (again) return;
  if (typeof closeMenu === 'function') closeMenu();
  const start = colourParse(value);
  let current = start;
  let [hue, sat, val] = hexToHsv(start || '#1f4e79');
  const shown = { h: hue, s: sat, v: val, rgb: colourRgb(start || '#1f4e79'), tint: colourRgb(hsvToHex(hue, 1, 1)) };
  let glide = null;
  let frame = 0;
  let emitFrame = 0;
  let rolled = '';
  let rollTimer = 0;
  let typeTimer = 0;
  let quiet = false;
  const knob = h('span', { class: 'cpop-knob' });
  const area = h('div', { class: 'cpop-area', tabindex: '0', role: 'slider', 'aria-label': 'Shade' }, knob);
  const thumb = h('span', { class: 'cpop-thumb' });
  const strip = h('div', { class: 'cpop-hue', tabindex: '0', role: 'slider', 'aria-label': 'Hue', 'aria-valuemin': '0', 'aria-valuemax': '360' }, thumb);
  const chip = h('span', { class: 'cpop-chip' }, h('i'));
  const hex = h('input', { type: 'text', class: 'cpop-hex', spellcheck: 'false', autocomplete: 'off', maxlength: '24', 'aria-label': 'Hex' });
  const roll = h('span', { class: 'cpop-roll', 'aria-hidden': 'true' });
  const field = h('label', { class: 'cpop-field' }, hex, roll);
  const swatches = h('div', { class: 'cpop-swatches' });
  const node = h('div', { class: 'cpop' });
  const target = () => ({ h: hue, s: sat, v: val, rgb: colourRgb(current || hsvToHex(hue, sat, val)), tint: colourRgb(hsvToHex(hue, 1, 1)) });
  const render = () => {
    area.style.setProperty('--hue', colourText(shown.tint));
    knob.style.left = `${shown.s * 100}%`;
    knob.style.top = `${(1 - shown.v) * 100}%`;
    knob.style.setProperty('--c', colourText(shown.rgb));
    thumb.style.left = `${(shown.h / 360) * 100}%`;
    thumb.style.setProperty('--c', hsvToHex(Math.min(359.9, Math.max(0, shown.h)), 1, 1));
    chip.style.setProperty('--c', colourText(shown.rgb));
    chip.classList.toggle('empty', !current);
    area.setAttribute('aria-valuetext', current || '');
    strip.setAttribute('aria-valuenow', String(Math.round(hue)));
  };
  const tick = (now) => {
    frame = 0;
    if (!glide) return;
    const p = Math.min(1, Math.max(0, (now - glide.t0) / glide.ms));
    const e = 1 - Math.pow(1 - p, 3);
    const { from, to } = glide;
    const mix = (a, b) => a + (b - a) * e;
    shown.h = mix(from.h, to.h);
    shown.s = mix(from.s, to.s);
    shown.v = mix(from.v, to.v);
    shown.rgb = from.rgb.map((part, i) => mix(part, to.rgb[i]));
    shown.tint = from.tint.map((part, i) => mix(part, to.tint[i]));
    render();
    if (p < 1) frame = requestAnimationFrame(tick);
    else glide = null;
  };
  const settle = (ms) => {
    const to = target();
    if (!ms || colourCalm() || !node.isConnected) {
      glide = null;
      cancelAnimationFrame(frame);
      frame = 0;
      Object.assign(shown, to);
      render();
      return;
    }
    glide = { from: { ...shown, rgb: [...shown.rgb], tint: [...shown.tint] }, to, t0: performance.now(), ms };
    if (!frame) frame = requestAnimationFrame(tick);
  };
  const follow = () => {
    if (glide) {
      glide.to = target();
      return;
    }
    Object.assign(shown, target());
    render();
  };
  const cell = (char) => h('span', { class: 'cpop-d' }, h('i', { text: char }));
  const rollTo = (text, animate) => {
    const old = rolled;
    rolled = text;
    if (!animate || !old || !text || old === text || colourCalm()) {
      roll.replaceChildren(...[...text].map(cell));
      return;
    }
    roll.replaceChildren();
    [...text].forEach((char, index) => {
      const box = cell(char);
      roll.append(box);
      const prev = old[index] || '';
      if (prev === char) return;
      const delay = index * 22;
      colourMove(box.firstChild, [{ transform: 'translateY(75%)', opacity: 0 }, { transform: 'translateY(0)', opacity: 1 }], { duration: 300, delay, easing: COLOUR_EASE, fill: 'backwards' });
      if (!prev) return;
      const gone = h('i', { class: 'gone', text: prev });
      box.append(gone);
      const leave = colourMove(gone, [{ transform: 'translateY(0)', opacity: 1 }, { transform: 'translateY(-75%)', opacity: 0 }], { duration: 220, delay, easing: 'cubic-bezier(0.4, 0, 1, 1)', fill: 'forwards' });
      if (leave) leave.finished.then(() => gone.remove(), () => gone.remove());
      else gone.remove();
    });
    field.classList.add('rolling');
    clearTimeout(rollTimer);
    rollTimer = setTimeout(() => field.classList.remove('rolling'), 460);
  };
  const write = (animate = false, keepInput = false) => {
    if (!keepInput) hex.value = current;
    rollTo(current, animate);
    swatches.querySelectorAll('.cpop-dot').forEach((dot) => dot.classList.toggle('on', dot.dataset.colour === current));
  };
  const emit = () => {
    cancelAnimationFrame(emitFrame);
    emitFrame = requestAnimationFrame(() => {
      emitFrame = 0;
      onPick(current);
    });
  };
  const aim = (colour) => {
    const [nextHue, nextSat, nextVal] = hexToHsv(colour);
    if (nextSat && nextVal) hue = nextHue;
    sat = nextSat;
    val = nextVal;
    current = colour;
  };
  const done = () => {
    if (document.activeElement !== hex) return;
    quiet = true;
    hex.blur();
    quiet = false;
  };
  const choose = (colour, ms = 320) => {
    if (!colour) return;
    done();
    aim(colour);
    field.classList.remove('bad');
    write(true);
    settle(ms);
    emit();
  };
  const moved = () => {
    current = hsvToHex(hue, sat, val);
    field.classList.remove('bad');
    write(false);
    emit();
  };
  const grab = (surface, read) => {
    surface.addEventListener('pointerdown', (event) => {
      if (event.button !== 0) return;
      event.preventDefault();
      surface.setPointerCapture(event.pointerId);
      surface.classList.add('held');
      done();
      read(event);
      moved();
      settle(170);
      const onMove = (e) => {
        read(e);
        moved();
        follow();
      };
      const onUp = () => {
        surface.removeEventListener('pointermove', onMove);
        surface.removeEventListener('pointerup', onUp);
        surface.removeEventListener('pointercancel', onUp);
        surface.classList.remove('held');
      };
      surface.addEventListener('pointermove', onMove);
      surface.addEventListener('pointerup', onUp);
      surface.addEventListener('pointercancel', onUp);
    });
  };
  const clamp = (number) => Math.min(1, Math.max(0, number));
  grab(area, (event) => {
    const rect = area.getBoundingClientRect();
    sat = clamp((event.clientX - rect.left) / rect.width);
    val = 1 - clamp((event.clientY - rect.top) / rect.height);
  });
  grab(strip, (event) => {
    const rect = strip.getBoundingClientRect();
    hue = Math.min(359.9, Math.max(0, ((event.clientX - rect.left) / rect.width) * 360));
  });
  area.addEventListener('keydown', (event) => {
    const step = event.shiftKey ? 0.1 : 0.02;
    const moves = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, step], ArrowDown: [0, -step] };
    if (!moves[event.key]) return;
    event.preventDefault();
    event.stopPropagation();
    sat = clamp(sat + moves[event.key][0]);
    val = clamp(val + moves[event.key][1]);
    moved();
    settle(140);
  });
  strip.addEventListener('keydown', (event) => {
    const step = event.shiftKey ? 15 : 3;
    const moves = { ArrowLeft: -step, ArrowDown: -step, ArrowRight: step, ArrowUp: step, Home: -360, End: 360 };
    if (moves[event.key] === undefined) return;
    event.preventDefault();
    event.stopPropagation();
    hue = Math.min(359.9, Math.max(0, hue + moves[event.key]));
    moved();
    settle(140);
  });
  const shake = () => {
    field.classList.add('bad');
    colourMove(field, [{ transform: 'translateX(0)' }, { transform: 'translateX(4px)', offset: 0.28 }, { transform: 'translateX(-1.5px)', offset: 0.64 }, { transform: 'translateX(0)' }], { duration: 320, easing: 'ease-out' });
  };
  hex.addEventListener('input', () => {
    field.classList.remove('bad');
    clearTimeout(typeTimer);
    const parsed = colourParse(hex.value);
    if (!parsed || parsed === current) return;
    const take = () => {
      if (!node.isConnected || colourParse(hex.value) !== parsed || parsed === current) return;
      aim(parsed);
      write(false, true);
      settle(220);
      emit();
    };
    if (/^#?[0-9a-f]{3}$/i.test(hex.value.trim())) typeTimer = setTimeout(take, 450);
    else take();
  });
  hex.addEventListener('blur', () => {
    clearTimeout(typeTimer);
    if (quiet || !node.isConnected || node.classList.contains('leaving')) return;
    const parsed = colourParse(hex.value);
    if (parsed && parsed !== current) aim(parsed);
    const shownText = hex.value;
    hex.value = current;
    field.classList.remove('bad');
    if (shownText !== current) {
      rolled = shownText.trim().toLowerCase().replace(/^([0-9a-f])/, '#$1');
      rollTo(current, true);
    }
  });
  const pickDot = (colour) => {
    choose(colour);
  };
  const presets = typeof SWATCHES !== 'undefined' ? SWATCHES.map((colour) => colour.toLowerCase()) : [];
  const recents = recentColours().map((colour) => colour.toLowerCase()).filter((colour) => !presets.includes(colour)).slice(0, Math.max(0, 10 - presets.length));
  [...recents, ...presets].forEach((colour, index) => {
    const dot = h('button', { type: 'button', class: `cpop-dot${recents.includes(colour) ? ' recent' : ''}`, title: colour, 'data-colour': colour, style: `--dot:${colour};--i:${index}` });
    dot.addEventListener('click', () => pickDot(colour));
    swatches.append(dot);
  });
  const row = h('div', { class: 'cpop-row' }, chip, field);
  if (window.EyeDropper) {
    const drop = h('button', { type: 'button', class: 'round small cpop-drop', title: 'Pick a colour from the screen', html: icon('pipette', 16) });
    drop.addEventListener('click', async () => {
      if (drop.classList.contains('picking')) return;
      drop.classList.add('picking');
      let picked = '';
      try {
        const result = await new window.EyeDropper().open();
        picked = colourParse(result && result.sRGBHex);
      } catch {
        picked = '';
      }
      drop.classList.remove('picking');
      if (!picked || !node.isConnected || node.classList.contains('leaving')) return;
      choose(picked, 420);
      colourMove(chip, [{ transform: 'scale(0.82)' }, { transform: 'scale(1.08)', offset: 0.55 }, { transform: 'scale(1)' }], { duration: 420, easing: COLOUR_EASE });
    });
    row.prepend(drop);
  }
  node.append(area, strip, row, swatches);
  node.addEventListener('pointerdown', (event) => event.stopPropagation());
  node.addEventListener('mousedown', (event) => {
    if (event.target.tagName !== 'INPUT') event.preventDefault();
  });
  node.addEventListener('pointermove', (event) => {
    const lit = event.target.closest('.cpop-drop, .cpop-field');
    if (!lit) return;
    const rect = lit.getBoundingClientRect();
    const scale = rect.width / (lit.offsetWidth || rect.width) || 1;
    lit.style.setProperty('--x', `${((event.clientX - rect.left) / scale).toFixed(1)}px`);
    lit.style.setProperty('--y', `${((event.clientY - rect.top) / scale).toFixed(1)}px`);
  });
  node.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' || event.target.closest('.cpop-drop')) return;
    event.preventDefault();
    event.stopPropagation();
    const dot = event.target.closest('.cpop-dot');
    if (dot) choose(dot.dataset.colour, 0);
    if (event.target === hex) {
      const parsed = colourParse(hex.value);
      if (!parsed) {
        shake();
        return;
      }
      if (parsed !== current) choose(parsed, 0);
    }
    closeColourPop();
  });
  document.body.append(node);
  colourPlace(node, anchor);
  write(false);
  render();
  const outside = (event) => {
    if (!node.contains(event.target) && !anchor.contains(event.target)) closeColourPop();
  };
  const keys = (event) => {
    if (event.key === 'Escape') {
      event.preventDefault();
      event.stopPropagation();
      closeColourPop();
    }
  };
  colourPop = {
    node,
    anchor,
    outside,
    keys,
    finish: () => {
      cancelAnimationFrame(frame);
      clearTimeout(rollTimer);
      clearTimeout(typeTimer);
      if (emitFrame) {
        cancelAnimationFrame(emitFrame);
        emitFrame = 0;
        onPick(current);
      }
      if (current && current !== start) rememberColour(current);
    },
  };
  popState(anchor, true);
  setTimeout(() => {
    document.addEventListener('pointerdown', outside, true);
    document.addEventListener('keydown', keys, true);
  }, 0);
  if (document.documentElement.classList.contains('kbd')) area.focus({ preventScroll: true });
}

function colourName(value) {
  const hex = String(value || '').trim().replace(/^#/, '');
  if (!/^[0-9a-f]{3}([0-9a-f]{3})?$/i.test(hex)) return value;
  const full = hex.length === 3 ? hex.replace(/./g, '$&$&') : hex;
  const [r, g, b] = [0, 2, 4].map((at) => parseInt(full.slice(at, at + 2), 16) / 255);
  const top = Math.max(r, g, b);
  const low = Math.min(r, g, b);
  const light = (top + low) / 2;
  const chroma = top - low;
  if (light < 0.12) return 'Black';
  if (light > 0.94) return 'White';
  if (chroma < 0.1) return light > 0.7 ? 'Light grey' : light < 0.35 ? 'Dark grey' : 'Grey';
  let hue = top === r ? ((g - b) / chroma) % 6 : top === g ? (b - r) / chroma + 2 : (r - g) / chroma + 4;
  hue = (hue * 60 + 360) % 360;
  const names = [[15, 'Red'], [42, 'Orange'], [66, 'Yellow'], [165, 'Green'], [195, 'Teal'], [252, 'Blue'], [290, 'Purple'], [340, 'Pink'], [360, 'Red']];
  const name = names.find(([edge]) => hue < edge)[1];
  if ((name === 'Orange' || name === 'Red') && hue < 50 && chroma < 0.4 && light < 0.5) return 'Brown';
  return light < 0.32 ? `Dark ${name.toLowerCase()}` : light > 0.72 ? `Light ${name.toLowerCase()}` : name;
}

function colourButton(value, onPick, allowAuto = true) {
  const box = h('div', { class: 'colour-field' });
  const swatch = h('button', { type: 'button', class: 'colour-swatch', title: 'Choose colour' });
  const text = h('span', { class: 'colour-name' });
  const reset = allowAuto && h('button', { type: 'button', class: 'round small colour-reset', title: 'Automatic', html: icon('close', 13), onclick: () => {
    value = '';
    paint();
    onPick('');
  } });
  const paint = () => {
    if (reset) reset.hidden = !value;
    swatch.style.setProperty('--c', value || 'transparent');
    swatch.classList.toggle('auto', !value);
    text.textContent = value ? colourName(value) : 'Automatic';
    text.title = value || '';
  };
  swatch.addEventListener('click', () => openColourPop(swatch, value, (colour) => {
    value = colour;
    paint();
    onPick(colour);
  }));
  text.addEventListener('click', () => swatch.click());
  box.append(swatch, text, reset || '');
  paint();
  return box;
}

function googleCss(family) {
  return `https://fonts.googleapis.com/css2?family=${encodeURIComponent(family).replace(/%20/g, '+')}&text=${encodeURIComponent(family)}&display=swap`;
}

function previewFont(family) {
  if (!family || PREVIEWED.has(family) || !fontData || !fontData.googleSet.has(family)) return;
  PREVIEWED.add(family);
  document.head.append(h('link', { rel: 'stylesheet', href: googleCss(family) }));
}

async function loadFonts() {
  if (fontData) return fontData;
  const answer = await api('/api/fonts');
  if (!answer || answer.error || (!(answer.system || []).length && !(answer.google || []).length)) throw new Error('No fonts');
  const system = (answer.system || []).map((family) => ({ family, group: 'pc', category: 'On this PC' }));
  const google = (answer.google || []).map(([family, category]) => ({ family, group: 'google', category: category || 'other' }));
  const seen = new Set(system.map((item) => item.family.toLowerCase()));
  fontData = { all: [...system, ...google.filter((item) => !seen.has(item.family.toLowerCase()))], googleSet: new Set(google.map((item) => item.family)) };
  return fontData;
}

function closeFontPop() {
  if (!fontPop) return;
  const { node, anchor, outside, keys } = fontPop;
  fontPop = null;
  popState(anchor, false);
  document.removeEventListener('pointerdown', outside, true);
  document.removeEventListener('keydown', keys, true);
  node.classList.add('leaving');
  setTimeout(() => node.remove(), 160);
}

async function openFontPop(anchor, value, onPick, options = {}) {
  const again = fontPop && fontPop.anchor === anchor;
  closeFontPop();
  if (again) return;
  closeColourPop();
  if (typeof closeMenu === 'function') closeMenu();
  const node = h('div', { class: 'fpop' });
  const search = h('input', { type: 'text', class: 'fpop-search', placeholder: 'Search fonts', spellcheck: 'false' });
  const groups = [['all', 'Popular'], ['pc', 'On this PC'], ['serif', 'Serif'], ['sans-serif', 'Sans'], ['handwriting', 'Handwriting'], ['display', 'Display'], ['monospace', 'Mono']];
  let group = 'all';
  const chips = h('div', { class: 'fpop-chips' });
  const list = h('div', { class: 'fpop-list' });
  const count = h('div', { class: 'fpop-count' });
  node.append(search, chips, count, list);
  node.addEventListener('pointerdown', (event) => event.stopPropagation());
  node.addEventListener('mousedown', (event) => {
    if (event.target.tagName !== 'INPUT') event.preventDefault();
  });
  document.body.append(node);
  list.append(h('div', { class: 'fpop-empty', text: 'Loading fonts' }));
  placePop(node, anchor);
  const k = typeof UI !== 'undefined' && UI.size ? UI.size : 1;
  const over = node.getBoundingClientRect().bottom - (window.innerHeight - 8);
  if (over > 0) list.style.height = `${Math.max(140, (list.getBoundingClientRect().height - over) / k)}px`;
  const watcher = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      previewFont(entry.target.dataset.family);
      watcher.unobserve(entry.target);
    });
  }, { root: list });
  const choose = (family) => {
    closeFontPop();
    onPick(family);
  };
  const rows = () => [...list.querySelectorAll('.fpop-item')];
  const hot = () => list.querySelector('.fpop-item.active');
  const aim = (row) => {
    rows().forEach((item) => item.classList.toggle('active', item === row));
    if (row) row.scrollIntoView({ block: 'nearest' });
  };
  let matches = [];
  let shown = 0;
  const more = () => {
    const end = Math.min(matches.length, shown + 60);
    for (; shown < end; shown += 1) {
      const item = matches[shown];
      const button = h('button', {
        type: 'button',
        class: `fpop-item${item.family === value ? ' on' : ''}`,
        'data-family': item.family,
        html: `<span class="fpop-name"></span><span class="fpop-tag">${item.group === 'pc' ? 'PC' : item.category.replace('-', ' ')}</span>`,
        onclick: () => choose(item.family),
      });
      const name = button.querySelector('.fpop-name');
      name.textContent = item.family;
      name.style.fontFamily = `"${item.family}", system-ui`;
      list.append(button);
      if (item.group === 'google') watcher.observe(button);
    }
  };
  const fill = () => {
    if (!fontData) return;
    const term = search.value.trim().toLowerCase();
    if (group === 'all' && !term) {
      const known = new Map(fontData.all.map((item) => [item.family.toLowerCase(), item]));
      matches = POPULAR_FONTS.map((family) => known.get(family.toLowerCase())).filter(Boolean);
    } else {
      matches = fontData.all.filter((item) => (group === 'all' || (group === 'pc' ? item.group === 'pc' : item.category === group)) && (!term || item.family.toLowerCase().includes(term)));
    }
    const total = fontData.all.length.toLocaleString();
    count.textContent = group === 'all' && !term ? `Popular fonts · ${total} in total` : `${matches.length.toLocaleString()} ${matches.length === 1 ? 'font' : 'fonts'}`;
    if (term) matches.sort((a, b) => (a.family.toLowerCase().startsWith(term) ? 0 : 1) - (b.family.toLowerCase().startsWith(term) ? 0 : 1));
    const standard = options.empty && !term ? String(options.empty).replace(/\s*\(default\)\s*$/i, '') : '';
    if (standard && standard !== options.empty) matches = matches.filter((item) => item.family !== standard);
    list.replaceChildren();
    list.scrollTop = 0;
    shown = 0;
    list.dataset.keyed = '';
    if (options.empty && !term) list.append(h('button', { type: 'button', class: `fpop-item${!value ? ' on' : ''}`, html: `<span class="fpop-name">${options.empty}</span>`, onclick: () => choose('') }));
    if (!matches.length) list.append(h('div', { class: 'fpop-empty', text: 'No fonts found' }));
    more();
  };
  groups.forEach(([key, label]) => {
    const chip = h('button', { type: 'button', class: `pill soft small fpop-chip${key === group ? ' on' : ''}`, text: label, onclick: () => {
      group = key;
      chips.querySelectorAll('.fpop-chip').forEach((item) => item.classList.toggle('on', item === chip));
      fill();
    } });
    chips.append(chip);
  });
  list.addEventListener('scroll', () => {
    if (list.scrollTop + list.clientHeight > list.scrollHeight - 300) more();
  });
  search.addEventListener('input', fill);
  search.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      const all = rows();
      if (!all.length) return;
      const at = all.indexOf(hot());
      const next = at < 0 ? (event.key === 'ArrowDown' ? 0 : all.length - 1) : Math.max(0, Math.min(all.length - 1, at + (event.key === 'ArrowDown' ? 1 : -1)));
      if (next >= all.length - 4) more();
      list.dataset.keyed = '1';
      aim(rows()[next]);
      return;
    }
    if (event.key !== 'Enter') return;
    const row = list.dataset.keyed ? hot() : null;
    if (row) row.click();
    else if (matches[0]) choose(matches[0].family);
  });
  const outside = (event) => {
    if (!node.contains(event.target) && !anchor.contains(event.target)) closeFontPop();
  };
  const keys = (event) => {
    if (event.key === 'Escape') {
      event.stopPropagation();
      closeFontPop();
    }
  };
  fontPop = { node, anchor, outside, keys };
  popState(anchor, true);
  setTimeout(() => {
    document.addEventListener('pointerdown', outside, true);
    document.addEventListener('keydown', keys, true);
  }, 0);
  search.focus();
  try {
    await loadFonts();
  } catch {
    fontData = null;
    if (fontPop && fontPop.node === node) list.replaceChildren(h('div', { class: 'fpop-empty', text: 'Fonts could not load' }));
    return;
  }
  if (fontPop && fontPop.node === node) {
    search.placeholder = `Search ${fontData.all.length.toLocaleString()} fonts`;
    fill();
  }
}

function fontPicker(value, onPick, options = {}) {
  const button = h('button', { type: 'button', class: `drop font-drop ${options.className || ''}`.trim(), title: 'Choose font' });
  const paint = () => {
    button.innerHTML = `<span class="drop-text"></span>${icon('chevron', 14)}`;
    const text = button.querySelector('.drop-text');
    text.textContent = value || options.empty || 'Default';
    text.style.fontFamily = value ? `"${value}", system-ui` : '';
    if (value) loadFonts().then(() => previewFont(value)).catch(() => null);
  };
  if (options.keep) button.addEventListener('mousedown', (event) => event.preventDefault());
  button.addEventListener('click', () => openFontPop(button, value, (family) => {
    value = family;
    paint();
    onPick(family);
  }, options));
  paint();
  return button;
}

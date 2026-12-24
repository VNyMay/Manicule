const STORE = 'manicule.install';
const UA = navigator.userAgent;
const IOS = /iPad|iPhone|iPod/.test(UA) || (/Macintosh/.test(UA) && navigator.maxTouchPoints > 1);
const IPAD = IOS && !/iPhone|iPod/.test(UA);
const SAFARI = Number((UA.match(/Version\/(\d+)/) || [])[1] || 0);
const BROWSER = !IOS
  ? 'none'
  : /CriOS\//.test(UA)
    ? 'chrome'
    : /FxiOS\//.test(UA)
      ? 'firefox'
      : /EdgiOS\//.test(UA)
        ? 'edge'
        : /FBAN|FBAV|Instagram|LinkedInApp|GSA\/|Snapchat|Pinterest|Line\/|TikTok|musical_ly|Twitter/.test(UA)
          ? 'inapp'
          : /Version\/[\d.]+.*Safari\//.test(UA)
            ? 'safari'
            : 'other';
const COVERS = '.tour, .welcome, .cmd-back, .keys-back, .help-view, .fp-back, .fv-back, #gallery, #appearance, #panel, #palette, #checkSheet, #phoneSheet, #history, body > .menu, body > .fmenu, .ctx-menu, dialog[open], [aria-modal="true"], .note-card.on';
const EDITABLE = 'input, textarea, select, [contenteditable]:not([contenteditable="false"])';
const GLYPHS = {
  share: '<path d="M8.7 9.3H7.3a2.3 2.3 0 0 0-2.3 2.3v7.6a2.3 2.3 0 0 0 2.3 2.3h9.4a2.3 2.3 0 0 0 2.3-2.3v-7.6a2.3 2.3 0 0 0-2.3-2.3h-1.4"/><path d="M12 14.4V2.9"/><path d="m8.5 6.3 3.5-3.5 3.5 3.5"/>',
  add: '<rect x="3.7" y="3.7" width="16.6" height="16.6" rx="4.4"/><path d="M12 8.1v7.8M8.1 12h7.8"/>',
  more: '<circle cx="12" cy="12" r="8.8"/><circle cx="8" cy="12" r="1.05" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.05" fill="currentColor" stroke="none"/><circle cx="16" cy="12" r="1.05" fill="currentColor" stroke="none"/>',
  menu: '<path d="M4.5 7h15M4.5 12h15M4.5 17h15"/>',
  then: '<path d="m9.5 6.5 5.5 5.5-5.5 5.5"/>',
  close: '<path d="M7.5 7.5l9 9M16.5 7.5l-9 9"/>',
};
const state = { prompt: null, ready: false, timer: 0, calm: 0, input: 0, opened: 0, tint: 0 };

const glyph = (name, size = 22) => `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${GLYPHS[name]}</svg>`;

function read(key) {
  try {
    return localStorage.getItem(`${STORE}.${key}`);
  } catch (error) {
    return null;
  }
}

function save(key, value) {
  try {
    if (value === null) localStorage.removeItem(`${STORE}.${key}`);
    else localStorage.setItem(`${STORE}.${key}`, value);
  } catch (error) {
    return;
  }
}

function element(tag, attrs, html = '') {
  const node = document.createElement(tag);
  Object.entries(attrs).forEach(([name, value]) => node.setAttribute(name, value));
  node.innerHTML = html;
  return node;
}

function installed() {
  return navigator.standalone === true || ['standalone', 'fullscreen', 'minimal-ui', 'window-controls-overlay'].some((mode) => matchMedia(`(display-mode: ${mode})`).matches);
}

function shell() {
  return document.documentElement.classList.contains('native') || Boolean(window.pywebview || window.chrome?.webview);
}

function mobile() {
  return IOS || matchMedia('(pointer: coarse)').matches;
}

function iosTab() {
  return IOS && BROWSER !== 'inapp' && !installed() && !shell();
}

function canAdd() {
  if (installed() || shell() || !mobile()) return false;
  return Boolean(state.prompt) || iosTab();
}

function spot() {
  const wide = matchMedia('(orientation: landscape)').matches;
  if (BROWSER === 'safari') return IPAD || (wide && SAFARI < 26) ? 'top' : SAFARI >= 26 ? 'corner' : 'bottom';
  if (BROWSER === 'chrome') return 'top';
  if (BROWSER === 'firefox') return IPAD ? 'top' : 'corner';
  if (BROWSER === 'edge') return IPAD ? 'top' : 'free';
  return 'free';
}

function firstStep() {
  if (BROWSER === 'safari' && SAFARI >= 26 && !IPAD) return ['more', 'share'];
  if (BROWSER === 'firefox') return ['menu', 'share'];
  if (BROWSER === 'edge') return ['more', 'share'];
  return ['share'];
}

function visits() {
  try {
    if (!sessionStorage.getItem(`${STORE}.session`)) {
      sessionStorage.setItem(`${STORE}.session`, '1');
      save('visits', String(Number(read('visits') || 0) + 1));
    }
  } catch (error) {
    return 1;
  }
  return Number(read('visits') || 1);
}

function leave(node) {
  if (!node) return;
  if (typeof conceal === 'function') conceal(node, true);
  else node.remove();
}

function card() {
  return document.querySelector('#addHome:not(.leaving)');
}

function offer() {
  return document.querySelector('#installOffer:not(.leaving)');
}

function showCard() {
  if (card() || !iosTab()) return;
  save('card', 'seen');
  const where = spot();
  const first = firstStep().map((name) => glyph(name)).join(`<i class="ah-then">${glyph('then', 12)}</i>`);
  const node = element(
    'div',
    { id: 'addHome', class: `ah-card ah-${where}${IPAD ? ' ah-ipad' : ''}`, role: 'dialog', 'aria-label': 'Add to Home Screen' },
    `<div class="ah-head"><img class="ah-icon" src="icons/apple-touch-icon.png" alt="" draggable="false"><b class="ah-title">Add to Home Screen</b><button type="button" class="ah-close" aria-label="Close">${glyph('close', 18)}</button></div>`
      + `<ol class="ah-steps"><li><span class="ah-n">1</span><span class="ah-glyph">${first}</span><span class="ah-label">Share</span></li>`
      + `<li><span class="ah-n">2</span><span class="ah-glyph">${glyph('add')}</span><span class="ah-label">Add to Home Screen</span></li></ol>`
      + (where === 'free' ? '' : '<i class="ah-tail" aria-hidden="true"></i>'),
  );
  node.querySelector('.ah-close').addEventListener('click', () => leave(node));
  document.body.append(node);
  refresh();
  offerCopy(node);
}

async function offerCopy(node) {
  const back = await window.MANICULE_IPAD.api.call('/api/backup_info');
  if (!back.changed || !node.isConnected) return;
  const button = element('button', { type: 'button', class: 'ah-copy pill quiet small' }, 'Save a backup first');
  button.addEventListener('click', () => {
    hideCard();
    window.backupFile();
  });
  node.querySelector('.ah-steps').after(button);
}

function hideCard() {
  leave(card());
}

function showOffer() {
  if (offer() || !state.prompt) return;
  const node = element(
    'div',
    { id: 'installOffer', class: 'ah-offer', role: 'dialog', 'aria-label': 'Install Manicule' },
    `<img class="ah-icon" src="icons/apple-touch-icon.png" alt="" draggable="false"><b class="ah-title">Manicule</b><button type="button" class="ah-install pill cta small">Install</button><button type="button" class="ah-close" aria-label="Close">${glyph('close', 18)}</button>`,
  );
  node.querySelector('.ah-install').addEventListener('click', () => install());
  node.querySelector('.ah-close').addEventListener('click', () => {
    save('offer', 'no');
    leave(node);
  });
  document.body.append(node);
  refresh();
}

function hideOffer() {
  leave(offer());
}

async function install() {
  const event = state.prompt;
  if (!event) return;
  state.prompt = null;
  hideOffer();
  refresh();
  try {
    event.prompt();
    const choice = await event.userChoice;
    if (choice && choice.outcome === 'accepted') done();
  } catch (error) {
    refresh();
  }
}

function done() {
  state.prompt = null;
  save('installed', '1');
  hideOffer();
  hideCard();
  refresh();
}

function act() {
  if (state.prompt) install();
  else if (iosTab()) {
    hideCard();
    setTimeout(showCard, 180);
  }
}

function hookSettings() {
  if (typeof window.backupRow === 'function' && !window.backupRow.addHome) {
    const base = window.backupRow;
    window.backupRow = function () {
      const made = base.apply(this, arguments);
      if (!canAdd()) return made;
      const button = element('button', { type: 'button', class: 'pill ghost small' }, 'Add');
      button.addEventListener('click', () => {
        window.closeSettings();
        setTimeout(act, 180);
      });
      const row = window.settingRow('Home Screen', button);
      row.classList.add('ah-row');
      const both = document.createDocumentFragment();
      both.append(made, row);
      return both;
    };
    window.backupRow.addHome = true;
  }
  if (typeof window.phoneRows === 'function' && !window.phoneRows.addHome) {
    const base = window.phoneRows;
    window.phoneRows = function () {
      const rows = base.apply(this, arguments);
      if (!canAdd()) return rows;
      return [...rows, ['Add to Home Screen', 'plus', () => {
        if (typeof phoneSheetClose === 'function') phoneSheetClose();
        setTimeout(act, 180);
      }]];
    };
    window.phoneRows.addHome = true;
  }
}

function refresh() {
  if (!state.ready) return;
  if (!canAdd()) {
    document.querySelectorAll('.ah-row').forEach((node) => node.remove());
    hideOffer();
    if (!iosTab()) hideCard();
  }
  if (pending() && !state.timer) state.timer = setInterval(tick, 1000);
}

function covered() {
  return [...document.querySelectorAll(COVERS)].some((node) => node.id !== 'addHome' && node.id !== 'installOffer' && !node.hidden && !node.closest('[hidden], .leaving') && node.getClientRects().length > 0);
}

function calm() {
  const root = document.documentElement;
  if (document.hidden || root.classList.contains('booting') || root.classList.contains('kb-up')) return false;
  const active = document.activeElement;
  const editing = Boolean(active && active !== document.body && active.matches(EDITABLE));
  if (performance.now() - state.input < (editing ? 8000 : 2500)) return false;
  const toast = document.getElementById('toast');
  if (toast && !toast.hidden && toast.getClientRects().length > 0) return false;
  return !covered();
}

function pending() {
  if (card() || offer()) return true;
  if (!canAdd()) return false;
  return (iosTab() && !read('card')) || (Boolean(state.prompt) && read('offer') !== 'no');
}

function tick() {
  if (!pending()) {
    clearInterval(state.timer);
    state.timer = 0;
    return;
  }
  if ((card() || offer()) && covered()) {
    if (card()) {
      hideCard();
      save('card', null);
    }
    hideOffer();
  }
  const home = document.documentElement.classList.contains('home');
  const open = !home && typeof S !== 'undefined' && Boolean(S.name);
  if (open && !state.opened) state.opened = performance.now();
  if (!open) state.opened = 0;
  if (open && !read('opened')) save('opened', '1');
  if (!home && offer()) hideOffer();
  state.calm = calm() ? state.calm + 1 : 0;
  if (state.calm < 2) return;
  const settled = home || (open && performance.now() - state.opened > 4000);
  if (iosTab() && !read('card') && settled && (read('opened') || visits() >= 2)) showCard();
  if (state.prompt && home && read('opened') && read('offer') !== 'no') showOffer();
  if (card() || offer()) state.calm = 0;
}

function tint() {
  clearTimeout(state.tint);
  state.tint = setTimeout(() => {
    const bar = document.getElementById('bar');
    const meta = document.querySelector('meta[name="theme-color"]');
    if (!bar || !meta) return;
    const colour = getComputedStyle(bar).backgroundColor;
    if (colour && !/rgba\(.*,\s*0\)$/.test(colour) && meta.content !== colour) meta.content = colour;
  }, 420);
}

export function installWatch() {
  addEventListener('beforeinstallprompt', (event) => {
    if (!mobile() || installed() || shell()) return;
    event.preventDefault();
    state.prompt = event;
    refresh();
  });
  addEventListener('appinstalled', done);
  visits();
}

export function installReady() {
  state.ready = true;
  document.documentElement.classList.toggle('installed-app', installed());
  addEventListener('pointerdown', (event) => {
    state.input = performance.now();
    const node = card();
    if (node && !node.contains(event.target)) leave(node);
  }, true);
  addEventListener('keydown', (event) => {
    state.input = performance.now();
    if (event.key === 'Escape' && card()) {
      event.stopPropagation();
      hideCard();
    }
  }, true);
  addEventListener('resize', () => {
    const node = card();
    if (!node) return;
    node.classList.remove('ah-top', 'ah-bottom', 'ah-corner', 'ah-free');
    node.classList.add(`ah-${spot()}`);
  });
  new MutationObserver(tint).observe(document.documentElement, { attributes: true, attributeFilter: ['class', 'data-theme'] });
  tint();
  hookSettings();
  refresh();
  window.MANICULE_INSTALL = { canAdd, showCard, install, state, spot, browser: BROWSER };
}

function fingerWatch() {
  if (window.MANICULE_TABLET) return;
  const MARK = 'html.finger';
  const GATE = `:where(:not(${MARK} *))`;
  const ECHO_MS = 1000;
  const ECHO_PX = 24;
  const touch = { finger: false, x: NaN, y: NaN, at: -Infinity, count: -1, sheets: new WeakSet() };

  const paint = () => document.documentElement && document.documentElement.classList.toggle('finger', touch.finger);

  const set = (on) => {
    if (touch.finger === on) return;
    touch.finger = on;
    paint();
  };

  const near = (x, y) => performance.now() - touch.at < ECHO_MS && Math.abs(x - touch.x) < ECHO_PX && Math.abs(y - touch.y) < ECHO_PX;

  const echo = (event) => Boolean(event.sourceCapabilities && event.sourceCapabilities.firesTouchEvents) || near(event.clientX, event.clientY);

  const mark = (x, y) => {
    touch.x = x;
    touch.y = y;
    touch.at = performance.now();
  };

  const rules = (list) => {
    for (const rule of list) {
      const text = rule.selectorText;
      if (text && text.includes(':hover') && !text.includes(MARK)) {
        try {
          rule.selectorText = text.replace(/:hover(?![\w-])/g, `:hover${GATE}`);
        } catch (error) {}
      }
      if (rule.cssRules && rule.cssRules.length) rules(rule.cssRules);
    }
  };

  const sheets = () => {
    if (touch.count === document.styleSheets.length) return;
    let pending = false;
    for (const sheet of document.styleSheets) {
      if (touch.sheets.has(sheet)) continue;
      try {
        rules(sheet.cssRules);
        touch.sheets.add(sheet);
      } catch (error) {
        pending = true;
      }
    }
    touch.count = pending ? -1 : document.styleSheets.length;
  };

  const down = (event) => {
    if (event.pointerType === 'touch' || event.pointerType === 'pen') {
      mark(event.clientX, event.clientY);
      sheets();
      set(true);
    } else if (event.pointerType === 'mouse' && !echo(event)) set(false);
  };

  const lift = (event) => {
    if (event.pointerType === 'touch' || event.pointerType === 'pen') mark(event.clientX, event.clientY);
  };

  const contact = (event) => {
    const point = event.changedTouches && event.changedTouches[0];
    if (!point) return;
    mark(point.clientX, point.clientY);
    if (event.type === 'touchstart') {
      sheets();
      set(true);
    }
  };

  const pointerHover = (event) => {
    if (event.pointerType !== 'mouse' || !touch.finger) return;
    if (echo(event)) event.stopImmediatePropagation();
    else if (event.type === 'pointermove') set(false);
  };

  const mouseHover = (event) => {
    if (touch.finger) event.stopImmediatePropagation();
  };

  addEventListener('pointerdown', down, { capture: true, passive: true });
  addEventListener('pointerup', lift, { capture: true, passive: true });
  addEventListener('touchstart', contact, { capture: true, passive: true });
  addEventListener('touchend', contact, { capture: true, passive: true });
  ['pointerover', 'pointerenter', 'pointermove', 'pointerout', 'pointerleave'].forEach((type) => addEventListener(type, pointerHover, true));
  ['mouseover', 'mouseenter', 'mousemove', 'mouseout', 'mouseleave'].forEach((type) => addEventListener(type, mouseHover, true));
  document.addEventListener('load', (event) => event.target instanceof HTMLLinkElement && sheets(), true);
  document.addEventListener('DOMContentLoaded', () => {
    paint();
    sheets();
  });
  addEventListener('load', sheets);
  set(matchMedia('(hover: none)').matches);
  if (document.readyState !== 'loading') sheets();
  window.MANICULE_TABLET = { state: touch, sheets, finger: set };
}

fingerWatch();

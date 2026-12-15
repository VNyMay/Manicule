const SETTINGS = { wide: 520, levels: ['light', 'medium', 'heavy'], names: { heavy: 'Heavy', medium: 'Medium', light: 'Light' } };

function settingsTwo() {
  const root = document.documentElement.classList;
  if (root.contains('phone')) return false;
  const ui = (typeof UI !== 'undefined' && UI.size) || 1;
  return root.contains('side-sheet') || innerWidth / ui >= 1000;
}

function settingsSide() {
  const panel = document.getElementById('panel');
  return panel && panel.querySelector(':scope > .panel-body > .set-wrap.set-two') ? SETTINGS.wide : 350;
}

function settingsMotion() {
  if (typeof motionLevels !== 'function') return null;
  try {
    return motionLevels() || null;
  } catch (error) {
    return null;
  }
}

function settingsMotionRows() {
  if (!settingsMotion()) return [];
  const slot = h('div', { class: 'field set-motion' });
  const glow = h('input', { type: 'checkbox' });
  if (typeof switchMotion === 'function') switchMotion(glow);
  glow.addEventListener('change', () => {
    if (typeof motionGlowSet === 'function') motionGlowSet(glow.checked);
  });
  let drawn = '';
  const paint = () => {
    const state = settingsMotion();
    if (!state) return;
    const top = SETTINGS.levels.indexOf(state.max);
    const key = `${state.level}|${state.max}`;
    if (key !== drawn) {
      drawn = key;
      const options = ['heavy', 'medium', 'light'].map((level) => ({ value: level, label: SETTINGS.names[level], disabled: top >= 0 && SETTINGS.levels.indexOf(level) > top }));
      slot.replaceChildren(
        segmented(options, state.level, (level) => {
          drawn = `${level}|${state.max}`;
          if (typeof motionLevelSet === 'function') motionLevelSet(level);
        }),
      );
    }
    slot.querySelectorAll('.segments button').forEach((button) => {
      const on = button.classList.contains('on');
      const mark = button.querySelector('.set-auto');
      if (on && state.auto && !mark) button.append(h('i', { class: 'set-auto', text: 'Auto' }));
      else if (mark && !(on && state.auto)) mark.remove();
    });
    glow.checked = Boolean(state.glow);
    glow.disabled = state.glowAllowed === false;
  };
  paint();
  slot.paint = paint;
  return [settingRow('Motion', slot, true), settingRow('Glow', h('div', { class: 'field set-glow' }, glow))];
}

document.addEventListener('motionlevel', () => {
  document.querySelectorAll('#panel .set-motion').forEach((slot) => slot.paint && slot.paint());
});

function settingsAppearance() {
  return {
    id: 'appearance',
    label: 'Appearance',
    icon: 'palette',
    kids: [settingRow('Theme', themeGrid(), true), settingRow('Interface size', sizePicker(), true), ...settingsMotionRows()],
  };
}

function settingsFolder(store) {
  const where = h('div', { class: 'cloud-where' });
  const list = h('div', { class: 'cloud-list' });
  const row = settingRow('Documents', where, true);
  const moves = settingRow('Move to', list, true);
  row.hidden = true;
  moves.hidden = true;
  const paint = (info, fresh = false) => {
    if (!info || info.error || !info.current || info.folders === false) return;
    if (typeof STORE !== 'undefined') STORE.info = info;
    const cloud = Boolean(info.cloud);
    const change = h('button', { type: 'button', class: 'pill ghost small cloud-change', text: 'Change' });
    change.addEventListener('click', () => {
      if (typeof storageSheet === 'function') storageSheet();
    });
    where.dataset.kind = info.cloud || 'local';
    where.replaceChildren(
      h('span', { class: `cloud-mark${cloud ? ' on' : ''}`, html: icon(cloud ? 'cloud' : 'laptop', 18) }),
      h('span', { class: 'cloud-main' }, h('b', { text: info.service || 'This computer' }), h('span', { text: typeof storageShort === 'function' ? storageShort(info.current) : info.current, title: info.current })),
      change,
    );
    const open = (info.services || []).filter((item) => !item.used);
    list.replaceChildren(
      ...open.map((item) => {
        const button = h(
          'button',
          { type: 'button', class: 'list-row cloud-option', 'data-kind': item.kind, 'data-root': item.root },
          h('span', { class: 'cloud-mark', html: icon('cloud', 18) }),
          h('span', { class: 'cloud-main' }, h('b', { text: item.name }), h('span', { text: typeof storageShort === 'function' ? storageShort(item.root) : item.root, title: item.root })),
          h('span', { class: 'cloud-go', text: 'Move' }),
        );
        button.addEventListener('click', () => {
          if (typeof cloudAsk === 'function') cloudAsk(item);
        });
        return button;
      }),
    );
    row.hidden = false;
    moves.hidden = !open.length;
    if (fresh) where.classList.remove('cloud-swap');
    if (fresh && typeof motionCalm === 'function' && !motionCalm()) {
      void where.offsetWidth;
      where.classList.add('cloud-swap');
    }
  };
  if (typeof STORE !== 'undefined') STORE.paint = (info) => row.isConnected && paint(info, true);
  api('/api/storage')
    .then((info) => paint(info))
    .catch(() => {});
  store.append(row, moves);
}

function settingsAbout() {
  const version = h('span', { class: 'set-version' });
  const known = typeof UPDATE !== 'undefined' && UPDATE.info && UPDATE.info.current;
  if (known) version.textContent = `Version ${known}`;
  else
    fetch('version.txt')
      .then((reply) => (reply.ok ? reply.text() : ''))
      .then((text) => {
        if (/^\d[\w.-]*$/.test(text.trim())) version.textContent = `Version ${text.trim()}`;
      })
      .catch(() => {});
  const actions = [];
  if (typeof UPDATE !== 'undefined' && UPDATE.info && UPDATE.info.news && typeof whatsNew === 'function') actions.push(h('button', { type: 'button', class: 'pill ghost small', html: `${icon('sparkle', 15)}<span>What's new</span>`, onclick: () => whatsNew(true) }));
  if (typeof helpOpen === 'function') actions.push(h('button', { type: 'button', class: 'pill ghost small', html: `${icon('help', 15)}<span>Help</span>`, onclick: () => helpOpen() }));
  return {
    id: 'about',
    label: 'About',
    icon: 'info',
    kids: [h('div', { class: 'set-about' }, h('img', { src: 'brand-mark.png', alt: '', width: 44, height: 44 }), h('div', { class: 'set-about-name' }, h('b', { text: 'Manicule' }), version)), actions.length ? h('div', { class: 'set-actions' }, ...actions) : null],
  };
}

function settingsScreen(sections, part) {
  const list = sections.filter((section) => section && section.kids.some((kid) => kid !== null && kid !== undefined && kid !== ''));
  const ids = list.map((section) => section.id || section.label.toLowerCase());
  const remembered = typeof spillMemory === 'function' ? spillMemory().settings : '';
  let current = ids.includes(part) ? part : ids.includes(remembered) ? remembered : ids[0];
  const nav = h('div', { class: 'set-nav', role: 'tablist', 'aria-label': 'Settings' });
  const stage = h('div', { class: 'set-stage' });
  const tabs = new Map();
  const pages = new Map();
  list.forEach((section, index) => {
    const id = ids[index];
    const tab = h('button', {
      type: 'button',
      class: 'list-row set-tab',
      role: 'tab',
      id: `set-tab-${id}`,
      'data-section': id,
      'aria-controls': `set-page-${id}`,
      html: `${icon(section.icon, 18)}<span>${section.label}</span>`,
    });
    const page = h('div', { class: 'spill-page set-page', role: 'tabpanel', id: `set-page-${id}`, 'data-section': id, 'aria-labelledby': tab.id }, h('h2', { class: 'set-head', text: section.label }), ...section.kids.filter((kid) => kid));
    page.hidden = id !== current;
    tabs.set(id, tab);
    pages.set(id, page);
    nav.append(tab);
    stage.append(page);
  });
  const paint = () => {
    tabs.forEach((tab, id) => {
      const on = id === current;
      tab.classList.toggle('on', on);
      tab.setAttribute('aria-selected', String(on));
      tab.tabIndex = on ? 0 : -1;
    });
  };
  const wrap = h('div', { class: `set-wrap${settingsTwo() ? ' set-two' : ''}` }, nav, stage);
  const show = (id) => {
    if (!pages.has(id) || id === current) return;
    current = id;
    if (typeof spillRemember === 'function') spillRemember('settings', id);
    paint();
    pages.forEach((page, name) => {
      page.hidden = name !== id;
      page.classList.toggle('set-in', name === id);
    });
    const body = wrap.closest('.panel-body');
    if (body) body.scrollTop = 0;
    const tab = tabs.get(id);
    if (!wrap.classList.contains('set-two') && tab.scrollIntoView) tab.scrollIntoView({ block: 'nearest', inline: 'center', behavior: 'smooth' });
  };
  const step = (by) => {
    const next = ids[(ids.indexOf(current) + by + ids.length) % ids.length];
    show(next);
    return tabs.get(next);
  };
  nav.addEventListener('click', (event) => {
    const tab = event.target.closest('.set-tab');
    if (tab) show(tab.dataset.section);
  });
  nav.addEventListener('keydown', (event) => {
    if (event.ctrlKey || event.altKey || event.metaKey) return;
    const by = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 }[event.key];
    const end = { Home: 0, End: ids.length - 1 }[event.key];
    if (!by && end === undefined) return;
    event.preventDefault();
    event.stopPropagation();
    if (by) step(by).focus();
    else {
      show(ids[end]);
      tabs.get(ids[end]).focus();
    }
  });
  nav.show = show;
  nav.step = step;
  nav.ends = (last) => {
    const id = ids[last ? ids.length - 1 : 0];
    show(id);
    return tabs.get(id);
  };
  stage.pill = nav;
  wrap.pill = nav;
  paint();
  if (typeof spillRemember === 'function') spillRemember('settings', current);
  requestAnimationFrame(() => {
    const tab = tabs.get(current);
    if (tab && nav.isConnected && !wrap.classList.contains('set-two')) nav.scrollLeft = tab.offsetLeft - (nav.clientWidth - tab.offsetWidth) / 2;
  });
  return wrap;
}

function settingsKeys(event) {
  if (event.key !== 'Tab' || !event.ctrlKey || event.altKey || event.metaKey) return;
  if (typeof S === 'undefined' || !S.settingsOpen) return;
  const nav = document.querySelector('#panel:not([hidden], .leaving) .set-nav');
  if (!nav) return;
  event.preventDefault();
  event.stopPropagation();
  const inside = nav.contains(document.activeElement);
  const tab = nav.step(event.shiftKey ? -1 : 1);
  if (inside) tab.focus();
}

function settingsFit() {
  const wrap = document.querySelector('#panel .set-wrap');
  if (!wrap) return;
  const two = settingsTwo();
  if (wrap.classList.contains('set-two') === two) return;
  wrap.classList.toggle('set-two', two);
  if (typeof flowFitPages === 'function' && typeof FLOW !== 'undefined' && FLOW.on) requestAnimationFrame(() => flowFitPages());
}

window.addEventListener('keydown', settingsKeys, true);
window.addEventListener('resize', settingsFit);

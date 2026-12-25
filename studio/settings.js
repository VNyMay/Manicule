const SETTINGS = { wide: 520, levels: ['light', 'medium', 'heavy'], names: { heavy: 'Full', medium: 'Less', light: 'Minimal' }, stale: false };

const SET_KINDS = {
  design: { title: 'Design', memory: 'design', swap: 'App settings', to: 'app', icon: 'gear', ids: ['page', 'cover', 'headings', 'contents'] },
  app: { title: 'App settings', memory: 'settings', swap: 'This document', to: 'design', icon: 'arrowLeft', ids: ['appearance', 'editing', 'mani', 'record', 'file', 'about'] },
};

const SET_MOVED = { writing: 'page', essay: 'cover', storage: 'file' };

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
  const glow = h('input', { type: 'checkbox', 'aria-label': 'Light under the pointer' });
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
  return [settingRow('Animations', slot, true), settingRow('Light under the pointer', h('div', { class: 'field set-glow' }, glow))];
}

document.addEventListener('motionlevel', () => {
  document.querySelectorAll('#panel .set-motion').forEach((slot) => slot.paint && slot.paint());
});

function setSwitch(on, onChange, label) {
  const box = h('input', { type: 'checkbox', 'aria-label': label });
  if (typeof switchMotion === 'function') switchMotion(box);
  box.checked = on;
  box.addEventListener('change', () => onChange(box.checked));
  return h('div', { class: 'field' }, box);
}

function setMore(id, rows) {
  const kids = rows.filter(Boolean);
  return kids.length ? blockMore(`set-${id}`, kids) : null;
}

function setPics(label, options, value, onPick, columns = 4) {
  const box = h('div', { class: 'set-pics', role: 'radiogroup', 'aria-label': label, style: `--columns:${columns}` });
  const pics = () => [...box.querySelectorAll('.set-pic')];
  box.mark = (now) => {
    const any = options.some((option) => option.value === now);
    pics().forEach((pic, index) => {
      const on = pic.dataset.value === now;
      pic.classList.toggle('on', on);
      pic.setAttribute('aria-checked', String(on));
      pic.tabIndex = on || (!any && !index) ? 0 : -1;
    });
  };
  options.forEach((option) => {
    const pic = h(
      'button',
      { type: 'button', class: 'set-pic', role: 'radio', 'data-value': option.value, 'aria-label': option.label },
      h('span', { class: `set-pic-art${option.kind ? ` ${option.kind}` : ''}`, html: option.art }),
      h('span', { class: 'set-pic-name', text: option.label }),
    );
    pic.addEventListener('click', () => {
      if (pic.classList.contains('on')) return;
      box.mark(option.value);
      if (!(typeof motionCalm === 'function' && motionCalm())) pic.firstChild.animate([{ scale: 0.94 }, { scale: 1 }], { duration: 320, easing: motionEase('spring') });
      onPick(option.value);
    });
    box.append(pic);
  });
  box.addEventListener('keydown', (event) => {
    const by = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: columns, ArrowUp: -columns }[event.key];
    const list = pics();
    const at = list.indexOf(document.activeElement);
    if (!by || at < 0) return;
    event.preventDefault();
    event.stopPropagation();
    const next = list[Math.max(0, Math.min(list.length - 1, at + by))];
    next.click();
    next.focus({ preventScroll: true });
  });
  box.mark(value);
  return box;
}

function setSheet(markup) {
  return `<svg viewBox="0 0 60 76" aria-hidden="true">${markup}</svg>`;
}

function setLines(x, y, wide, rows, gap, ends = []) {
  return Array.from({ length: rows }, (_, index) => `<rect class="sp-text" x="${x}" y="${(y + index * gap).toFixed(1)}" width="${(wide * (ends[index % (ends.length || 1)] || 1)).toFixed(1)}" height="1.6" rx="0.8"/>`).join('');
}

const SET_RAGGED = [0.96, 0.88, 1, 0.82];

const SET_LOOKS_OF_PAGE = [
  { value: '', label: 'Standard', art: setSheet(`<text class="sp-serif" x="8" y="15">1 Title</text><path class="sp-rule" d="M8 18.5h44"/>${setLines(8, 24, 44, 5, 5.4, [1, 1, 1, 1, 0.6])}${setLines(8, 53, 44, 3, 5.4)}`) },
  { value: 'document', label: 'Document', art: setSheet(`<text class="sp-serif sp-thin" x="8" y="15">Title</text><path class="sp-rule" d="M8 16.8h17"/><rect class="sp-text" x="12" y="23" width="38" height="2" rx="1"/>${setLines(8, 28, 44, 3, 5, SET_RAGGED)}<rect class="sp-text" x="12" y="46" width="39" height="2" rx="1"/>${setLines(8, 51, 44, 4, 5, SET_RAGGED)}`) },
  { value: 'compact', label: 'Compact', art: setSheet(`<text class="sp-serif sp-small sp-colour" x="8" y="14">1 Title</text>${setLines(8, 18.5, 44, 5, 3.6, SET_RAGGED)}<text class="sp-serif sp-small sp-colour" x="8" y="43.5">2 Next</text>${setLines(8, 48, 44, 6, 3.6, SET_RAGGED)}`) },
  { value: 'classic', label: 'Classic look', art: setSheet(`<text class="sp-sans" x="8" y="15">Title</text>${setLines(8, 21, 44, 4, 4.6, SET_RAGGED)}${setLines(8, 43, 44, 5, 4.6, SET_RAGGED)}`) },
];

const SET_MARGIN_PICS = [
  ['15', 'Narrow', 4.5],
  ['25', 'Normal', 8.5],
  ['35', 'Wide', 13],
].map(([value, label, side]) => ({ value, label, art: setSheet(`<rect class="sp-block" x="${side}" y="${side}" width="${60 - side * 2}" height="${76 - side * 2}" rx="1"/>${setLines(side + 2.5, side + 4, 55 - side * 2, Math.floor((70 - side * 2) / 5.2), 5.2)}`) }));

const SET_LANGUAGES = [['', 'English'], ['fr', 'Français'], ['es', 'Español'], ['de', 'Deutsch'], ['it', 'Italiano'], ['pt', 'Português'], ['nl', 'Nederlands'], ['ar', 'العربية'], ['zh', '中文'], ['ja', '日本語'], ['ko', '한국어'], ['ru', 'Русский'], ['hi', 'हिन्दी'], ['tr', 'Türkçe']].map(([value, label]) => ({ value, label }));

const SET_CITE_NAMES = { apa: 'APA 7', mla: 'MLA 9', harvard: 'Harvard', chicago: 'Chicago author-date', 'chicago-notes': 'Chicago notes', ieee: 'IEEE' };

const SET_WORD_COUNTS = [{ value: '', label: 'Off' }, { value: 'sections', label: 'Sections' }, { value: 'all', label: 'Sections and sub-sections' }];

const SET_FIELDS = {
  font: { label: 'Font', font: 'Cambria' },
  'font-size': { label: 'Font size', num: ['10', '10.5', '11', '11.5', '12', '13', '14', '16', '18'], min: 6, max: 40, empty: '11' },
  'line-spacing': { label: 'Line spacing', num: [{ value: '', label: 'Automatic' }, { value: '1', label: 'Single' }, { value: '1.15', label: '1.15' }, { value: '1.5', label: '1.5' }, { value: '2', label: 'Double' }], min: 1, max: 3, empty: 'Automatic' },
  paper: { label: 'Paper', pick: ['A4', 'Letter', 'A5', 'Legal'].map((value) => ({ value, label: value })) },
  accent: { label: 'Colour', colour: true, always: true },
  language: { label: 'Language', pick: SET_LANGUAGES },
  'heading-font': { label: 'Font', font: 'Same as text' },
  'heading-size': { label: 'Size', num: [{ value: '', label: 'Automatic' }, ...['13', '14', '15', '16', '17', '18', '20', '22', '24'].map((value) => ({ value, label: `${value} pt` }))], min: 6, max: 72, empty: 'Automatic' },
  'heading-color': { label: 'Colour', colour: true },
  'heading-align': { label: 'Align', seg: [{ value: '', title: 'Left', icon: 'alignLeft' }, { value: 'center', title: 'Centre', icon: 'alignCenter' }, { value: 'right', title: 'Right', icon: 'alignRight' }] },
  'heading-case': { label: 'Capitals', pick: [{ value: '', label: 'Normal' }, { value: 'upper', label: 'ALL CAPS' }] },
  'heading-numbers': { label: 'Number the headings' },
  'section-breaks': { label: 'Start on a new page' },
  'heading-words': { label: 'Word counts', pick: SET_WORD_COUNTS },
  contents: { label: 'Contents page' },
  'contents-title': { label: 'Title', text: 'Contents' },
  'contents-depth': { label: 'Heading levels', seg: [{ value: '1', label: '1' }, { value: '', label: '2' }] },
  'contents-numbers': { label: 'Section numbers' },
  'contents-dots': { label: 'Dots to page number' },
  'contents-words': { label: 'Word counts', pick: SET_WORD_COUNTS },
  'list-of-figures': { label: 'List of figures', off: true },
  'list-of-tables': { label: 'List of tables', off: true },
};

function setValue(key) {
  return typeof placedPage === 'function' && placedPage(key) ? 'yes' : String(headerValue(key) || '');
}

function setYes(key) {
  const now = setValue(key);
  return SET_FIELDS[key] && SET_FIELDS[key].off ? /^(yes|on|true)$/i.test(now) : !/^(no|off|false)$/i.test(now);
}

function setControl(key, after = null) {
  const field = SET_FIELDS[key];
  const now = setValue(key);
  const put = (value) => {
    setHeader(key, value);
    if (after) after(value);
  };
  if (field.num) return numberBox({ value: now, choices: field.num, min: field.min, max: field.max, empty: field.empty, title: field.label, base: () => parseFloat(now) || 11, onPick: put });
  if (field.font) return fontPicker(now, put, { empty: field.font });
  if (field.colour) return colourButton(/^#[0-9a-f]{6}$/i.test(now) ? now : '', put, !field.always);
  if (field.text) return wrapText(now, put, field.text);
  if (field.seg) return segmented(field.seg, field.seg.some((item) => item.value === now) ? now : '', put);
  if (field.pick) return dropdown({ choices: field.pick.some((item) => item.value === now) ? field.pick : [...field.pick, { value: now, label: now }], value: now, onPick: put });
  return setSwitch(
    setYes(key),
    (on) => {
      placedSetting(key, on ? 'yes' : 'no');
      if (after) after(on);
    },
    field.label,
  );
}

function setRow(key, after = null) {
  const control = setControl(key, after);
  return settingRow(SET_FIELDS[key].label, control.classList.contains('field') ? control : h('div', { class: 'field' }, control));
}

function setLookNow() {
  return String(headerValue('look') || '').trim().toLowerCase().replace(/^essay$/, '');
}

function setLookPick(value) {
  const was = setLookNow();
  if (value === was) return;
  SETTINGS.stale = true;
  if (value === 'classic' || was === 'classic') classicDesign();
  if (setLookNow() === value) return;
  commitHistory();
  setHeader('look', value);
  commitHistory();
}

function setMargins() {
  const now = String(parseFloat(headerValue('margins')) || 25);
  const number = numberBox({ value: now, min: 5, max: 60, empty: '25', unit: 'mm', title: 'Margins in millimetres', className: 'set-mm', base: () => parseFloat(headerValue('margins')) || 25, onPick: (value) => {
    setHeader('margins', value);
    pics.mark(value || '25');
  } });
  const pics = setPics('Margins', SET_MARGIN_PICS, now, (value) => {
    setHeader('margins', value);
    number.setValue(value);
  });
  pics.append(h('div', { class: 'set-exact' }, number, h('span', { class: 'set-pic-name', text: 'Exact' })));
  return pics;
}

function setCiteRow() {
  if (typeof openSourcesPanel !== 'function') return null;
  const style = String(headerValue('citations') || 'apa').toLowerCase();
  const link = h('button', { type: 'button', class: 'set-link', html: `<span>${SET_CITE_NAMES[style] || SET_CITE_NAMES.apa}</span>${icon('chevron', 16)}` });
  link.addEventListener('click', () => openSourcesPanel());
  return settingRow('Citation style', h('div', { class: 'field' }, link));
}

function settingsPage() {
  const font = settingRow('Font', h('div', { class: 'field set-pair' }, setControl('font'), setControl('font-size')));
  return {
    label: 'Page',
    icon: 'page',
    kids: [settingRow('Look', setPics('Look', SET_LOOKS_OF_PAGE, setLookNow(), setLookPick), true), font, setRow('line-spacing'), settingRow('Margins', setMargins(), true), setMore('page', [setRow('paper'), setRow('accent'), setRow('language'), setCiteRow()])],
  };
}

const SET_HEADING_PICS = [
  { value: '', label: 'Full line', kind: 'type', art: '<b class="sh-line">Title</b>' },
  { value: 'underline', label: 'Under the words', kind: 'type', art: '<b class="sh-under">Title</b>' },
  { value: 'plain', label: 'Plain', kind: 'type', art: '<b class="sh-plain">Title</b>' },
  { value: 'bold', label: 'Bold', kind: 'type', art: '<b>Title</b>' },
  { value: 'accent', label: 'Colour', kind: 'type', art: '<b class="sh-colour">Title</b>' },
];

function settingsHeadings() {
  const style = String(headerValue('heading-style') || '').trim().toLowerCase().replace(/^rule$/, '');
  const pics = setPics('Style', SET_HEADING_PICS, style, (value) => setHeader('heading-style', value), 3);
  const face = headerValue('heading-font') || headerValue('font') || 'Cambria';
  pics.style.setProperty('--face', `"${String(face).replace(/"/g, '')}"`);
  if (/^#[0-9a-f]{6}$/i.test(headerValue('accent'))) pics.style.setProperty('--ink', headerValue('accent'));
  return {
    label: 'Headings',
    icon: 'heading',
    kids: [
      settingRow('Style', pics, true),
      settingRow('Font', h('div', { class: 'field' }, setControl('heading-font', (value) => pics.style.setProperty('--face', `"${value || headerValue('font') || 'Cambria'}"`)))),
      setRow('heading-numbers'),
      setRow('section-breaks'),
      setMore('headings', ['heading-size', 'heading-color', 'heading-align', 'heading-case', 'heading-words'].map((key) => setRow(key))),
    ],
  };
}

function setTocLook() {
  const box = h('div', { class: 'set-toc', 'aria-hidden': 'true' });
  const real = typeof headingList === 'function' ? headingList().filter((item) => item.level < 3 && !/^(references|works cited|bibliography|appendix\b)/i.test(item.text)) : [];
  const sample = real.length > 2 ? real : [['Introduction', 1], ['Method', 1], ['Materials', 2], ['Results', 1]].map(([text, level]) => ({ text, level }));
  box.paint = () => {
    const dots = setYes('contents-dots');
    const numbers = setYes('contents-numbers') && setYes('heading-numbers');
    const only = setValue('contents-depth') === '1';
    let main = 0;
    let sub = 0;
    const rows = sample.map((item) => {
      if (item.level === 1) {
        main += 1;
        sub = 0;
      } else sub += 1;
      return { ...item, mark: item.level === 1 ? String(main) : `${main}.${sub}` };
    });
    const shown = rows.filter((item) => !only || item.level === 1).slice(0, 4);
    box.classList.toggle('off', !setYes('contents'));
    box.replaceChildren(
      h('b', { text: setValue('contents-title') || 'Contents' }),
      ...shown.map((item, index) => h('div', { class: `set-toc-row${item.level > 1 ? ' sub' : ''}` }, numbers ? h('span', { text: item.mark }) : null, h('span', { class: 'set-toc-name', text: item.text }), h('i', { class: dots ? 'dots' : '' }), h('span', { text: String(item.range && S.regions && (S.regions[item.range.id] || [])[0] ? S.pages[S.regions[item.range.id][0].page].label || '' : index + 1) }))),
    );
  };
  box.paint();
  return box;
}

function settingsContents() {
  const rest = h('div', { class: 'set-rest' });
  const show = (on) => foldTo(rest, on);
  rest.append(setRow('contents-depth'), setRow('list-of-figures'), setRow('list-of-tables'), setMore('contents', ['contents-title', 'contents-numbers', 'contents-dots', 'contents-words'].map((key) => setRow(key))));
  rest.hidden = !setYes('contents');
  return { label: 'Contents', icon: 'list', kids: [setRow('contents', show), rest] };
}

function settingsAppearance() {
  return {
    label: 'Appearance',
    icon: 'palette',
    kids: [settingRow('Theme', themeGrid(), true), settingRow('Interface size', sizePicker(), true), setMore('appearance', settingsMotionRows())],
  };
}

function settingsEditing() {
  const kids = [];
  if (typeof spellMode === 'function' && !(typeof SPELL !== 'undefined' && SPELL.failed) && (typeof spellLang !== 'function' || spellLang() === 'en')) {
    kids.push(settingRow('Spelling', segmented([{ value: 'auto', label: 'Automatic' }, { value: 'en-GB', label: 'British' }, { value: 'en-US', label: 'American' }], spellMode(), spellPick), true));
  }
  if (typeof flowSmartOn === 'function') {
    const smart = setSwitch(
      flowSmartOn(),
      (on) => {
        if (typeof SMART_KEY !== 'undefined') localStorage.setItem(SMART_KEY, on ? '1' : '0');
        else if (on !== flowSmartOn()) flowSmartToggle();
      },
      'Turn -> into arrows',
    );
    smart.classList.add('set-smart');
    kids.push(settingRow('Turn -> into arrows', smart));
  }
  if (typeof flowFocusMode === 'function' && typeof focusWanted === 'function') {
    const focus = setSwitch(
      focusWanted(),
      (on) => {
        localStorage.setItem(FOCUS_KEY, on ? '1' : '0');
        if (on === focusOn()) return;
        if (!on) return flowFocusMode(false);
        if (!focusInWrite()) return;
        closeSettings();
        setTimeout(() => flowFocusMode(true), 180);
      },
      'Focus mode',
    );
    focus.classList.add('set-focus');
    kids.push(settingRow('Focus mode', focus));
  }
  return { label: 'Editing', icon: 'textIcon', kids };
}

function settingsRecord() {
  const stamps = settingRow('Prove the date online', setSwitch(localStorage.getItem('studio.stamps') !== 'off', (on) => localStorage.setItem('studio.stamps', on ? 'on' : 'off'), 'Prove the date online'));
  stamps.title = 'Sends only a fingerprint of the file to public timestamp servers, never your text';
  return { label: 'Record', icon: 'proofShield', kids: [stamps] };
}

function settingsStorage() {
  const kids = [];
  settingsFolder({ append: (...rows) => kids.push(...rows) });
  kids.push(backupRow());
  const keep = segmented(
    [{ value: 0, label: 'Off' }, { value: 30, label: '30 days' }, { value: 365, label: '1 year' }, { value: 9999, label: 'Always' }],
    keepVersions(),
    (value) => {
      localStorage.setItem('studio.keep', String(value));
      if (S.name) saveSend({ text: S.source, path: S.path, rev: S.rev, stamp: saveStamp(), always: true });
    },
  );
  kids.push(setMore('file', [settingRow('Keep version history', keep, true)]));
  return { label: 'Storage', icon: 'folder', kids };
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
    const sign = JSON.stringify(info);
    if (!fresh && where.shownInfo === sign) return;
    where.shownInfo = sign;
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
    const open = [...(info.services || []).filter((item) => !item.used), ...cloudOffers(info)];
    list.replaceChildren(
      ...open.map((item) => {
        const button = h(
          'button',
          { type: 'button', class: 'list-row cloud-option', 'data-kind': item.kind, 'data-root': item.root },
          h('span', { class: 'cloud-mark', html: icon('cloud', 18) }),
          h('span', { class: 'cloud-main' }, h('b', { text: item.name }), item.root ? h('span', { text: storageShort(item.root), title: item.root }) : ''),
          h('span', { class: 'cloud-go', text: cloudWord(item) }),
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
  if (typeof STORE !== 'undefined') paint(STORE.info);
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
    label: 'About',
    icon: 'info',
    kids: [h('div', { class: 'set-about' }, h('img', { src: 'brand-mark.png', alt: '', width: 44, height: 44 }), h('div', { class: 'set-about-name' }, h('b', { text: 'Manicule' }), version)), actions.length ? h('div', { class: 'set-actions' }, ...actions) : null],
  };
}

function setLookFace(theme) {
  const face = h('div', { class: 'sl-face', 'data-theme': theme });
  face.innerHTML =
    '<div class="sl-bar"><i class="sl-brand"></i><span class="sl-modes"><i class="on"></i><i></i><i></i></span><span class="sl-title"></span><b class="sl-cta"></b></div>' +
    '<div class="sl-desk"><div class="sl-page"><i class="sl-h"></i><i class="sl-p"></i><i class="sl-p"><u></u></i><i class="sl-p sl-short"></i><i class="sl-p"></i><i class="sl-p sl-short"><em></em></i></div>' +
    '<div class="sl-card"><i class="sl-tag"></i><i class="sl-p"></i><i class="sl-p sl-short"></i></div></div>';
  return face;
}

function setLookDur() {
  const state = settingsMotion();
  const level = state ? state.level : 'heavy';
  return { heavy: 640, medium: 420, light: 200 }[level] || 640;
}

const SET_PREVIEW = { stop: () => {} };

function setLook() {
  const look = h('div', { class: 'sl-look', role: 'img', 'aria-label': 'Preview' });
  const calm = () => typeof motionCalm === 'function' && motionCalm();
  let shown = '';
  let hover = '';
  let size = UI.size;
  let sizeTimer = 0;
  const play = () => {
    look.style.setProperty('--sl-dur', `${calm() ? 0 : setLookDur()}ms`);
    look.classList.remove('sl-play');
    void look.offsetWidth;
    look.classList.add('sl-play');
  };
  const show = (theme, wipe = true) => {
    if (!theme || theme === shown) return;
    shown = theme;
    const face = setLookFace(theme);
    const old = [...look.querySelectorAll('.sl-face')];
    look.append(face);
    if (!wipe || !old.length || calm()) {
      old.forEach((node) => node.remove());
      return;
    }
    face.classList.add('sl-wipe');
    face.addEventListener(
      'animationend',
      () => {
        old.forEach((node) => node.remove());
        face.classList.remove('sl-wipe');
      },
      { once: true },
    );
  };
  look.peek = (theme) => {
    hover = theme || '';
    show(hover || UI.theme);
  };
  look.play = play;
  show(UI.theme, false);
  SET_PREVIEW.stop();
  const watch = new MutationObserver(() => {
    if (!look.isConnected) {
      SET_PREVIEW.stop();
      return;
    }
    if (!hover) show(UI.theme);
    if (UI.size !== size) {
      size = UI.size;
      clearTimeout(sizeTimer);
      sizeTimer = setTimeout(play, 340);
    }
  });
  watch.observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme', 'style'] });
  document.addEventListener('motionlevel', play);
  SET_PREVIEW.stop = () => {
    watch.disconnect();
    document.removeEventListener('motionlevel', play);
    SET_PREVIEW.stop = () => {};
  };
  requestAnimationFrame(play);
  return look;
}

function setLine() {
  const box = h('div', { class: 'sl-sample', 'aria-hidden': 'true' });
  box.paint = () => {
    const smart = typeof flowSmartOn === 'function' ? flowSmartOn() : true;
    const variant = typeof spellVariant === 'function' ? spellVariant() : 'en-GB';
    const focus = typeof focusWanted === 'function' && focusWanted();
    const [open, close, mark] = smart ? ['\u201c', '\u201d', '\u2019'] : ['"', '"', "'"];
    const dash = smart ? '\u2013' : '-';
    const arrow = smart ? '\u2192' : '->';
    const wrong = variant === 'en-US' ? 'colour' : 'color';
    box.classList.toggle('sl-focus', focus);
    box.replaceChildren(
      h('b', { class: 'sl-head' }, h('span', { text: '2' }), 'Steam and the city'),
      h('p', { class: 'sl-dim' }, `The mills, 1760${dash}1800: water ${arrow} steam.`),
      h(
        'p',
        { class: 'sl-now' },
        `${open}Steam changed everything${close}, one historian wrote `,
        h('span', { class: 'sl-cite', text: '(Ashton, 1948)' }),
        `. It${mark}s the `,
        h('span', { class: 'sl-bad', text: wrong }),
        ' of the age.',
        h('i', { class: 'sl-caret' }),
      ),
      h('p', { class: 'sl-dim' }, 'Factories followed the coal, and towns grew around them. Within a lifetime the same change had reached the cities.'),
    );
  };
  box.paint();
  return box;
}

function setTimeline() {
  const box = h('div', { class: 'sl-record', 'aria-hidden': 'true' });
  const draw = (sessions) => {
    const recent = sessions.slice(-18);
    if (!recent.length) {
      box.classList.add('sl-none');
      box.replaceChildren(typeof blankBlock === 'function' ? blankBlock('proof', 'Sessions appear here as you write') : '');
      return;
    }
    box.classList.remove('sl-none');
    const most = Math.max(1, ...recent.map((item) => Number(item.minutes) || 0));
    const minutes = sessions.reduce((sum, item) => sum + (Number(item.minutes) || 0), 0);
    const track = h(
      'div',
      { class: 'sl-track' },
      ...recent.map((item, index) => h('i', { class: `sl-bar-t${(Number(item.words) || 0) < 0 ? ' down' : ''}`, style: `--v:${Math.max(0.12, (Number(item.minutes) || 0) / most).toFixed(3)};--n:${index}` })),
    );
    const time = minutes >= 60 ? `${Math.floor(minutes / 60)} h ${Math.round(minutes % 60)} min` : `${Math.round(minutes)} min`;
    box.replaceChildren(h('div', { class: 'sl-chart' }, track, h('i', { class: 'sl-seal' })), h('div', { class: 'sl-sum', text: `${sessions.length} ${sessions.length === 1 ? 'session' : 'sessions'} \u00b7 ${time}` }));
  };
  draw([]);
  if (typeof api === 'function' && typeof S !== 'undefined' && S.path)
    api('/api/record')
      .then((data) => data && box.isConnected && settingsGrow(box, () => draw(data.sessions || [])))
      .catch(() => {});
  return box;
}

function settingsGrow(inside, change) {
  const wrap = inside && inside.closest ? inside.closest('.set-wrap') : null;
  const panel = wrap && wrap.closest('#panel');
  const grow = panel && wrap.classList.contains('set-two') && !document.documentElement.classList.contains('side-sheet') && !(typeof motionCalm === 'function' && motionCalm());
  if (!grow || SETTINGS.growing) return change();
  const before = parseFloat(getComputedStyle(panel).height);
  if (panel.sizeTurn) panel.sizeTurn.cancel();
  SETTINGS.growing = true;
  try {
    change();
  } finally {
    SETTINGS.growing = false;
  }
  const after = parseFloat(getComputedStyle(panel).height);
  if (Math.abs(after - before) > 1) panel.sizeTurn = panel.animate([{ height: `${before}px` }, { height: `${after}px` }], { duration: 340, easing: 'cubic-bezier(0.16, 1, 0.3, 1)' });
}

const SET_LOOKS = { appearance: setLook, editing: setLine, record: setTimeline, contents: setTocLook };

const SET_BUILD = {
  page: settingsPage,
  cover: () => settingsCover(),
  headings: settingsHeadings,
  contents: settingsContents,
  appearance: settingsAppearance,
  editing: settingsEditing,
  mani: () => (typeof settingsMani === 'function' ? settingsMani() : null),
  record: settingsRecord,
  file: settingsStorage,
  about: settingsAbout,
};

function settingsDoc() {
  return Boolean(S.name) && !document.documentElement.classList.contains('home');
}

function settingsKind(part) {
  return SET_KINDS.design.ids.includes(part) && settingsDoc() ? 'design' : 'app';
}

function settingsKids(id) {
  const section = SET_BUILD[id]();
  const kids = section ? section.kids.filter((kid) => kid !== null && kid !== undefined && kid !== '') : [];
  return kids.length ? { ...section, kids } : null;
}

function settingsDress(page, id, group) {
  if (page.look || !SET_LOOKS[id] || (id === 'record' && !settingsDoc())) return;
  page.look = SET_LOOKS[id]();
  group.before(h('div', { class: 'set-show' }, page.look));
  if (page.look.ready) page.look.ready();
  if (id === 'appearance') {
    const grid = page.querySelector('.themes');
    if (grid) {
      const peek = (event) => {
        const pick = event.target.closest && event.target.closest('.theme');
        page.look.peek(pick ? pick.dataset.pick : '');
      };
      grid.addEventListener('pointerover', peek);
      grid.addEventListener('focusin', peek);
      grid.addEventListener('pointerleave', () => page.look.peek(''));
      grid.addEventListener('focusout', (event) => {
        if (!grid.contains(event.relatedTarget)) page.look.peek('');
      });
    }
  }
  if (page.look.paint) {
    const again = () => requestAnimationFrame(() => page.look.paint());
    page.addEventListener('change', again);
    page.addEventListener('click', again);
    page.addEventListener('input', again);
  }
}

function settingsScreen(kind, part) {
  const spec = SET_KINDS[kind];
  const list = spec.ids.map((id) => ({ id, section: settingsKids(id) })).filter((item) => item.section);
  const ids = list.map((item) => item.id);
  const remembered = typeof spillMemory === 'function' ? spillMemory()[spec.memory] : '';
  let current = ids.includes(part) ? part : ids.includes(remembered) ? remembered : ids[0];
  const nav = h('div', { class: 'set-nav', role: 'tablist', 'aria-label': spec.title });
  const stage = h('div', { class: 'set-stage' });
  const tabs = new Map();
  const pages = new Map();
  list.forEach(({ id, section }) => {
    const tab = h('button', {
      type: 'button',
      class: 'list-row set-tab',
      role: 'tab',
      id: `set-tab-${id}`,
      'data-section': id,
      'aria-controls': `set-page-${id}`,
      html: `<span class="set-chip">${icon(section.icon, 17)}</span><span>${section.label}</span>`,
    });
    const group = h('div', { class: 'set-group' }, ...section.kids);
    const page = h('div', { class: 'spill-page set-page', role: 'tabpanel', id: `set-page-${id}`, 'data-section': id, 'aria-labelledby': tab.id }, h('h2', { class: 'set-head', text: section.label }), group);
    page.dress = () => settingsDress(page, id, group);
    page.redraw = () => {
      const fresh = settingsKids(id);
      if (!fresh) return;
      settingsGrow(page, () => group.replaceChildren(...fresh.kids));
      if (page.look && page.look.paint) page.look.paint();
    };
    page.hidden = id !== current;
    if (!page.hidden) page.dress();
    tabs.set(id, tab);
    pages.set(id, page);
    nav.append(tab);
    stage.append(page);
  });
  const paint = () => {
    S.coverOpen = current === 'cover';
    tabs.forEach((tab, id) => {
      const on = id === current;
      tab.classList.toggle('on', on);
      tab.setAttribute('aria-selected', String(on));
      tab.tabIndex = on ? 0 : -1;
    });
  };
  const side = h('div', { class: 'set-side' }, nav);
  if (settingsDoc()) {
    const swap = h('button', { type: 'button', class: 'list-row set-swap', html: `${icon(spec.icon, 17)}<span>${spec.swap}</span>` });
    swap.addEventListener('click', () => settingsSwap(spec.to));
    side.append(h('div', { class: 'set-foot' }, swap));
  }
  const wrap = h('div', { class: `set-wrap${settingsTwo() ? ' set-two' : ''}`, 'data-kind': kind }, side, stage);
  const show = (id) => {
    if (!pages.has(id) || id === current) return;
    current = id;
    if (typeof spillRemember === 'function') spillRemember(spec.memory, id);
    paint();
    settingsGrow(wrap, () => pages.forEach((page, name) => {
      page.hidden = name !== id;
      page.classList.toggle('set-in', name === id);
      if (name === id) page.dress();
    }));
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
  if (typeof spillRemember === 'function') spillRemember(spec.memory, current);
  requestAnimationFrame(() => {
    const tab = tabs.get(current);
    if (tab && nav.isConnected && !wrap.classList.contains('set-two')) nav.scrollLeft = tab.offsetLeft - (nav.clientWidth - tab.offsetWidth) / 2;
  });
  return wrap;
}

function settingsWrap() {
  return S.settingsOpen ? document.querySelector('#panel:not([hidden], .leaving) > .panel-body > .set-wrap') : null;
}

function settingsFill(kind, part) {
  const root = document.getElementById('panel');
  root.classList.remove('wide');
  root.replaceChildren(
    h('div', { class: 'panel-head' }, h('span', { text: SET_KINDS[kind].title }), h('button', { class: 'round', html: icon('close', 16), title: 'Close', onclick: closeSettings })),
    h('div', { class: 'panel-body' }, settingsScreen(kind, part)),
  );
  root.classList.toggle('design-doc', kind === 'design');
}

function openSettings(part) {
  const want = SET_MOVED[part] || part;
  const kind = settingsKind(want);
  const live = settingsWrap();
  if (live && live.dataset.kind === kind) {
    const page = live.querySelector(`.set-page[data-section="${want}"]`);
    if (page) {
      page.redraw();
      live.pill.show(want);
    }
    return;
  }
  if (typeof modeHome === 'function') modeHome();
  closeEditor(true);
  S.panel = null;
  S.sel = null;
  S.settingsOpen = true;
  const root = document.getElementById('panel');
  root.replaceChildren();
  reveal(root);
  settingsFill(kind, want);
  placeOverlays();
}

function openDesign() {
  const live = settingsWrap();
  if (live && live.dataset.kind === 'design') return closeSettings();
  const last = typeof spillMemory === 'function' ? spillMemory().design : '';
  return openSettings(SET_KINDS.design.ids.includes(last) ? last : 'page');
}

function openAppSettings(part = 'appearance') {
  return openSettings(settingsKind(SET_MOVED[part] || part) === 'app' ? part : 'appearance');
}

function openColours() {
  const live = settingsWrap();
  if (live && live.dataset.kind === 'app') return closeSettings();
  return openSettings('appearance');
}

function settingsSwap(kind) {
  const root = document.getElementById('panel');
  const calm = typeof motionCalm === 'function' && motionCalm();
  const before = parseFloat(getComputedStyle(root).height);
  if (root.sizeTurn) root.sizeTurn.cancel();
  settingsFill(kind);
  placeOverlays();
  const swap = root.querySelector('.set-swap');
  if (swap) swap.focus({ preventScroll: true });
  if (calm) return;
  const from = kind === 'app' ? 14 : -14;
  const ease = 'cubic-bezier(0.16, 1, 0.3, 1)';
  [root.querySelector('.panel-head > span'), ...root.querySelectorAll('.set-tab, .set-foot'), root.querySelector('.set-page:not([hidden])')].forEach((node, index) => node && node.animate([{ opacity: 0, translate: `${from}px 0` }, { opacity: 1, translate: '0 0' }], { duration: 280, delay: Math.min(index, 6) * 18, easing: ease, fill: 'backwards' }));
  const after = parseFloat(getComputedStyle(root).height);
  if (Math.abs(after - before) > 1) root.sizeTurn = root.animate([{ height: `${before}px` }, { height: `${after}px` }], { duration: 340, easing: ease });
}

function settingsFresh() {
  const live = settingsWrap();
  const toc = live && live.querySelector('.set-page[data-section="contents"]');
  if (toc && toc.look) toc.look.paint();
  if (!SETTINGS.stale) return;
  SETTINGS.stale = false;
  if (!live || live.dataset.kind !== 'design') return;
  live.querySelectorAll('.set-page').forEach((page) => {
    if (!page.contains(document.activeElement) || !document.activeElement.matches('input, textarea')) page.redraw();
  });
}

function openCover() {
  return openSettings('cover');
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

document.addEventListener('mousedown', (event) => {
  if (settingsWrap() && document.documentElement.classList.contains('home') && event.target.closest && event.target.closest('#start, #bar') && !event.target.closest('#coloursBtn')) closeSettings();
});

layer(() => Boolean(settingsWrap()) && document.documentElement.classList.contains('home'), closeSettings);

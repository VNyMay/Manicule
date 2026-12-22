const XP = { node: null, anchor: null, kind: 'pdf', prefs: null, seq: 0, keys: null, outside: null, stage: null, swap: Promise.resolve() };

const XP_KINDS = [
  { value: 'pdf', label: 'PDF', hint: 'To print or hand in', icon: 'page', go: 'Export PDF' },
  { value: 'docx', label: 'Word', hint: 'To edit in Word', icon: 'file', go: 'Export Word' },
  { value: 'eb', label: 'Review copy', hint: 'With your writing record', icon: 'proofShield', go: 'Continue in Proof' },
  { value: 'map', label: 'Idea board', hint: 'As an image or PDF', icon: 'mindmap', go: 'Export image' },
];

const XP_BOARD = { png: 'Export image', pdf: 'Export PDF', svg: 'Export SVG' };

function xpStore() {
  try {
    return JSON.parse(localStorage.getItem('studio.export') || '{}') || {};
  } catch (error) {
    return {};
  }
}

function xpPrefs() {
  const saved = xpStore()[S.path || ''] || {};
  const map = typeof thinkXpPrefs === 'function' ? thinkXpPrefs() : { format: 'png', area: 'all', size: 'fit', bg: 'white' };
  return { kind: 'pdf', pages: 'all', range: '', comments: true, ...saved, map: { ...map, ...(saved.map || {}) } };
}

function xpRemember() {
  if (!S.path || !XP.prefs) return;
  const all = xpStore();
  all[S.path] = { kind: XP.kind, pages: XP.prefs.pages, range: XP.prefs.range, comments: XP.prefs.comments, map: XP.prefs.map };
  const keys = Object.keys(all);
  if (keys.length > 200) keys.slice(0, keys.length - 200).forEach((key) => delete all[key]);
  try {
    localStorage.setItem('studio.export', JSON.stringify(all));
    localStorage.setItem('studio.map-export', JSON.stringify(XP.prefs.map));
  } catch (error) {}
}

function xpKind(value) {
  return XP_KINDS.find((kind) => kind.value === value) || XP_KINDS[0];
}

function xpComments() {
  let count = 0;
  for (const found of String(S.source || '').matchAll(/^%%\s*comment\s*:\s*(\{.*\})\s*$/gim)) {
    try {
      const note = JSON.parse(found[1]);
      if (!(note.d && note.g)) count += 1;
    } catch (error) {}
  }
  return count;
}

function xpPicked() {
  const total = (S.pages || []).length;
  if (XP.kind !== 'pdf' || XP.prefs.pages !== 'some' || !total) return null;
  const picked = new Set();
  for (const part of String(XP.prefs.range || '').split(/[,;\s]+/)) {
    if (!part) continue;
    const found = part.match(/^(\d+)?\s*[-\u2013]\s*(\d+)?$|^(\d+)$/);
    if (!found) return 'bad';
    const first = found[3] ? +found[3] : +(found[1] || 1);
    const last = found[3] ? +found[3] : +(found[2] || total);
    if (first < 1 || last > total || first > last) return 'bad';
    for (let n = first; n <= last; n += 1) picked.add(n);
  }
  return picked.size ? picked : 'bad';
}

function xpRange(picked) {
  const runs = [];
  [...picked]
    .sort((a, b) => a - b)
    .forEach((page) => {
      const last = runs[runs.length - 1];
      if (last && last[1] === page - 1) last[1] = page;
      else runs.push([page, page]);
    });
  return runs.map(([first, last]) => (first === last ? String(first) : `${first}-${last}`)).join(', ');
}

function xpChoose(page, through = false) {
  const prefs = XP.prefs;
  const now = xpPicked();
  const picked = now instanceof Set ? now : new Set();
  if (through && XP.last) {
    const [from, to] = [XP.last, page].sort((a, b) => a - b);
    for (let n = from; n <= to; n += 1) picked.add(n);
  } else if (picked.has(page)) picked.delete(page);
  else picked.add(page);
  XP.last = page;
  prefs.pages = picked.size ? 'some' : 'all';
  prefs.range = xpRange(picked);
  xpRemember();
  const row = XP.node.querySelector('.xp-pick');
  if (row && row.paint) row.paint();
  xpPaint('quiet');
}

function xpMark(stage) {
  const picked = XP.kind === 'pdf' ? xpPicked() : null;
  const some = picked instanceof Set;
  stage.classList.toggle('some', some);
  stage.querySelectorAll('.xp-page').forEach((sheet, index) => {
    const on = some && picked.has(index + 1);
    sheet.classList.toggle('out', some && !on);
    sheet.classList.toggle('on', on);
    if (sheet.matches('button')) sheet.setAttribute('aria-pressed', String(on));
  });
}

function xpClose() {
  const node = XP.node;
  if (!node) return;
  XP.node = null;
  XP.seq += 1;
  document.removeEventListener('pointerdown', XP.outside, true);
  document.removeEventListener('click', XP.outside, true);
  document.removeEventListener('keydown', XP.keys, true);
  if (XP.anchor) {
    XP.anchor.classList.remove('open');
    XP.anchor.setAttribute('aria-expanded', 'false');
  }
  conceal(node, true);
}

function xpPageStage() {
  const pages = S.pages || [];
  const stage = h('div', { class: 'xp-pages' });
  if (!pages.length) {
    stage.append(h('div', { class: 'xp-empty', html: `${icon('page', 22)}<span>No pages yet</span>` }));
    return stage;
  }
  const choose = XP.kind === 'pdf';
  pages.forEach((page, index) => {
    const number = index + 1;
    const sheet = h(choose ? 'button' : 'div', { class: 'xp-page', type: choose ? 'button' : undefined, 'aria-label': choose ? `Page ${number}` : undefined, style: `aspect-ratio:${page.w} / ${page.h}` });
    if (page.url) sheet.append(h('img', { src: page.url, alt: '', loading: index < 6 ? 'eager' : 'lazy', decoding: 'async', draggable: 'false' }));
    if (choose) {
      sheet.append(h('span', { class: 'xp-tick', html: icon('check', 13) }));
      sheet.addEventListener('click', (event) => xpChoose(number, event.shiftKey));
    }
    sheet.append(h('span', { class: 'xp-number', text: String(number) }));
    stage.append(sheet);
  });
  if (choose) stage.classList.add('choose');
  xpMark(stage);
  if (XP.kind === 'eb') stage.prepend(h('div', { class: 'xp-seal', html: icon('proofShield', 18) }));
  return stage;
}

async function xpMapStage(seq) {
  const stage = h('div', { class: 'xp-map' });
  if (typeof thinkLoad === 'function' && (!THINK.board || THINK.path !== S.path)) await thinkLoad();
  if (seq !== XP.seq) return null;
  if (!THINK.board || typeof thinkScene !== 'function') {
    stage.append(h('div', { class: 'xp-empty', html: `${icon('mindmap', 22)}<span>No ideas yet</span>` }));
    return stage;
  }
  const prefs = XP.prefs.map;
  const picked = prefs.area === 'picked' && typeof thinkPickedIds === 'function' && thinkPickedIds().length ? new Set(thinkPickedIds()) : null;
  const bg = prefs.format === 'pdf' ? 'white' : prefs.bg;
  try {
    const scene = await thinkScene(THINK.board, { print: true, picked });
    if (seq !== XP.seq) return null;
    const page = thinkPage(scene, { size: prefs.size, bg });
    const sheet = h('figure', { class: `xp-board${bg === 'white' ? '' : ' clear'}`, style: `aspect-ratio:${page.w} / ${page.h}` });
    sheet.append(h('img', { src: `data:image/svg+xml;charset=utf-8,${encodeURIComponent(page.svg)}`, alt: '', draggable: 'false' }));
    stage.append(sheet);
    const density = prefs.size === 'fit' ? 2 : 3;
    stage.dataset.size = prefs.format === 'png' ? `${Math.round(page.w * density)} \u00d7 ${Math.round(page.h * density)} px` : `${Math.round(page.w)} \u00d7 ${Math.round(page.h)} pt`;
  } catch (error) {
    stage.append(h('div', { class: 'xp-empty', html: `${icon('mindmap', 22)}<span>No ideas yet</span>` }));
  }
  return stage;
}

function xpMeta(stage) {
  const pages = (S.pages || []).length;
  if (XP.kind === 'map') return stage && stage.dataset.size ? stage.dataset.size : '';
  if (!pages) return '';
  const picked = xpPicked();
  const all = `${pages} ${pages === 1 ? 'page' : 'pages'}`;
  const bits = [picked instanceof Set ? `${picked.size} of ${all}` : all];
  if (XP.kind === 'docx') {
    const notes = xpComments();
    if (notes) bits.push(XP.prefs.comments ? `${notes} ${notes === 1 ? 'comment' : 'comments'}` : 'No comments');
  }
  if (XP.kind === 'eb') bits.push('Writing record');
  return bits.join(' \u00b7 ');
}

async function xpPaint(soft = true) {
  const node = XP.node;
  if (!node) return;
  const seq = ++XP.seq;
  const view = node.querySelector('.xp-view');
  const meta = node.querySelector('.xp-meta');
  const stage = XP.kind === 'map' ? await xpMapStage(seq) : xpPageStage();
  if (!stage || seq !== XP.seq || !XP.node) return;
  const calm = typeof motionCalm === 'function' && motionCalm();
  const old = view.querySelector('.xp-stage');
  const fresh = h('div', { class: 'xp-stage' }, stage);
  const same = old && old.dataset.kind === XP.kind && soft === 'quiet';
  fresh.dataset.kind = XP.kind;
  if (old && !calm && !same) {
    await old.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 90, easing: 'ease-in', fill: 'forwards' }).finished.catch(() => {});
    if (seq !== XP.seq || !XP.node) return;
  }
  const keep = same && XP.kind !== 'map' ? old.querySelector('.xp-pages') : null;
  if (keep) {
    xpMark(keep);
  } else {
    if (old) old.replaceWith(fresh);
    else view.prepend(fresh);
    if (!calm && !same) fresh.animate([{ opacity: 0, transform: 'translateY(6px)' }, { opacity: 1, transform: 'none' }], { duration: 200, easing: 'cubic-bezier(0.2, 0.8, 0.2, 1)' });
  }
  if (meta) meta.textContent = xpMeta(stage);
}

function xpOption(label, control) {
  return h('div', { class: 'line xp-line' }, h('label', { text: label }), control);
}

function xpPages() {
  const prefs = XP.prefs;
  const range = h('input', { type: 'text', class: 'xp-range', spellcheck: 'false', autocomplete: 'off', placeholder: '1-3, 5', 'aria-label': 'Pages to export' });
  const slot = h('div', { class: 'xp-seg' });
  const check = () => {
    range.classList.toggle('bad', prefs.pages === 'some' && Boolean(range.value.trim()) && xpPicked() === 'bad');
    xpGoState();
  };
  const paint = () => {
    const old = slot.firstChild;
    const on = old && [...old.querySelectorAll('button')].findIndex((button) => button.classList.contains('on'));
    const want = prefs.pages === 'some' ? 1 : 0;
    if (document.activeElement !== range) range.value = prefs.pages === 'some' ? prefs.range || '' : '';
    if (on !== want) {
      slot.replaceChildren(
        segmented(
          [
            { value: 'all', label: 'All' },
            { value: 'some', label: 'Range' },
          ],
          prefs.pages,
          (value) => {
            prefs.pages = value;
            if (value === 'some') {
              range.value = prefs.range || '';
              requestAnimationFrame(() => range.focus({ preventScroll: true }));
            } else range.value = '';
            xpRemember();
            check();
            xpPaint('quiet');
          },
        ),
      );
    }
    check();
  };
  range.addEventListener('input', () => {
    prefs.range = range.value;
    if (prefs.pages !== 'some') {
      prefs.pages = 'some';
      paint();
    }
    xpRemember();
    check();
    xpPaint('quiet');
  });
  range.addEventListener('focus', () => {
    if (prefs.pages === 'some') return;
    prefs.pages = 'some';
    range.value = prefs.range || '';
    paint();
    xpPaint('quiet');
  });
  range.addEventListener('blur', () => {
    if (prefs.pages !== 'some' || range.value.trim()) return;
    prefs.pages = 'all';
    prefs.range = '';
    xpRemember();
    paint();
    xpPaint('quiet');
  });
  const row = h('div', { class: 'xp-pick' }, slot, range);
  row.paint = paint;
  paint();
  return row;
}

function xpFolder() {
  const label = h('span', { class: 'folder-name' });
  const pick = h('button', { type: 'button', class: 'pill ghost small folder-pick', html: icon('folder', 15) }, label);
  const clear = h('button', { type: 'button', class: 'round small', title: 'Ask each time', html: icon('close', 14) });
  const paint = (folder) => {
    label.textContent = folder ? folder.split(/[\\/]/).filter(Boolean).pop() : 'Ask each time';
    pick.title = folder || 'Choose a folder';
    clear.hidden = !folder;
  };
  pick.addEventListener('click', async () => {
    const [chosen] = (await chooseFiles({ folder: true, title: 'Where your PDFs go', purpose: 'export' })) || [];
    const folder = chosen && chosen.path;
    if (!folder) return;
    const answer = await api('/api/pdf_folder', { folder }).catch(() => null);
    if (answer) paint(answer.folder);
  });
  clear.addEventListener('click', async () => {
    const answer = await api('/api/pdf_folder', { folder: '' }).catch(() => null);
    if (answer) paint(answer.folder);
  });
  api('/api/export_target').then((where) => paint(where.folder || '')).catch(() => paint(''));
  return h('div', { class: 'field folder-field' }, pick, clear);
}

function xpSwitch(on, onChange, label) {
  const field = setSwitch(on, onChange, label);
  field.classList.add('xp-switch');
  return field;
}

function xpOptions() {
  const box = h('div', { class: 'xp-opts' });
  const prefs = XP.prefs;
  if (XP.kind === 'pdf') {
    const open = !/^(no|off|false)$/i.test(headerValue('embed-project'));
    box.append(xpOption('Pages', xpPages()), blockMore('xp-pdf', [xpOption('Save to', xpFolder()), xpOption('Editable in Manicule', xpSwitch(open, (on) => setHeader('embed-project', on ? 'yes' : 'no'), 'Editable in Manicule'))]));
  } else if (XP.kind === 'docx') {
    box.append(
      xpOption(
        'Comments',
        xpSwitch(prefs.comments !== false, (on) => {
          prefs.comments = on;
          xpRemember();
          xpPaint('quiet');
        }, 'Comments'),
      ),
    );
  } else if (XP.kind === 'map') {
    const map = prefs.map;
    const picked = typeof thinkPickedIds === 'function' ? thinkPickedIds().length : 0;
    if (!picked && map.area === 'picked') map.area = 'all';
    let bgBox = null;
    const paintBg = () => {
      const fresh = segmented(
        [
          { value: 'white', label: 'White' },
          { value: 'clear', label: 'None', disabled: map.format === 'pdf' },
        ],
        map.format === 'pdf' ? 'white' : map.bg,
        (value) => {
          map.bg = value;
          xpRemember();
          xpPaint('quiet');
        },
      );
      if (bgBox) bgBox.replaceWith(fresh);
      bgBox = fresh;
      return fresh;
    };
    const pick = (key) => (value) => {
      map[key] = value;
      xpRemember();
      if (key === 'format') paintBg();
      xpPaint('quiet');
      xpGoState();
    };
    box.append(
      xpOption(
        'Format',
        segmented(
          [
            { value: 'png', label: 'Image' },
            { value: 'pdf', label: 'PDF' },
            { value: 'svg', label: 'SVG' },
          ],
          map.format,
          pick('format'),
        ),
      ),
      xpOption(
        'Area',
        segmented(
          [
            { value: 'all', label: 'Whole board' },
            { value: 'picked', label: picked ? `Selection (${picked})` : 'Selection', disabled: !picked },
          ],
          map.area,
          pick('area'),
        ),
      ),
      blockMore('xp-map', [
        xpOption(
          'Size',
          segmented(
            [
              { value: 'fit', label: 'Fit' },
              { value: 'a4', label: 'A4' },
              { value: 'slide', label: 'Wide' },
            ],
            map.size,
            pick('size'),
          ),
        ),
        xpOption('Background', paintBg()),
      ]),
    );
  }
  return box;
}

function xpGoState() {
  const go = XP.node && XP.node.querySelector('.xp-go');
  if (!go) return;
  const kind = xpKind(XP.kind);
  const label = XP.kind === 'map' ? XP_BOARD[XP.prefs.map.format] : kind.go;
  const span = go.querySelector('span');
  if (span && span.textContent !== label) span.textContent = label;
  go.querySelector('.xp-go-icon').innerHTML = icon(XP.kind === 'eb' ? 'proofShield' : 'export', 16);
  go.disabled = XP.kind === 'pdf' && XP.prefs.pages === 'some' && xpPicked() === 'bad';
}

function xpPick(value, focus = false) {
  if (!XP.node || !XP_KINDS.some((kind) => kind.value === value)) return;
  const changed = XP.kind !== value;
  XP.kind = value;
  XP.node.querySelectorAll('.xp-kind').forEach((row) => {
    const on = row.dataset.kind === value;
    row.classList.toggle('on', on);
    row.setAttribute('aria-checked', String(on));
    row.tabIndex = on ? 0 : -1;
    if (on && focus) row.focus({ preventScroll: true });
  });
  const old = XP.node.querySelector('.xp-opts');
  const fresh = xpOptions();
  if (old) old.replaceWith(fresh);
  xpGoState();
  xpRemember();
  if (changed || !XP.node.querySelector('.xp-stage')) xpPaint();
}

async function xpGo() {
  if (!XP.node) return;
  const go = XP.node.querySelector('.xp-go');
  if (go && go.disabled) return;
  const kind = XP.kind;
  const prefs = XP.prefs;
  xpRemember();
  xpClose();
  if (kind === 'eb') return typeof openProof === 'function' ? openProof() : null;
  if (kind === 'map') {
    if (typeof thinkLoad === 'function' && (!THINK.board || THINK.path !== S.path)) await thinkLoad();
    if (!THINK.board) {
      toast('The idea board is empty', true);
      return null;
    }
    return thinkExportMap({ ...prefs.map });
  }
  if (kind === 'docx') return exportAs('docx', { comments: prefs.comments !== false });
  const picked = xpPicked();
  return exportAs('pdf', picked instanceof Set && picked.size < (S.pages || []).length ? { pages: prefs.range } : undefined);
}

function xpOpen(anchor, want = null) {
  if (XP.node) {
    if (!want || want === XP.kind) return xpClose();
    return xpPick(want, true);
  }
  if (!S.name || document.documentElement.classList.contains('home')) return;
  if (typeof closeMenu === 'function') closeMenu();
  anchor = anchor && anchor.isConnected ? anchor : $('#export');
  XP.prefs = xpPrefs();
  const thinking = typeof thinkOn === 'function' && thinkOn();
  XP.kind = want || (thinking ? 'map' : XP.prefs.kind) || 'pdf';
  if (!XP_KINDS.some((kind) => kind.value === XP.kind)) XP.kind = 'pdf';
  const kinds = h('div', { class: 'xp-kinds', role: 'radiogroup', 'aria-label': 'Format' });
  XP_KINDS.forEach((kind) => {
    const row = h('button', {
      type: 'button',
      class: 'list-row xp-kind',
      role: 'radio',
      'aria-label': `${kind.label}. ${kind.hint}`,
      'data-kind': kind.value,
      html: `<span class="xp-chip">${typeof fileArt === 'function' ? fileArt(kind.value === 'eb' ? 'manicule' : kind.value, 34) : icon(kind.icon, 18)}</span><span class="xp-name">${kind.label}</span><span class="xp-hint">${kind.hint}</span>`,
      onclick: () => xpPick(kind.value),
    });
    kinds.append(row);
  });
  kinds.addEventListener('keydown', (event) => {
    const keys = { ArrowDown: 1, ArrowRight: 1, ArrowUp: -1, ArrowLeft: -1 };
    if (!(event.key in keys)) return;
    event.preventDefault();
    const at = XP_KINDS.findIndex((kind) => kind.value === XP.kind);
    xpPick(XP_KINDS[(at + keys[event.key] + XP_KINDS.length) % XP_KINDS.length].value, true);
  });
  const go = h('button', { type: 'button', class: 'pill solid xp-go', html: '<i class="xp-go-icon"></i><span></span>' });
  go.addEventListener('click', xpGo);
  const node = h(
    'div',
    { class: 'menu xp-sheet', role: 'dialog', 'aria-label': 'Export' },
    h('div', { class: 'xp-view' }, h('div', { class: 'xp-meta', 'aria-live': 'polite' })),
    h('div', { class: 'xp-side' }, kinds, h('div', { class: 'xp-opts' }), h('div', { class: 'xp-foot' }, go)),
  );
  node.style.zIndex = String(typeof popLayer === 'function' ? popLayer(anchor) : 90);
  document.body.append(node);
  XP.node = node;
  XP.anchor = anchor;
  XP.last = 0;
  xpPick(XP.kind);
  xpPlace();
  anchor.classList.add('open');
  anchor.setAttribute('aria-expanded', 'true');
  if (typeof menuGrow === 'function') menuGrow(node, anchor, '.xp-kind, .xp-line, .xp-foot > button:not([hidden])');
  XP.pressed = false;
  XP.outside = (event) => {
    if (event.type.startsWith('pointer')) XP.pressed = true;
    else if (!XP.pressed) return;
    if (!XP.node || node.contains(event.target) || anchor.contains(event.target)) return;
    if (event.target.closest && event.target.closest('.menu:not(.xp-sheet), .toast, .learn-card, .fp-back')) return;
    xpClose();
  };
  XP.keys = (event) => {
    if (!XP.node || document.querySelector('.fp-back:not(.leaving)')) return;
    if (event.key === 'Escape') {
      event.preventDefault();
      event.stopImmediatePropagation();
      xpClose();
      anchor.focus({ preventScroll: true });
    } else if (event.key === 'Enter' && !event.shiftKey && !event.altKey && ([document.body, anchor].includes(document.activeElement) || (node.contains(document.activeElement) && document.activeElement.matches('.xp-kind, .xp-range, .xp-go')))) {
      event.preventDefault();
      event.stopImmediatePropagation();
      xpGo();
    }
  };
  document.addEventListener('pointerdown', XP.outside, true);
  document.addEventListener('click', XP.outside, true);
  document.addEventListener('keydown', XP.keys, true);
  requestAnimationFrame(() => {
    const row = node.querySelector('.xp-kind.on');
    if (row) row.focus({ preventScroll: true });
  });
}

function xpPlace() {
  const node = XP.node;
  const anchor = XP.anchor;
  if (!node || !anchor) return;
  const k = typeof UI !== 'undefined' && UI.size ? UI.size : 1;
  const width = node.offsetWidth * k;
  const height = node.offsetHeight * k;
  let left = (window.innerWidth - width) / 2;
  let top = Math.max(12, (window.innerHeight - height) / 2);
  if (anchor.getClientRects().length) {
    const rect = anchor.getBoundingClientRect();
    const room = window.innerHeight - rect.bottom - 12;
    left = Math.max(12, Math.min(rect.right - width, window.innerWidth - width - 12));
    top = height > room && rect.top > room ? Math.max(12, rect.top - 8 - height) : rect.bottom + 8;
  }
  node.style.left = `${left / k}px`;
  node.style.top = `${top / k}px`;
}

window.addEventListener('resize', () => {
  if (XP.node) xpPlace();
});

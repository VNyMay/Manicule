const PROOF = { root: null, data: null, busy: false, seq: 0, watch: null };

Object.assign(ICON_SET, {
  proofShield: '<path d="M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6z"/><path d="M9 12l2 2 4-4"/>',
  proofPen: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
  proofKeyboard: '<rect x="2.5" y="6" width="19" height="12" rx="2.5"/><path d="M6.5 10h.01M10.5 10h.01M14.5 10h.01M17.5 10h.01M6.5 14h.01M17.5 14h.01M9.5 14h5"/>',
});

function proofDuration(minutes) {
  const total = Math.round(Number(minutes) || 0);
  if (total < 1) return '<1 min';
  if (total < 60) return `${total} min`;
  return `${Math.floor(total / 60)}h ${String(total % 60).padStart(2, '0')}m`;
}

function proofTime(t) {
  return new Date(t).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
}

function proofDay(t) {
  const day = new Date(t);
  const today = new Date();
  const ago = Math.round((new Date(today.getFullYear(), today.getMonth(), today.getDate()) - new Date(day.getFullYear(), day.getMonth(), day.getDate())) / 86400000);
  if (ago === 0) return 'Today';
  if (ago === 1) return 'Yesterday';
  return day.toLocaleDateString([], { month: 'short', day: 'numeric', ...(day.getFullYear() !== today.getFullYear() ? { year: 'numeric' } : {}) });
}

function proofShort(t) {
  return new Date(t).toLocaleDateString([], { month: 'short', day: 'numeric' });
}

function proofCount(value, one, many = `${one}s`) {
  const number = Number(value) || 0;
  return `${number.toLocaleString()} ${number === 1 ? one : many}`;
}

function proofSealed(data) {
  return [...(data.milestones || [])].reverse().find((item) => item.detail && typeof item.detail === 'object' && item.detail.sealed);
}

function proofStem() {
  return String(S.path || S.name || 'Document').split(/[\\/]/).pop().replace(/\.txt$/i, '');
}

function proofSources() {
  const known = new Set(Object.keys(S.sources || {}));
  const used = new Set();
  Object.keys(S.cites || {}).forEach((cite) =>
    (cite.match(/@[\w:.\-/]+/g) || []).forEach((key) => {
      if (known.has(key.slice(1))) used.add(key.slice(1));
    }),
  );
  return used.size;
}

function proofStat(name, label, value, extra, quiet = false) {
  return h('div', { class: `pf-card pf-stat${quiet ? ' quiet' : ''}` }, h('small', { html: `${icon(name, 14)}<span>${label}</span>` }), h('b', { text: value }), extra);
}

function proofStats(data) {
  const sessions = data.sessions || [];
  const days = new Set(sessions.map((item) => new Date(item.start).toDateString())).size;
  const longest = sessions.reduce((most, item) => Math.max(most, item.minutes), 0);
  const total = (data.typed || 0) + (data.pasted || 0);
  const share = total ? Math.round((data.typed / total) * 100) : 0;
  const pastes = data.pastes || 0;
  const pasteNote = !pastes ? 'nothing pasted' : data.cited >= pastes ? `${proofCount(pastes, 'paste')}, ${pastes === 1 ? 'cited' : 'all cited'}` : `${data.cited} of ${proofCount(pastes, 'paste')} cited`;
  const first = sessions.length ? proofDay(sessions[0].start) : '';
  const when = days > 1 ? `over ${days} days` : /^(Today|Yesterday)$/.test(first) ? first.toLowerCase() : first || 'not started';
  const bar = total ? h('div', { class: `pf-meter${share === 100 || !share ? ' whole' : ''}` }, h('i', { style: `width:${share}%` })) : null;
  return h(
    'div',
    { class: 'pf-stats' },
    proofStat('clock', 'Time writing', proofDuration(data.minutes), h('em', { text: when })),
    proofStat('proofPen', 'Sessions', String(sessions.length), h('em', { text: sessions.length ? `longest ${proofDuration(longest)}` : 'none yet' })),
    proofStat('bibliography', 'Sources cited', String(proofSources()), h('em', { text: pasteNote })),
    total ? proofStat('proofKeyboard', 'Typed by you', `${share}%`, bar) : proofStat('proofKeyboard', 'Typed by you', 'Nothing yet', null, true),
  );
}

function proofAxis(data, points) {
  const starts = (data.sessions || []).map((item) => item.start);
  const sessions = starts.map((start, index) => {
    const next = index + 1 < starts.length ? starts[index + 1] : Infinity;
    const end = points.reduce((most, point) => (point[0] >= start && point[0] < next ? Math.max(most, point[0]) : most), start);
    return { start, end };
  });
  const spans = sessions.reduce((sum, item) => sum + (item.end - item.start), 0);
  const floor = Math.max(spans * 0.02, 1000);
  const gap = sessions.length > 1 ? Math.max(spans * 0.05, 1000) : 0;
  let at = 0;
  const parts = sessions.map((item, index) => {
    const width = Math.max(item.end - item.start, floor);
    const part = { ...item, from: at + (index ? gap : 0), width };
    at = part.from + width;
    return part;
  });
  const place = (t) => {
    let hit = parts[0];
    parts.forEach((part) => {
      if (t >= part.start) hit = part;
    });
    if (!hit) return 0;
    const span = Math.max(1, hit.end - hit.start);
    return (hit.from + Math.min(1, Math.max(0, (t - hit.start) / span)) * hit.width) / Math.max(1, at);
  };
  return { parts, place };
}

function proofNice(most) {
  if (most <= 10) return 10;
  const power = 10 ** Math.floor(Math.log10(most));
  const step = [1, 2, 2.5, 5, 10].find((k) => k * power >= most);
  return step * power;
}

function proofChart(data, width) {
  const points = (data.points || []).filter((point) => Array.isArray(point));
  const W = Math.max(320, Math.round(width));
  const H = 250;
  const left = 46;
  const right = 18;
  const top = 28;
  const bottom = 34;
  const plotW = W - left - right;
  const plotH = H - top - bottom;
  const peak = proofNice(Math.max(10, ...points.map((point) => point[1])));
  const { parts, place } = proofAxis(data, points);
  const lone = parts.length === 1 && points.length <= 1;
  const x = (t) => (lone ? left + plotW / 2 : left + place(t) * plotW);
  const y = (words) => top + plotH - (Math.max(0, words) / peak) * plotH;
  const svg = [`<svg class="pf-plot" viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg">`];
  svg.push('<defs><linearGradient id="pfFill" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="rgb(var(--accent-rgb))" stop-opacity=".2"/><stop offset="1" stop-color="rgb(var(--accent-rgb))" stop-opacity="0"/></linearGradient></defs>');
  [0, 0.5, 1].forEach((k) => {
    const level = y(peak * k);
    svg.push(`<path class="pf-grid" d="M${left} ${level} H${W - right}"/>`);
    svg.push(`<text class="pf-tick" x="${left - 10}" y="${level + 4}" text-anchor="end">${Math.round(peak * k).toLocaleString()}</text>`);
  });
  if (points.length) {
    const line = points.map((point, index) => `${index ? 'L' : 'M'}${x(point[0]).toFixed(1)} ${y(point[1]).toFixed(1)}`).join(' ');
    const lastX = x(points[points.length - 1][0]).toFixed(1);
    const firstX = x(points[0][0]).toFixed(1);
    svg.push(`<path class="pf-area" d="${line} L${lastX} ${y(0)} L${firstX} ${y(0)} Z" fill="url(#pfFill)"/>`);
    svg.push(`<path class="pf-line" d="${line}"/>`);
    if (points.length === 1) svg.push(`<circle class="pf-dot" cx="${firstX}" cy="${y(points[0][1]).toFixed(1)}" r="4" style="--at:0.5"/>`);
  }
  (data.marks || []).forEach((mark) => {
    svg.push(`<rect class="pf-paste${mark.cited ? ' cited' : ''}" x="${(x(mark.t) - 5).toFixed(1)}" y="${(y(mark.words) - 4).toFixed(1)}" width="10" height="8" rx="2" style="--at:${((x(mark.t) - left) / plotW).toFixed(2)}"/>`);
  });
  const labels = [];
  (data.milestones || []).forEach((item) => {
    const sealed = item.detail && typeof item.detail === 'object' && item.detail.sealed;
    const name = sealed ? 'Shared' : typeof item.detail === 'string' ? item.detail : '';
    const cx = x(item.t);
    const cy = y(item.words);
    svg.push(`<circle class="pf-mile" cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="5" style="--at:${((cx - left) / plotW).toFixed(2)}"/>`);
    if (name && !labels.some((spot) => Math.abs(spot[0] - cx) < 90 && Math.abs(spot[1] - cy) < 18)) {
      labels.push([cx, cy]);
      const anchor = cx < left + 50 ? 'start' : cx > W - right - 50 ? 'end' : 'middle';
      svg.push(`<text class="pf-label" x="${cx.toFixed(1)}" y="${(cy - 12).toFixed(1)}" text-anchor="${anchor}" style="--at:${((cx - left) / plotW).toFixed(2)}">${escapeProof(name.slice(0, 32))}</text>`);
    }
  });
  if (parts.length) {
    const sameDay = new Set(parts.map((part) => new Date(part.start).toDateString())).size === 1;
    const first = parts[0];
    const last = parts[parts.length - 1];
    const ticks = lone
      ? [[first.start, proofTime(first.start), 'middle']]
      : sameDay
      ? [[first.start, proofTime(first.start), 'start'], [last.end, proofTime(last.end), 'end']]
      : [[first.start, proofShort(first.start), 'start'], ...(parts.length > 2 ? [[parts[Math.floor(parts.length / 2)].start, proofShort(parts[Math.floor(parts.length / 2)].start), 'middle']] : []), [last.start, proofShort(last.start), 'end']];
    ticks.filter((tick, index) => !index || tick[1] !== ticks[index - 1][1]).forEach(([t, text, anchor]) => svg.push(`<text class="pf-tick" x="${(anchor === 'end' ? W - right : x(t)).toFixed(1)}" y="${H - 10}" text-anchor="${anchor}">${text}</text>`));
  }
  svg.push(`<path class="pf-cross" d="M0 ${top} V${top + plotH}" visibility="hidden"/><circle class="pf-hover" r="4.5" visibility="hidden"/>`);
  svg.push('</svg>');
  return { html: svg.join(''), points: points.map((point) => ({ t: point[0], words: point[1], x: x(point[0]), y: y(point[1]) })), W };
}

function escapeProof(text) {
  return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
}

function proofDrawChart() {
  const box = PROOF.root && PROOF.root.querySelector('.pf-plotbox');
  if (!box || !PROOF.data) return;
  const drawn = proofChart(PROOF.data, box.clientWidth || 800);
  box.innerHTML = drawn.html;
  const tip = h('div', { class: 'pf-tip', hidden: true });
  box.append(tip);
  const svg = box.querySelector('svg');
  const line = svg.querySelector('.pf-line');
  if (line) line.style.setProperty('--len', Math.ceil(line.getTotalLength()));
  const cross = svg.querySelector('.pf-cross');
  const dot = svg.querySelector('.pf-hover');
  const hide = () => {
    tip.hidden = true;
    cross.setAttribute('visibility', 'hidden');
    dot.setAttribute('visibility', 'hidden');
  };
  svg.addEventListener('mouseleave', hide);
  svg.addEventListener('mousemove', (event) => {
    if (!drawn.points.length) return;
    const rect = svg.getBoundingClientRect();
    const at = ((event.clientX - rect.left) / rect.width) * drawn.W;
    const near = drawn.points.reduce((best, point) => (Math.abs(point.x - at) < Math.abs(best.x - at) ? point : best), drawn.points[0]);
    cross.setAttribute('transform', `translate(${near.x} 0)`);
    cross.setAttribute('visibility', 'visible');
    dot.setAttribute('cx', near.x);
    dot.setAttribute('cy', near.y);
    dot.setAttribute('visibility', 'visible');
    tip.replaceChildren(h('b', { text: proofCount(near.words, 'word') }), h('span', { text: `${proofDay(near.t)}, ${proofTime(near.t)}` }));
    tip.hidden = false;
    const k = rect.width / drawn.W;
    const left = near.x * k;
    tip.style.left = `${Math.min(Math.max(left, 60), rect.width - 60)}px`;
    tip.style.top = `${near.y * k - 12}px`;
  });
}

function proofSessions(data) {
  const sessions = data.sessions || [];
  const rows = sessions
    .map((item, index) => ({ ...item, index }))
    .reverse()
    .map((item) => {
      const end = item.start + item.minutes * 60000 + 1;
      const inside = (t) => t >= item.start && t <= end;
      const marks = (data.marks || []).filter((mark) => inside(mark.t));
      const chips = [];
      (data.milestones || []).filter((mile) => inside(mile.t)).forEach((mile) => {
        if (typeof mile.detail === 'string' && mile.detail) chips.push(h('span', { class: 'pf-chip', text: mile.detail.slice(0, 40) }));
        else if (mile.detail && mile.detail.sealed && !chips.some((chip) => chip.dataset.kind === 'shared')) chips.push(h('span', { class: 'pf-chip', 'data-kind': 'shared', text: 'Shared' }));
      });
      if (marks.length) {
        const cited = marks.filter((mark) => mark.cited).length;
        const text = `${proofCount(marks.length, 'paste')}, ${cited === marks.length ? 'cited' : cited ? `${cited} cited` : 'not cited'}`;
        chips.push(h('span', { class: `pf-chip ${cited === marks.length ? 'cited' : 'loose'}`, text }));
      }
      const change = item.words;
      return h(
        'div',
        { class: 'pf-row' },
        h('b', { text: `${proofDay(item.start)}, ${proofTime(item.start)}` }),
        h('span', { text: proofDuration(item.minutes) }),
        h('span', { class: change > 0 ? 'pf-up' : change < 0 ? 'pf-down' : 'pf-flat', text: `${change > 0 ? '+' : change < 0 ? '−' : ''}${proofCount(Math.abs(change), 'word')}` }),
        h('span', { class: 'pf-chips' }, ...chips),
      );
    });
  return h('div', { class: 'pf-card pf-sessions' }, ...(rows.length ? rows : [h('div', { class: 'pf-none', text: 'No sessions yet' })]));
}

function proofFileIcon() {
  return h('div', { class: 'pf-fi', html: '<i class="pg"></i><i class="ln" style="top:12px"></i><i class="ln" style="top:20px;right:22px"></i><i class="ln" style="top:28px"></i><span class="tab">.manicule</span>' });
}

function proofShare(data) {
  const sealed = proofSealed(data);
  const name = `${proofStem()}.manicule`;
  const words = Number.isFinite(S.words) && S.words !== null ? S.words : histWordsOf(S.source || '');
  const sources = Object.keys(S.sources || {}).length;
  const item = (glyph, text) => h('div', { class: 'pf-in' }, h('span', { class: 'pf-ck', html: icon(glyph, 13) }), h('span', { text }));
  const button = h('button', { type: 'button', class: 'pf-big', html: `${icon('upload', 17)}<span>Share for review</span>`, onclick: proofShareNow });
  const code = sealed
    ? h('div', { class: 'pf-code' }, h('span', { class: 'pf-seal', html: icon('proofShield', 22) }), h('div', {}, h('b', { text: sealed.code }), h('small', { text: `Check code · sealed ${proofShort(sealed.t)}` })))
    : null;
  return h(
    'aside',
    { class: 'pf-share' },
    h('div', { class: 'pf-head' }, h('h3', { text: 'Share it' }), h('button', { type: 'button', class: 'round pf-close', title: 'Close (Esc)', html: icon('close', 16), onclick: proofLeave })),
    h('div', { class: 'pf-file' }, proofFileIcon(), h('div', { class: 'pf-name' }, h('b', { text: name, title: name }), h('small', { text: sealed ? `Sealed ${proofShort(sealed.t)}, ${proofTime(sealed.t)}` : 'One file, not shared yet' }))),
    h(
      'div',
      { class: 'pf-inside' },
      item('proofPen', `Draft, ${proofCount(words, 'word')}`),
      item('bibliography', sources ? `${proofCount(sources, 'source')}, linked` : 'No sources yet'),
      item('proofShield', `Writing record, ${proofCount(data.events, 'event')}`),
    ),
    button,
    code,
  );
}

function proofFew(data) {
  const points = (data.points || []).filter((point) => Array.isArray(point));
  if (points.length >= 2) return null;
  const words = points.length ? Math.max(0, Math.round(points[points.length - 1][1])) : 0;
  return h('div', { class: 'pf-few' }, h('b', { text: words.toLocaleString() }), h('span', { text: 'words so far' }));
}

function proofPaint() {
  if (!PROOF.root || !PROOF.data) return;
  pbDrop();
  PROOF.root.classList.remove('pb-on');
  const data = PROOF.data;
  const chartCard = h(
    'div',
    { class: 'pf-card pf-chart' },
    h(
      'div',
      { class: 'pf-ch' },
      h('b', { text: 'How it grew' }),
      h(
        'div',
        { class: 'pf-ch-side' },
        h(
          'div',
          { class: 'pf-legend' },
          h('span', {}, h('i', { class: 'words' }), 'Words'),
          (data.marks || []).some((mark) => mark.cited) ? h('span', {}, h('i', { class: 'cited' }), 'Pasted, cited') : null,
          (data.marks || []).some((mark) => !mark.cited) ? h('span', {}, h('i', { class: 'loose' }), 'Pasted') : null,
          (data.milestones || []).length ? h('span', {}, h('i', { class: 'mile' }), 'Milestone') : null,
        ),
        (data.points || []).length > 1 ? h('button', { type: 'button', class: 'pill pb-go', title: 'Watch it being written', html: `${icon('pbPlay', 14)}<span>Playback</span>`, onclick: () => pbOpen() }) : null,
      ),
    ),
    proofFew(data) || h('div', { class: 'pf-plotbox' }),
  );
  const main = h('main', { class: 'pf-main' }, proofStats(data), chartCard, proofSessions(data));
  PROOF.root.replaceChildren(main, proofShare(data));
  main.querySelectorAll('.pf-card').forEach((card, index) => card.style.setProperty('--i', index));
  PROOF.root.querySelectorAll('.pf-in').forEach((row, index) => row.style.setProperty('--i', index));
  if (PROOF.root.classList.contains('pf-enter')) proofCountUp();
  if (!data.ok) PROOF.root.querySelector('.pf-stats').before(h('div', { class: 'pf-broken', html: `${icon('warn', 16)}<span>Record broken at line ${data.bad}</span>` }));
  proofDrawChart();
}

async function proofLoad() {
  const seq = ++PROOF.seq;
  if (typeof proofFlush === 'function') await proofFlush();
  const data = await api('/api/record').catch(() => null);
  if (seq !== PROOF.seq || !data) return false;
  PROOF.data = data;
  return true;
}

function proofKeys(event) {
  if (!PROOF.root) return;
  if (typeof CMD !== 'undefined' && CMD.open) return;
  if (pbKeys(event) || event.key !== 'Escape') return;
  event.preventDefault();
  event.stopPropagation();
  proofLeave();
}

function proofLeave() {
  if (typeof modeSet === 'function' && S.name && !document.documentElement.classList.contains('home')) modeSet('write');
  else closeProof();
}

function proofCountUp() {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  PROOF.root.querySelectorAll('.pf-stat:not(.quiet) b').forEach((b, index) => {
    const found = /^(\d+)(.*)$/.exec(b.textContent);
    if (!found || found[1] === '0') return;
    b.dataset.tail = found[2];
    b.style.setProperty('--to', found[1]);
    b.style.setProperty('--delay', `${120 + index * 45}ms`);
    b.classList.add('pf-counting');
    b.addEventListener('animationend', () => b.classList.remove('pf-counting'), { once: true });
  });
}

async function openProof(loaded = false) {
  if (!S.name || document.documentElement.classList.contains('home')) return;
  if (typeof closeHistory === 'function') closeHistory();
  if (S.settingsOpen && typeof closeSettings === 'function') closeSettings();
  if (typeof closeEditor === 'function' && S.edit) closeEditor(true);
  if (typeof closeMenu === 'function') closeMenu();
  if (typeof FLOW !== 'undefined' && FLOW.editor) FLOW.editor.commands.blur();
  if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
  if (!loaded && !(await proofLoad())) return;
  if (!PROOF.root) {
    PROOF.root = h('div', { id: 'proof', class: 'pf-enter' });
    clearTimeout(PROOF.enterTimer);
    PROOF.enterTimer = setTimeout(() => PROOF.root && PROOF.root.classList.remove('pf-enter'), 1800);
    document.body.append(PROOF.root);
    document.addEventListener('keydown', proofKeys, true);
    PROOF.watch = new ResizeObserver(() => requestAnimationFrame(proofDrawChart));
    PROOF.watch.observe(PROOF.root);
  }
  document.documentElement.classList.add('proof-open');
  proofPaint();
}

function closeProof() {
  PROOF.seq += 1;
  if (!PROOF.root) return;
  pbDrop();
  if (PROOF.watch) PROOF.watch.disconnect();
  PROOF.watch = null;
  PROOF.root.remove();
  PROOF.root = null;
  document.documentElement.classList.remove('proof-open');
  document.removeEventListener('keydown', proofKeys, true);
}

async function proofShareNow() {
  if (PROOF.busy || !S.path) return;
  PROOF.busy = true;
  const button = PROOF.root && PROOF.root.querySelector('.pf-big');
  if (button) button.classList.add('busy');
  try {
    if (typeof saveNow === 'function') await saveNow();
    if (typeof proofFlush === 'function') await proofFlush();
    const answer = await api('/api/eb_export', { path: S.path });
    if (!answer || answer.error || !answer.path) {
      toast(String((answer && answer.error) || 'Could not share').replace(/^\w+: /, ''), true);
      return;
    }
    PROOF.last = answer;
    await api('/api/reveal', { path: answer.path });
    if (await proofLoad()) proofPaint();
  } finally {
    PROOF.busy = false;
    const now = PROOF.root && PROOF.root.querySelector('.pf-big');
    if (now) now.classList.remove('busy');
  }
}

const PROOF = { root: null, data: null, busy: false, seq: 0, watch: null, where: '', folder: '', hold: '' };
const PROOF_MINUS = String.fromCharCode(8722);
const PROOF_LOW = 224;
const PROOF_HIGH = 440;
const PROOF_GAP = 600000;
const PROOF_KINDS = [
  { key: 'typed', name: 'Typed' },
  { key: 'cited', name: 'Pasted and cited' },
  { key: 'loose', name: 'Pasted' },
  { key: 'ai', name: 'AI draft' },
  { key: 'outside', name: 'Outside Manicule' },
];

Object.assign(ICON_SET, {
  proofShield: '<path d="M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6z"/><path d="M9 12l2 2 4-4"/>',
  proofPen: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
  proofKeyboard: '<rect x="2.5" y="6" width="19" height="12" rx="2.5"/><path d="M6.5 10h.01M10.5 10h.01M14.5 10h.01M17.5 10h.01M6.5 14h.01M17.5 14h.01M9.5 14h5"/>',
  proofBroken: '<path d="M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6z"/><path d="M12 8v5M12 16h.01"/>',
});

function proofDuration(minutes) {
  const total = Math.round(Number(minutes) || 0);
  if (total < 1) return '<1 min';
  if (total < 60) return `${total} min`;
  return `${Math.floor(total / 60)}h ${String(total % 60).padStart(2, '0')}m`;
}

function proofTime(t) {
  return dateText(new Date(t), { hour: 'numeric', minute: '2-digit' });
}

function proofDay(t) {
  const day = new Date(t);
  const today = new Date();
  const ago = Math.round((new Date(today.getFullYear(), today.getMonth(), today.getDate()) - new Date(day.getFullYear(), day.getMonth(), day.getDate())) / 86400000);
  if (ago === 0) return 'Today';
  if (ago === 1) return 'Yesterday';
  return dateText(day, { month: 'short', day: 'numeric', ...(day.getFullYear() !== today.getFullYear() ? { year: 'numeric' } : {}) });
}

function proofShort(t) {
  return dateText(new Date(t), { month: 'short', day: 'numeric' });
}

function proofCount(value, one, many = `${one}s`) {
  const number = Number(value) || 0;
  return `${number.toLocaleString()} ${number === 1 ? one : many}`;
}

function proofSealed(data) {
  return [...(data.milestones || [])].reverse().find((item) => item.detail && typeof item.detail === 'object' && item.detail.sealed);
}

function proofStem() {
  const file = String(S.path || S.name || 'Document').split(/[\\/]/).pop().replace(/\.txt$/i, '');
  const title = typeof headerValue === 'function' ? headerValue('title') : '';
  const plain = typeof inlinePlain === 'function' ? inlinePlain(title) : title;
  const clean = String(plain || '').replace(/[\\/:*?"<>|]+/g, '').replace(/\s+/g, ' ').trim().replace(/[. ]+$/, '').slice(0, 80).trim();
  return clean && !/^untitled document( \d+)?$/i.test(clean) ? clean : file;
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

function proofFact(value, label) {
  return h('span', { class: 'pf-fact' }, h('b', { text: value }), h('small', { text: ` ${label}` }));
}

function proofUnit(value, one, many = `${one}s`) {
  return Number(value) === 1 ? one : many;
}

function proofAiWords(data) {
  const first = (data.marks || []).find((mark) => mark.ai);
  const words = first ? Number(first.words) || 0 : 0;
  return `${words.toLocaleString()} ${proofUnit(words, 'word')}`;
}

function proofMix(data) {
  const cited = (data.marks || []).reduce((sum, mark) => sum + (mark.cited && !mark.ai ? Number(mark.chars) || 0 : 0), 0);
  const chars = { typed: data.typed || 0, cited, loose: Math.max(0, (data.pasted || 0) - cited), ai: data.ai_chars || 0, outside: data.outside || 0 };
  const total = Object.values(chars).reduce((sum, value) => sum + value, 0);
  if (total < 5) return [];
  const parts = PROOF_KINDS.filter((kind) => chars[kind.key] > 0).map((kind) => {
    const share = (chars[kind.key] / total) * 100;
    return { ...kind, name: kind.key === 'ai' && data.ai_kind === 'outline' ? 'AI outline' : kind.name, chars: chars[kind.key], share, whole: Math.floor(share) };
  });
  const left = 100 - parts.reduce((sum, part) => sum + part.whole, 0);
  [...parts]
    .sort((a, b) => b.share - b.whole - (a.share - a.whole))
    .slice(0, left)
    .forEach((part) => {
      part.whole += 1;
    });
  return parts.map((part) => ({ ...part, text: part.whole === 0 ? '<1%' : `${parts.length > 1 ? Math.min(99, part.whole) : part.whole}%` }));
}

function proofLight(kind) {
  const sheet = PROOF.root && PROOF.root.querySelector('.pf-sheet');
  if (!sheet) return;
  const lit = kind || PROOF.hold;
  if (lit) sheet.dataset.lit = lit;
  else delete sheet.dataset.lit;
}

function proofHold(kind) {
  PROOF.hold = PROOF.hold === kind ? '' : kind;
  PROOF.root.querySelectorAll('.pf-mix-name').forEach((name) => name.setAttribute('aria-pressed', String(name.dataset.kind === PROOF.hold)));
  proofLight('');
}

function proofMixRow(data) {
  const parts = proofMix(data);
  if (!parts.length) return null;
  const light = (part) => ({ 'data-kind': part.key, onmouseenter: () => proofLight(part.key), onmouseleave: () => proofLight(''), onclick: () => proofHold(part.key) });
  return h(
    'section',
    { class: 'pf-mix' },
    h('h3', { text: 'New text' }),
    h('div', { class: 'pf-mix-bar', 'aria-hidden': 'true' }, ...parts.map((part, index) => h('i', { class: part.key, style: `flex-grow:${part.chars};--i:${index}`, ...light(part) }))),
    h(
      'div',
      { class: 'pf-mix-names' },
      ...parts.map((part) => h('button', { type: 'button', class: `pf-mix-name ${part.key}`, 'aria-pressed': 'false', ...light(part) }, h('i'), h('span', { text: part.name }), h('b', { text: part.text }))),
    ),
  );
}

function proofLedger(data) {
  const sessions = data.sessions || [];
  const cited = proofSources();
  const days = new Set(sessions.flatMap((item) => [item.start, item.start + Math.max(0, item.minutes - 0.1) * 60000]).map((t) => new Date(t).toDateString())).size;
  return h(
    'div',
    { class: 'pf-ledger' },
    proofFact(sessions.length ? proofDuration(data.minutes) : '0 min', days > 1 ? `writing over ${days} days` : 'writing'),
    proofFact(String(sessions.length), proofUnit(sessions.length, 'session')),
    proofFact(String(cited), `${proofUnit(cited, 'source')} cited`),
  );
}

function proofRest(data) {
  if (!(data.sessions || []).length) return null;
  const pastes = data.pastes || 0;
  const said = [
    pastes ? `${proofCount(pastes, 'paste')}, ${data.cited >= pastes ? (pastes === 1 ? 'cited' : 'all cited') : data.cited ? `${data.cited} cited` : 'not cited'}` : '',
    data.ai ? `Started from an AI ${data.ai_kind === 'outline' ? 'outline' : 'draft'}, ${proofAiWords(data)}` : '',
    data.earlier ? `${proofCount(data.earlier, 'word')} already there` : '',
    data.changed ? `${proofCount(data.changed, 'word')} added outside Manicule` : '',
  ].filter(Boolean);
  return said.length ? h('p', { class: 'pf-rest' }, ...said.map((text) => h('span', { text }))) : null;
}

function proofAxis(data, points) {
  const known = data.sessions || [];
  const starts = data.spans && data.spans.length ? data.spans : known.map((item) => item.start);
  const sessions = starts.map((start, index) => {
    const next = index + 1 < starts.length ? starts[index + 1] : Infinity;
    const session = known.findIndex((item) => item.start === start);
    if (session < 0) return { start, end: start, session };
    const busy = start + known[session].minutes * 60000;
    const end = points.reduce((most, [t]) => (t > most && t < next && t - most <= PROOF_GAP ? t : most), busy);
    return { start, end, session };
  });
  const spans = sessions.reduce((sum, item) => sum + (item.end - item.start), 0);
  const floor = Math.max(spans * 0.02, 1000);
  const gap = sessions.length > 1 ? Math.max(spans * 0.05, 1000) : 0;
  let at = 0;
  const parts = sessions.map((item, index) => {
    const width = item.session < 0 ? 0 : Math.max(item.end - item.start, floor);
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

function proofStep(value) {
  const power = 10 ** Math.floor(Math.log10(value));
  return [1, 2, 5, 10].find((k) => k * power >= value) * power;
}

function proofChart(data, width, height = PROOF_LOW) {
  const fresh = !(data.sessions || []).length;
  const all = fresh ? [[data.started || 0, Number(data.started ? data.words : S.words) || 0]] : (data.points || []).filter((point) => Array.isArray(point));
  const { parts, place } = proofAxis(fresh ? {} : data, all);
  const home = (t) => parts.find((part) => t >= part.start && t <= part.end);
  const points = fresh ? all : all.filter((point) => home(point[0]));
  const W = Math.max(320, Math.round(width));
  const H = Math.round(height);
  const right = 8;
  const top = 24;
  const bottom = 32;
  const plotH = H - top - bottom;
  const most = Math.max(10, ...points.map((point) => point[1]));
  const least = points.length ? Math.min(...points.map((point) => point[1])) : 0;
  let floor = 0;
  let peak = proofNice(most);
  if (points.length > 1 && least > most * 0.4) {
    let step = proofStep(Math.max(5, (most - least) / 2));
    floor = Math.floor(least / step) * step;
    while (floor + 2 * step < most) {
      step = proofStep(step + step / 2);
      floor = Math.floor(least / step) * step;
    }
    peak = floor + 2 * step;
  }
  const steps = H > 320 && (peak - floor) % 4 === 0 ? [0, 0.25, 0.5, 0.75, 1] : [0, 0.5, 1];
  const left = 12 + Math.max(...steps.map((k) => Math.round(floor + (peak - floor) * k).toLocaleString().length)) * 6.8;
  const plotW = W - left - right;
  const lone = points.length === 1;
  const x = (t) => (lone ? left + 7 : left + place(t) * plotW);
  const y = (words) => top + plotH - (Math.max(0, words - floor) / Math.max(1, peak - floor)) * plotH;
  const last = points.length ? points[points.length - 1][1] : 0;
  const at = (cx) => ((cx - left) / plotW).toFixed(2);
  const labels = [];
  const free = (cx, cy) => !labels.some((spot) => Math.abs(spot[0] - cx) < 90 && Math.abs(spot[1] - cy) < 18);
  const said = escapeProof(`Words over time, now ${proofCount(last, 'word')}`);
  const svg = [`<svg class="pf-plot" viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="${said}">`];
  parts.forEach((part) => {
    const from = x(part.start);
    const to = Math.max(from + 4, x(part.end));
    svg.push(`<rect class="pf-band" data-i="${part.session}" x="${(from - 3).toFixed(1)}" y="${top - 6}" width="${(to - from + 6).toFixed(1)}" height="${plotH + 6}" rx="6"/>`);
  });
  steps.forEach((k) => {
    const value = floor + (peak - floor) * k;
    const level = y(value);
    svg.push(`<path class="pf-grid" d="M${left} ${level} H${W - right}"/>`);
    svg.push(`<text class="pf-tick" x="${left - 12}" y="${level + 4}" text-anchor="end">${Math.round(value).toLocaleString()}</text>`);
  });
  if (lone) {
    const [when, words] = points[0];
    const clock = when ? `${new Date(when).toDateString() === new Date().toDateString() ? '' : `${proofDay(when)}, `}${proofTime(when)}` : '';
    const cy = y(words);
    labels.push([x(when) + 60, cy + 4]);
    svg.push(`<path class="pf-stem" d="M${x(when)} ${cy.toFixed(1)} V${y(floor)}"/>`);
    svg.push(`<circle class="pf-dot" cx="${x(when)}" cy="${cy.toFixed(1)}" r="5" style="--at:0"/>`);
    svg.push(`<text class="pf-label" x="${x(when) + 14}" y="${(cy + 4).toFixed(1)}" style="--at:0">${escapeProof([proofCount(words, 'word'), clock].filter(Boolean).join(', '))}</text>`);
  } else if (points.length) {
    const line = points.map((point, index) => `${index ? 'L' : 'M'}${x(point[0]).toFixed(1)} ${y(point[1]).toFixed(1)}`).join(' ');
    const lastX = x(points[points.length - 1][0]).toFixed(1);
    const firstX = x(points[0][0]).toFixed(1);
    if (!floor) svg.push(`<path class="pf-area" d="${line} L${lastX} ${y(0)} L${firstX} ${y(0)} Z"/>`);
    svg.push(`<path class="pf-line" d="${line}"/>`);
    const cx = Number(lastX);
    const cy = y(last);
    const under = points.some((point) => cx - x(point[0]) < 80 && y(point[1]) < cy - 6) && cy + 26 < top + plotH;
    const ly = under ? cy + 22 : cy - 12;
    labels.push([cx - 30, ly]);
    svg.push(`<circle class="pf-dot" cx="${lastX}" cy="${cy.toFixed(1)}" r="4" style="--at:1"/>`);
    svg.push(`<text class="pf-label" x="${lastX}" y="${ly.toFixed(1)}" text-anchor="end" style="--at:1">${escapeProof(proofCount(last, 'word'))}</text>`);
  }
  (data.marks || []).forEach((mark) => {
    const cx = x(mark.t);
    svg.push(`<rect class="pf-paste ${mark.ai ? 'ai' : mark.cited ? 'cited' : 'loose'}" x="${(cx - 5).toFixed(1)}" y="${(y(mark.words) - 4).toFixed(1)}" width="10" height="8" rx="2" style="--at:${at(cx)}"/>`);
  });
  (data.outs || []).forEach((out) => {
    const cx = x(out.t);
    svg.push(`<circle class="pf-paste outside" cx="${cx.toFixed(1)}" cy="${y(out.words).toFixed(1)}" r="5" style="--at:${at(cx)}"/>`);
  });
  (data.milestones || []).forEach((item) => {
    const sealed = item.detail && typeof item.detail === 'object' && item.detail.sealed;
    const name = sealed ? 'Shared' : typeof item.detail === 'string' ? item.detail : '';
    const cx = x(item.t);
    const cy = y(item.words);
    svg.push(`<circle class="pf-mile" cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="5" style="--at:${at(cx)}"/>`);
    const spot = [cy - 12, cy + 22].find((ly) => free(cx, ly));
    if (name && spot !== undefined) {
      labels.push([cx, spot]);
      const anchor = cx < left + 50 ? 'start' : cx > W - right - 50 ? 'end' : 'middle';
      svg.push(`<text class="pf-label" x="${cx.toFixed(1)}" y="${spot.toFixed(1)}" text-anchor="${anchor}" style="--at:${at(cx)}">${escapeProof(mathFlat(name).slice(0, 32))}</text>`);
    }
  });
  if (fresh) svg.push(`<text class="pf-tick" x="${left}" y="${H - 10}">${data.started ? 'Record started' : 'Nothing recorded yet'}</text>`);
  if (parts.length) {
    const sameDay = new Set(parts.map((part) => new Date(part.start).toDateString())).size === 1;
    const first = parts[0];
    const end = parts[parts.length - 1];
    const off = (part) => Math.abs(x(part.start) - (left + W - right) / 2);
    const middle = parts
      .slice(1, -1)
      .filter((part) => off(part) < plotW / 2 - 76 && ![first, end].some((edge) => proofShort(edge.start) === proofShort(part.start)))
      .sort((a, b) => off(a) - off(b))[0];
    const ticks = lone
      ? [[first.start, proofTime(first.start), 'start']]
      : sameDay
      ? [[first.start, proofTime(first.start), 'start'], [end.end, proofTime(end.end), 'end']]
      : [[first.start, proofShort(first.start), 'start'], ...(middle ? [[middle.start, proofShort(middle.start), 'middle']] : []), [end.start, proofShort(end.start), 'end']];
    ticks.filter((tick, index) => !index || tick[1] !== ticks[index - 1][1]).forEach(([t, text, anchor]) => svg.push(`<text class="pf-tick" x="${(anchor === 'end' ? W - right : anchor === 'start' ? left : x(t)).toFixed(1)}" y="${H - 10}" text-anchor="${anchor}">${text}</text>`));
  }
  svg.push(`<path class="pf-cross" d="M0 ${top} V${top + plotH}" visibility="hidden"/><circle class="pf-hover" r="4.5" visibility="hidden"/>`);
  svg.push('</svg>');
  return { html: svg.join(''), points: points.map((point) => ({ t: point[0], words: point[1], x: x(point[0]), y: y(point[1]), session: fresh ? -1 : home(point[0]).session })), W };
}

function escapeProof(text) {
  return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
}

function proofBand(index, on) {
  if (!PROOF.root) return;
  PROOF.root.querySelectorAll('.pf-band').forEach((band) => band.classList.toggle('on', on && band.dataset.i === String(index)));
  PROOF.root.querySelectorAll('.pf-row').forEach((row) => row.classList.toggle('lit', on && row.dataset.i === String(index)));
}

function proofRoom(box) {
  const main = box.closest('.pf-main');
  const sheet = box.closest('.pf-sheet');
  if (!main || document.documentElement.classList.contains('phone')) return PROOF_LOW;
  const used = sheet.offsetTop + sheet.offsetHeight - box.offsetHeight + (parseFloat(getComputedStyle(main).paddingBottom) || 0);
  return Math.max(PROOF_LOW, Math.min(PROOF_HIGH, Math.floor(main.clientHeight - used) - 2));
}

function proofDrawChart() {
  const box = PROOF.root && PROOF.root.querySelector('.pf-plotbox');
  if (!box || !PROOF.data) return;
  const drawn = proofChart(PROOF.data, box.clientWidth || 800, proofRoom(box));
  box.innerHTML = drawn.html;
  const tip = h('div', { class: 'pf-tip', 'aria-hidden': 'true' });
  box.append(tip);
  const svg = box.querySelector('svg');
  svg.classList.toggle('plays', !!(PROOF.data.sessions || []).length);
  const line = svg.querySelector('.pf-line');
  if (line) line.style.setProperty('--len', Math.ceil(line.getTotalLength()));
  const cross = svg.querySelector('.pf-cross');
  const dot = svg.querySelector('.pf-hover');
  let near = null;
  const hide = () => {
    near = null;
    tip.classList.remove('on');
    cross.setAttribute('visibility', 'hidden');
    dot.setAttribute('visibility', 'hidden');
    proofBand(-1, false);
  };
  svg.addEventListener('mouseleave', hide);
  svg.addEventListener('mousemove', (event) => {
    if (!drawn.points.length) return;
    const rect = svg.getBoundingClientRect();
    const at = ((event.clientX - rect.left) / rect.width) * drawn.W;
    near = drawn.points.reduce((best, point) => (Math.abs(point.x - at) < Math.abs(best.x - at) ? point : best), drawn.points[0]);
    cross.setAttribute('transform', `translate(${near.x} 0)`);
    cross.setAttribute('visibility', 'visible');
    dot.setAttribute('cx', near.x);
    dot.setAttribute('cy', near.y);
    dot.setAttribute('visibility', 'visible');
    tip.replaceChildren(h('b', { text: proofCount(near.words, 'word') }), h('span', { text: `${proofDay(near.t)}, ${proofTime(near.t)}` }));
    const k = rect.width / drawn.W;
    tip.style.left = `${Math.min(Math.max(near.x * k, 60), rect.width - 60)}px`;
    tip.style.top = `${near.y * k - 12}px`;
    tip.classList.add('on');
    proofBand(near.session, near.session >= 0);
  });
  svg.addEventListener('click', () => {
    if (near && (PROOF.data.sessions || []).length) pbOpen(near.t);
  });
}

function proofChips(data, item) {
  const end = item.start + item.minutes * 60000 + 5000;
  const inside = (t) => t >= item.start && t <= end;
  const marks = (data.marks || []).filter((mark) => inside(mark.t) && !mark.ai);
  const started = (data.marks || []).find((mark) => inside(mark.t) && mark.ai);
  const chips = [];
  if (item.known === false) chips.push(h('span', { class: 'pf-chip plain', title: 'Only the word count was recorded', text: 'Words only' }));
  (data.milestones || []).filter((mile) => inside(mile.t)).forEach((mile) => {
    if (typeof mile.detail === 'string' && mile.detail) chips.push(mathFill(h('span', { class: 'pf-chip' }), mathHas(mile.detail) ? mile.detail : mile.detail.slice(0, 40)));
  });
  if (marks.length) {
    const cited = marks.filter((mark) => mark.cited).length;
    const text = `${proofCount(marks.length, 'paste')}, ${cited === marks.length ? 'cited' : cited ? `${cited} cited` : 'not cited'}`;
    chips.push(h('span', { class: `pf-chip ${cited === marks.length ? 'cited' : 'loose'}`, text }));
  }
  if (started) chips.push(h('span', { class: 'pf-chip ai', text: `Started from an AI ${started.outline ? 'outline' : 'draft'}` }));
  return chips;
}

function proofSessions(data) {
  const days = new Map();
  (data.sessions || [])
    .map((item, index) => ({ ...item, index }))
    .reverse()
    .forEach((item) => {
      const key = new Date(item.start).toDateString();
      if (!days.has(key)) days.set(key, []);
      days.get(key).push(item);
    });
  const row = (item) => {
    const change = item.words;
    const sign = change > 0 ? '+' : change < 0 ? PROOF_MINUS : '';
    return h(
      'button',
      {
        type: 'button',
        class: 'list-row pf-row',
        'data-i': item.index,
        title: 'Play from here',
        onclick: () => pbOpen(item.start),
        onmouseenter: () => proofBand(item.index, true),
        onmouseleave: () => proofBand(item.index, false),
        onfocus: () => proofBand(item.index, true),
        onblur: () => proofBand(item.index, false),
      },
      h('span', { class: 'pf-when', text: proofTime(item.start) }),
      h('span', { class: 'pf-long', text: proofDuration(item.minutes) }),
      h('span', { class: change > 0 ? 'pf-up' : change < 0 ? 'pf-down' : 'pf-flat', text: `${sign}${proofCount(Math.abs(change), 'word')}` }),
      h('span', { class: 'pf-chips' }, ...proofChips(data, item)),
    );
  };
  return h(
    'div',
    { class: 'pf-sessions' },
    ...[...days.values()].map((items) => h('div', { class: 'pf-day' }, h('h3', { class: 'pf-day-name', text: proofDay(items[0].start) }), h('div', { class: 'pf-day-rows' }, ...items.map(row)))),
  );
}

function proofFileIcon(data) {
  if (data.thumb) return h('div', { class: 'pf-fi has-thumb' }, h('img', { src: data.thumb, alt: '', draggable: 'false' }));
  return h('div', { class: 'pf-fi', html: '<i class="pg"></i><i class="ln" style="top:12px"></i><i class="ln" style="top:20px;right:22px"></i><i class="ln" style="top:28px"></i>' });
}

function proofStampLine(data) {
  const found = data.stamps;
  if (!found || !data.ok) return null;
  const part = (value) => `${Math.floor((Number(value) || 0) * 100)}%`;
  const facts = [];
  let text = '';
  let tone = 'quiet';
  if (found.status === 'failed' || found.bad) {
    text = 'A date confirmed online does not match';
    tone = 'fail';
  } else if (found.off && !found.stamps) text = 'Date not confirmed online';
  else if (!found.grown) {
    if (found.offline && found.pending) text = 'Date waits for internet';
    else if (found.stamps && found.last) text = `Date confirmed online ${proofShort(found.last)}, ${proofTime(found.last)}`;
    else text = found.pending ? 'Confirming the date online' : 'Date not confirmed yet';
  } else {
    text = found.words === null || found.words === undefined ? 'Date not confirmed yet' : `Dates confirmed online for ${part(found.words)} of the writing`;
    tone = Number(found.words) >= 0.9 ? 'good' : 'quiet';
    const flags = found.flags || [];
    const jump = (found.jumps || [])[0];
    if (flags.includes('jump') && jump) facts.push(`${proofCount(jump.words, 'word')} in ${jump.minutes < 1 ? 'under a minute' : proofCount(Math.round(jump.minutes), 'minute')}`);
    if (flags.includes('late') && found.early) facts.push(`${proofCount(found.early, 'word')} before the first confirmed date`);
    if (flags.includes('clock')) facts.push('This computer\u2019s clock and the confirmed dates disagree');
    if (found.offline && found.pending) facts.push('Newest part waits for internet');
  }
  const by = (found.by || []).join(', ');
  const title = found.stamps ? `Confirmed ${proofCount(found.stamps, 'time')}${by ? ` by ${by}` : ''}${found.time === null || found.time === undefined ? '' : `, ${part(found.time)} of the writing time`}` : '';
  return { text, tone, facts, title };
}

function proofRecordRow(data) {
  const line = proofStampLine(data);
  const since = data.started ? ` since ${proofShort(data.started)}` : '';
  return h(
    'div',
    { class: 'pf-rec' },
    h('span', { text: `${data.received ? 'With' : 'Includes'} the writing record${since}` }),
    line ? h('small', { class: `pf-stamp ${line.tone}`, title: line.title || null, text: line.text }) : null,
    ...(line ? line.facts.map((fact) => h('small', { class: 'pf-stamp-fact', text: fact })) : []),
  );
}

function proofVerdict(got) {
  const checked = got.verify || {};
  const ok = Boolean(checked.ok);
  const stamps = checked.stamps || {};
  return h(
    'div',
    { class: `pf-verdict ${ok ? 'good' : 'fail'}`, role: ok ? null : 'alert' },
    h('span', { class: 'pf-seal', html: icon(ok ? 'proofShield' : 'proofBroken', 20) }),
    h(
      'div',
      {},
      h('b', { text: ok ? 'Unchanged since it was shared' : 'This copy was changed' }),
      ok && checked.code ? h('small', { class: 'pf-verdict-code', text: checked.code }) : null,
      ok && stamps.last ? h('small', { text: `Date confirmed online ${proofShort(stamps.last)}, ${proofTime(stamps.last)}` }) : null,
    ),
  );
}

function proofCopy(code) {
  const done = () => toast('Verification code copied', 'ok');
  if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(code).then(done, () => toast('Could not copy', true));
}

function proofShare(data) {
  const got = data.received;
  const sealed = got ? null : proofSealed(data);
  const name = got ? got.name || `${proofStem()}.manicule` : `${proofStem()}.manicule`;
  const button = got ? null : h('button', { type: 'button', class: 'pill solid wide pf-big', html: `${icon('upload', 17)}<span>Review copy</span>`, onclick: proofShareNow });
  const code = sealed
    ? h(
        'div',
        { class: 'pf-code' },
        h('div', {}, h('b', { text: sealed.code }), h('small', { text: 'Verification code' })),
        h('button', { type: 'button', class: 'round small pf-copy', title: 'Copy the verification code', html: icon('copy', 15), onclick: () => proofCopy(sealed.code) }),
      )
    : null;
  const where = !got && PROOF.where ? h('button', { type: 'button', class: 'round pf-where', title: 'Show in folder', html: icon('folder', 16), onclick: () => api('/api/reveal', { path: PROOF.where }) }) : null;
  const mark = got ? proofSealed(data) : sealed;
  const sub = mark ? `Shared ${proofShort(mark.t)}, ${proofTime(mark.t)}` : got ? 'Received' : 'Not shared yet';
  return h(
    'aside',
    { class: 'pf-share' },
    h('div', { class: 'pf-head' }, h('h3', { text: got ? 'Received' : 'Share' })),
    h('div', { class: 'pf-file' }, proofFileIcon(data), h('div', { class: 'pf-name' }, h('b', { text: name, title: name }), h('small', { text: sub }), code), where),
    got ? proofVerdict(got) : null,
    proofRecordRow(data),
    button,
  );
}

function proofAlarm(data) {
  const got = data.received;
  if (got && got.verify && !got.verify.ok) {
    const reasons = (got.verify.reasons || []).slice(0, 3).join('. ');
    return h('div', { class: 'pf-broken', role: 'alert', html: `${icon('proofBroken', 18)}<span><b>This copy was changed.</b> ${escapeProof(reasons)}</span>` });
  }
  if (!data.ok) return h('div', { class: 'pf-broken', role: 'alert', html: `${icon('warn', 18)}<span>This record was changed outside Manicule at line ${Number(data.bad) || 0}</span>` });
  return null;
}

function proofPaint() {
  if (!PROOF.root || !PROOF.data) return;
  pbDrop();
  PROOF.root.classList.remove('pb-on');
  const data = PROOF.data;
  const busy = (data.sessions || []).length > 0;
  PROOF.hold = '';
  const sheet = h(
    'section',
    { class: 'pf-sheet' },
    h(
      'header',
      { class: 'pf-ch' },
      h('h2', { text: 'How it grew' }),
      h(
        'div',
        { class: 'pf-ch-side' },
        busy ? h('button', { type: 'button', class: 'pill soft small pb-go', title: 'Watch it being written', html: `${icon('pbPlay', 14)}<span>Playback</span>`, onclick: () => pbOpen() }) : null,
        proofCanWrite(data) ? h('button', { type: 'button', class: 'pill soft small pf-process', 'aria-haspopup': 'dialog', title: 'Your writing story, as a PDF or a document', html: `${icon('proofPen', 14)}<span>How I wrote this</span>`, onclick: proofProcess }) : null,
      ),
    ),
    proofMixRow(data),
    proofLedger(data),
    proofRest(data),
    h('div', { class: 'pf-plotbox' }),
    busy ? proofSessions(data) : null,
  );
  const main = h('main', { class: 'pf-main' }, proofAlarm(data), sheet);
  PROOF.root.replaceChildren(main, proofShare(data));
  ['.pf-row', '.pf-fact'].forEach((kind) => PROOF.root.querySelectorAll(kind).forEach((row, index) => row.style.setProperty('--i', index)));
  proofDrawChart();
}

async function proofLoad() {
  const seq = ++PROOF.seq;
  if (typeof proofFlush === 'function') await proofFlush();
  const [data, where] = await Promise.all([api('/api/record').catch(() => null), api('/api/export_target', { kind: 'manicule' }).catch(() => null)]);
  if (seq !== PROOF.seq || !data || data.ok === undefined) return false;
  PROOF.data = data;
  PROOF.where = where && where.exists ? String(where.path) : '';
  PROOF.folder = where && where.folder ? String(where.folder) : '';
  return true;
}

function proofKeys(event) {
  if (!PROOF.root || PD.node || event.defaultPrevented || coverTop() || document.querySelector('.menu:not(.leaving), .fmenu:not(.leaving)')) return;
  if (typeof HIST !== 'undefined' && HIST.root) return;
  if (typeof CMD !== 'undefined' && CMD.open) return;
  if (typeof FP !== 'undefined' && FP.node) return;
  if (pbKeys(event) || event.key !== 'Escape') return;
  event.preventDefault();
  event.stopPropagation();
  proofBack();
}

function proofBack() {
  if (typeof modeSet === 'function' && S.name && !document.documentElement.classList.contains('home')) modeSet('write');
  else closeProof();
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
    PROOF.size = '';
    PROOF.watch = new ResizeObserver(([entry]) => {
      const size = `${Math.round(entry.contentRect.width)} ${Math.round(entry.contentRect.height)}`;
      if (size === PROOF.size) return;
      const first = !PROOF.size;
      PROOF.size = size;
      if (!first) requestAnimationFrame(proofDrawChart);
    });
    PROOF.watch.observe(PROOF.root);
  }
  document.documentElement.classList.add('proof-open');
  proofPaint();
}

function closeProof() {
  if (typeof pdClose === 'function') pdClose();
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

function proofCanWrite(data) {
  return Boolean(S.path) && !data.received && !/ - How (I wrote this|this developed)\.txt$/i.test(String(S.path)) && Boolean((data.sessions || []).length || data.started);
}

const PD = { node: null, anchor: null, parts: null, seq: 0, timer: 0, info: null, busy: false, keys: null, outside: null };
const PD_PARTS = [
  { key: 'chart', label: 'Words over time', icon: 'chart' },
  { key: 'timeline', label: 'Timeline', icon: 'timeline' },
  { key: 'map', label: 'Idea board', icon: 'mindmap' },
  { key: 'sources', label: 'Sources', icon: 'sources' },
  { key: 'reflect', label: 'Space for reflections', icon: 'proofPen' },
];

function pdParts() {
  let saved = {};
  try {
    saved = JSON.parse(localStorage.getItem('studio.process') || '{}') || {};
  } catch (error) {}
  return Object.fromEntries(PD_PARTS.map((part) => [part.key, saved[part.key] !== false]));
}

function pdStem() {
  return `${String(S.path || '').split(/[\\/]/).pop().replace(/\.txt$/i, '') || proofStem()} - How I wrote this`;
}

function proofProcess(event) {
  if (PD.node) return pdClose();
  if (!S.path) return;
  const anchor = (event && event.currentTarget) || (PROOF.root && PROOF.root.querySelector('.pf-process'));
  PD.parts = pdParts();
  PD.info = null;
  const rows = PD_PARTS.map((part) => {
    const field = switchField(PD.parts[part.key], (on) => {
      PD.parts[part.key] = on;
      row.classList.toggle('on', on);
      try {
        localStorage.setItem('studio.process', JSON.stringify(PD.parts));
      } catch (error) {}
      clearTimeout(PD.timer);
      PD.timer = setTimeout(() => pdPaint(), 260);
    });
    const row = h('label', { class: `list-row xp-kind pd-part${PD.parts[part.key] ? ' on' : ''}`, 'data-part': part.key }, h('span', { class: 'xp-chip', html: icon(part.icon, 17) }), h('span', { class: 'xp-name', text: part.label }), field);
    return row;
  });
  const node = h(
    'div',
    { class: 'menu xp-sheet pd-sheet', role: 'dialog', 'aria-label': 'How I wrote this' },
    h('div', { class: 'xp-view' }, h('div', { class: 'xp-meta', 'aria-live': 'polite' })),
    h(
      'div',
      { class: 'xp-side' },
      h('div', { class: 'pd-head' }, h('h3', { text: 'How I wrote this' }), h('button', { type: 'button', class: 'round small pd-close', title: 'Close (Esc)', html: icon('close', 15), onclick: pdClose })),
      h('div', { class: 'xp-kinds pd-parts' }, ...rows),
      h('div', { class: 'pd-made', hidden: true }),
      h(
        'div',
        { class: 'xp-foot pd-foot' },
        h('button', { type: 'button', class: 'pill soft pd-open', html: `${icon('proofPen', 16)}<span>Open to add reflections</span>`, onclick: pdOpenDoc }),
        h('button', { type: 'button', class: 'pill solid xp-go pd-export', html: `${icon('export', 16)}<span>Export PDF</span>`, onclick: pdExport }),
      ),
    ),
  );
  node.style.zIndex = String(typeof popLayer === 'function' ? popLayer(anchor || document.body) : 90);
  document.body.append(node);
  PD.node = node;
  PD.anchor = anchor || null;
  if (anchor) anchor.classList.add('open');
  if (PROOF.root) PROOF.root.classList.add('pd-focus');
  pdPlace();
  if (typeof menuGrow === 'function' && anchor) menuGrow(node, anchor, '.pd-head, .pd-part, .pd-foot > button');
  PD.pressed = false;
  PD.outside = (event) => {
    if (event.type.startsWith('pointer')) PD.pressed = true;
    else if (!PD.pressed) return;
    if (!PD.node || node.contains(event.target) || (PD.anchor && PD.anchor.contains(event.target))) return;
    if (event.target.closest && event.target.closest('.menu:not(.pd-sheet), .toast, .fp-sheet')) return;
    pdClose();
  };
  PD.keys = (event) => {
    if (!PD.node || event.key !== 'Escape') return;
    event.preventDefault();
    event.stopImmediatePropagation();
    pdClose();
  };
  document.addEventListener('pointerdown', PD.outside, true);
  document.addEventListener('click', PD.outside, true);
  document.addEventListener('keydown', PD.keys, true);
  pdPaint();
}

function pdClose() {
  const node = PD.node;
  if (!node) return;
  PD.node = null;
  PD.seq += 1;
  clearTimeout(PD.timer);
  document.removeEventListener('pointerdown', PD.outside, true);
  document.removeEventListener('click', PD.outside, true);
  document.removeEventListener('keydown', PD.keys, true);
  if (PD.anchor) PD.anchor.classList.remove('open');
  if (PROOF.root) PROOF.root.classList.remove('pd-focus');
  if (typeof conceal === 'function') conceal(node, true);
  else node.remove();
}

function pdPlace() {
  const node = PD.node;
  if (!node) return;
  const k = typeof UI !== 'undefined' && UI.size ? UI.size : 1;
  const width = node.offsetWidth * k;
  const height = node.offsetHeight * k;
  let left = (window.innerWidth - width) / 2;
  let top = Math.max(12, (window.innerHeight - height) / 2);
  node.style.height = '';
  if (PD.anchor && PD.anchor.getClientRects().length) {
    const rect = PD.anchor.getBoundingClientRect();
    const room = window.innerHeight - rect.bottom - 20;
    left = Math.max(12, Math.min(rect.right - width, window.innerWidth - width - 12));
    if (room >= 380) {
      top = rect.bottom + 8;
      if (height > room) node.style.height = `${room / k}px`;
    } else {
      top = Math.max(12, (window.innerHeight - height) / 2);
    }
  }
  node.style.left = `${left / k}px`;
  node.style.top = `${top / k}px`;
}

function pdMade(info) {
  const box = PD.node && PD.node.querySelector('.pd-made');
  const open = PD.node && PD.node.querySelector('.pd-open span');
  if (!box || !open) return;
  const made = Boolean(info && info.exists);
  box.hidden = !made;
  box.replaceChildren(
    ...(made
      ? [
          h('span', { class: 'pd-file', html: icon('page', 16) }),
          h('div', {}, h('b', { text: 'Already made' }), h('small', { text: info.changed ? `Updated ${proofShort(info.changed)}, ${proofTime(info.changed)}. Reflections are kept.` : 'Reflections are kept.' })),
        ]
      : []),
  );
  open.textContent = made ? 'Update it' : 'Open to add reflections';
}

async function pdPaint() {
  const node = PD.node;
  if (!node) return;
  const seq = ++PD.seq;
  const view = node.querySelector('.xp-view');
  const meta = node.querySelector('.xp-meta');
  const old = view.querySelector('.xp-stage');
  if (old) old.classList.add('pd-wait');
  else view.prepend(h('div', { class: 'xp-stage pd-wait' }, h('div', { class: 'xp-empty pd-drawing', html: `${icon('page', 22)}<span>Drawing</span>` })));
  meta.textContent = '';
  const got = await api('/api/process_preview', { parts: PD.parts, dpi: 110 }).catch(() => null);
  if (seq !== PD.seq || !PD.node) return;
  PD.info = got;
  pdMade(got);
  const pages = (got && got.pages) || [];
  const stage = h('div', { class: 'xp-pages pd-pages' });
  if (!pages.length) stage.append(h('div', { class: 'xp-empty', html: `${icon('page', 22)}<span>${got && got.error ? 'Could not draw it' : 'Nothing to show'}</span>` }));
  pages.forEach((page, index) => {
    const sheet = h('figure', { class: 'xp-page', style: `aspect-ratio:${page.w} / ${page.h}` }, h('img', { src: page.url, alt: '', decoding: 'async', draggable: 'false' }), h('figcaption', { text: String(index + 1) }));
    stage.append(sheet);
  });
  const fresh = h('div', { class: 'xp-stage' }, stage);
  const now = view.querySelector('.xp-stage');
  const calm = typeof motionCalm === 'function' && motionCalm();
  if (now) now.replaceWith(fresh);
  else view.prepend(fresh);
  if (!calm) fresh.animate([{ opacity: 0, transform: 'translateY(6px)' }, { opacity: 1, transform: 'none' }], { duration: 220, easing: 'cubic-bezier(0.2, 0.8, 0.2, 1)' });
  meta.textContent = pages.length ? `${pages.length} ${pages.length === 1 ? 'page' : 'pages'}` : '';
  node.querySelector('.pd-export').disabled = !pages.length;
}

async function pdExport() {
  if (PD.busy || !PD.node) return;
  const parts = { ...PD.parts };
  const name = `${pdStem()}.pdf`;
  let target = '';
  const native = typeof nativeApi === 'function' ? nativeApi() : null;
  if (native && native.choose_save) {
    const folder = String(S.path || '').replace(/[\\/][^\\/]*$/, '');
    const [chosen] = (await chooseFiles({ save: true, title: 'Save PDF', purpose: 'export', ext: 'pdf', name, start: folder })) || [];
    if (!chosen || !chosen.path) return;
    target = chosen.path;
  }
  PD.busy = true;
  const button = PD.node && PD.node.querySelector('.pd-export');
  if (button) button.classList.add('busy');
  toast('Making your PDF\u2026');
  const still = docStill();
  try {
    if (typeof settle === 'function') await settle();
    if (!still()) {
      toast('Export stopped', true);
      return;
    }
    const answer = await api('/api/process_export', { parts, path: target }).catch(() => null);
    if (!answer || answer.error) {
      toast(String((answer && answer.error) || 'Could not export').replace(/^\w+: /, ''), true);
      return;
    }
    if (still()) pdClose();
    if (target) {
      toast(`Saved ${target.split(/[\\/]/).pop()}`, 'ok', [
        { label: 'Open', run: () => api('/api/open_path', { path: target }) },
        { label: 'Show in folder', run: () => api('/api/reveal', { path: target }) },
      ]);
      return;
    }
    const link = h('a', { href: exportUrl(answer), download: name });
    document.body.append(link);
    link.click();
    link.remove();
  } finally {
    PD.busy = false;
    if (button) button.classList.remove('busy');
  }
}

async function pdOpenDoc() {
  if (PD.busy || !S.path) return;
  PD.busy = true;
  const parts = { ...PD.parts };
  const updating = Boolean(PD.info && PD.info.exists);
  const still = docStill();
  try {
    if (typeof settle === 'function') await settle();
    if (typeof saveNow === 'function') await saveNow();
    if (!still()) return;
    pdClose();
    const state = await api('/api/process_doc', { parts }).catch(() => null);
    if (!still()) return;
    if (!state || state.error) {
      toast(String((state && state.error) || 'Could not make it').replace(/^\w+: /, ''), true);
      return;
    }
    load(state);
    if (typeof modeSet === 'function') modeSet('write');
    toast(updating ? 'Updated, your reflections are kept' : 'Opened as a new document', 'ok');
  } finally {
    PD.busy = false;
  }
}

window.addEventListener('resize', () => {
  if (PD.node) pdPlace();
});

async function proofShareNow() {
  if (PROOF.busy || !S.path || (PROOF.data && PROOF.data.received)) return;
  PROOF.busy = true;
  try {
    const path = S.path;
    const where = String(PROOF.where || '');
    const last = where.slice(0, Math.max(0, where.lastIndexOf('/'), where.lastIndexOf('\\')));
    const [chosen] = (await chooseFiles({ save: true, title: 'Save review copy', purpose: 'export', ext: 'manicule', name: `${proofStem()}.manicule`, start: last || PROOF.folder || '' })) || [];
    if (!chosen || !chosen.path || !PROOF.root || S.path !== path) return;
    await proofSeal(path, chosen.path, false);
  } finally {
    PROOF.busy = false;
  }
}

async function proofSealAnyway(path, target) {
  if (PROOF.busy || !PROOF.root || S.path !== path) return;
  PROOF.busy = true;
  try {
    await proofSeal(path, target, true);
  } finally {
    PROOF.busy = false;
  }
}

async function proofSeal(path, target, anyway) {
  const { root } = PROOF;
  const button = root.querySelector('.pf-big');
  if (button) {
    button.classList.add('busy');
    button.setAttribute('aria-busy', 'true');
  }
  try {
    if (typeof saveNow === 'function') await saveNow();
    if (typeof proofFlush === 'function') await proofFlush();
    const answer = await api('/api/eb_export', { path, target, anyway }).catch(() => null);
    if (answer && answer.missing) {
      toast(answer.missing, true, [
        { label: 'Share anyway', run: () => proofSealAnyway(path, target) },
        { label: 'Cancel', run: () => {} },
      ]);
      return;
    }
    if (!answer || answer.error || !answer.path) {
      toast(String((answer && answer.error) || 'Could not share').replace(/^\w+: /, ''), true);
      return;
    }
    PROOF.last = answer;
    const stamped = answer.seal && Array.isArray(answer.seal.stamps) && answer.seal.stamps.length;
    toast(`Saved ${String(answer.path).split(/[\\/]/).pop()}${stamped || localStorage.getItem('studio.stamps') === 'off' ? '' : ', date not confirmed online'}`, 'ok', [{ label: 'Show in folder', run: () => api('/api/reveal', { path: answer.path }) }]);
    if (PROOF.root === root && S.path === path && (await proofLoad())) proofPaint();
  } finally {
    const now = PROOF.root && PROOF.root.querySelector('.pf-big');
    if (now) {
      now.classList.remove('busy');
      now.removeAttribute('aria-busy');
    }
  }
}

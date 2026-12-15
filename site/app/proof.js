const PROOF = { root: null, data: null, busy: false, seq: 0, watch: null, where: '', folder: '' };
const PROOF_MINUS = String.fromCharCode(8722);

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

function proofLedger(data) {
  const sessions = data.sessions || [];
  const cited = proofSources();
  const words = Number(data.words) || 0;
  if (!sessions.length) {
    const started = data.started ? `${proofDay(data.started)}, ${proofTime(data.started)}` : '';
    return h(
      'div',
      { class: 'pf-ledger' },
      started ? proofFact(started, 'record started') : null,
      proofFact(words.toLocaleString(), `${proofUnit(words, 'word')} so far`),
      cited ? proofFact(String(cited), `${proofUnit(cited, 'source')} cited`) : null,
    );
  }
  const days = new Set(sessions.map((item) => new Date(item.start).toDateString())).size;
  const seen = (data.typed || 0) + (data.pasted || 0) + (data.outside || 0);
  const share = seen >= 5 ? Math.round(((data.typed || 0) / seen) * 100) : null;
  const pastes = data.pastes || 0;
  return h(
    'div',
    { class: 'pf-ledger' },
    proofFact(proofDuration(data.minutes), days > 1 ? `writing over ${days} days` : 'writing'),
    proofFact(String(sessions.length), proofUnit(sessions.length, 'session')),
    share === null ? null : proofFact(`${share}%`, 'of new text typed'),
    pastes ? proofFact(String(pastes), `${proofUnit(pastes, 'paste')}, ${data.cited >= pastes ? (pastes === 1 ? 'cited' : 'all cited') : data.cited ? `${data.cited} cited` : 'not cited'}`) : null,
    data.earlier ? proofFact(Number(data.earlier).toLocaleString(), `${proofUnit(data.earlier, 'word')} already there`) : null,
    data.changed ? proofFact(Number(data.changed).toLocaleString(), `${proofUnit(data.changed, 'word')} added outside Manicule`) : null,
    proofFact(String(cited), `${proofUnit(cited, 'source')} cited`),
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

function proofStep(value) {
  const power = 10 ** Math.floor(Math.log10(value));
  return [1, 2, 5, 10].find((k) => k * power >= value) * power;
}

function proofChart(data, width) {
  const points = (data.points || []).filter((point) => Array.isArray(point));
  const W = Math.max(320, Math.round(width));
  const H = 236;
  const left = 46;
  const right = 18;
  const top = 24;
  const bottom = 32;
  const plotW = W - left - right;
  const plotH = H - top - bottom;
  const most = Math.max(10, ...points.map((point) => point[1]));
  const least = points.length ? Math.min(...points.map((point) => point[1])) : 0;
  let floor = 0;
  let peak = proofNice(most);
  if (least > most * 0.4) {
    let step = proofStep(Math.max(5, (most - least) / 2));
    floor = Math.floor(least / step) * step;
    while (floor + 2 * step < most) {
      step = proofStep(step + step / 2);
      floor = Math.floor(least / step) * step;
    }
    peak = floor + 2 * step;
  }
  const { parts, place } = proofAxis(data, points);
  const lone = parts.length === 1 && points.length <= 1;
  const x = (t) => (lone ? left + plotW / 2 : left + place(t) * plotW);
  const y = (words) => top + plotH - (Math.max(0, words - floor) / Math.max(1, peak - floor)) * plotH;
  const last = points.length ? points[points.length - 1][1] : 0;
  const said = escapeProof(`Words over time, now ${proofCount(last, 'word')}`);
  const svg = [`<svg class="pf-plot" viewBox="0 0 ${W} ${H}" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="${said}">`];
  parts.forEach((part, index) => {
    const from = x(part.start);
    const to = Math.max(from + 4, x(part.end));
    svg.push(`<rect class="pf-band" data-i="${index}" x="${(from - 3).toFixed(1)}" y="${top - 6}" width="${(to - from + 6).toFixed(1)}" height="${plotH + 6}" rx="6"/>`);
  });
  [0, 0.5, 1].forEach((k) => {
    const value = floor + (peak - floor) * k;
    const level = y(value);
    svg.push(`<path class="pf-grid" d="M${left} ${level} H${W - right}"/>`);
    svg.push(`<text class="pf-tick" x="${left - 10}" y="${level + 4}" text-anchor="end">${Math.round(value).toLocaleString()}</text>`);
  });
  if (points.length) {
    const line = points.map((point, index) => `${index ? 'L' : 'M'}${x(point[0]).toFixed(1)} ${y(point[1]).toFixed(1)}`).join(' ');
    const lastX = x(points[points.length - 1][0]).toFixed(1);
    const firstX = x(points[0][0]).toFixed(1);
    if (!floor) svg.push(`<path class="pf-area" d="${line} L${lastX} ${y(0)} L${firstX} ${y(0)} Z"/>`);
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
    const end = parts[parts.length - 1];
    const ticks = lone
      ? [[first.start, proofTime(first.start), 'middle']]
      : sameDay
      ? [[first.start, proofTime(first.start), 'start'], [end.end, proofTime(end.end), 'end']]
      : [[first.start, proofShort(first.start), 'start'], ...(parts.length > 2 ? [[parts[Math.floor(parts.length / 2)].start, proofShort(parts[Math.floor(parts.length / 2)].start), 'middle']] : []), [end.start, proofShort(end.start), 'end']];
    ticks.filter((tick, index) => !index || tick[1] !== ticks[index - 1][1]).forEach(([t, text, anchor]) => svg.push(`<text class="pf-tick" x="${(anchor === 'end' ? W - right : x(t)).toFixed(1)}" y="${H - 10}" text-anchor="${anchor}">${text}</text>`));
  }
  svg.push(`<path class="pf-cross" d="M0 ${top} V${top + plotH}" visibility="hidden"/><circle class="pf-hover" r="4.5" visibility="hidden"/>`);
  svg.push('</svg>');
  return { html: svg.join(''), points: points.map((point) => ({ t: point[0], words: point[1], x: x(point[0]), y: y(point[1]) })), W };
}

function escapeProof(text) {
  return String(text).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
}

function proofBand(index, on) {
  if (!PROOF.root) return;
  PROOF.root.querySelectorAll('.pf-band').forEach((band) => band.classList.toggle('on', on && band.dataset.i === String(index)));
  PROOF.root.querySelectorAll('.pf-row').forEach((row) => row.classList.toggle('lit', on && row.dataset.i === String(index)));
}

function proofSessionAt(t) {
  const sessions = (PROOF.data && PROOF.data.sessions) || [];
  let found = -1;
  sessions.forEach((item, index) => {
    if (t >= item.start - 1000) found = index;
  });
  return found;
}

function proofDrawChart() {
  const box = PROOF.root && PROOF.root.querySelector('.pf-plotbox');
  if (!box || !PROOF.data) return;
  const drawn = proofChart(PROOF.data, box.clientWidth || 800);
  box.innerHTML = drawn.html;
  const tip = h('div', { class: 'pf-tip', 'aria-hidden': 'true' });
  box.append(tip);
  const svg = box.querySelector('svg');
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
    proofBand(proofSessionAt(near.t), true);
  });
  svg.addEventListener('click', () => {
    if (near && (PROOF.data.sessions || []).length) pbOpen(near.t);
  });
}

function proofChips(data, item) {
  const end = item.start + item.minutes * 60000 + 5000;
  const inside = (t) => t >= item.start && t <= end;
  const marks = (data.marks || []).filter((mark) => inside(mark.t));
  const chips = [];
  (data.milestones || []).filter((mile) => inside(mile.t)).forEach((mile) => {
    if (typeof mile.detail === 'string' && mile.detail) chips.push(h('span', { class: 'pf-chip', text: mile.detail.slice(0, 40) }));
  });
  if (marks.length) {
    const cited = marks.filter((mark) => mark.cited).length;
    const text = `${proofCount(marks.length, 'paste')}, ${cited === marks.length ? 'cited' : cited ? `${cited} cited` : 'not cited'}`;
    chips.push(h('span', { class: `pf-chip ${cited === marks.length ? 'cited' : 'loose'}`, text }));
  }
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
    text = 'A timestamp does not check out';
    tone = 'fail';
  } else if (found.off && !found.stamps) text = 'Timestamps off';
  else if (!found.grown) {
    if (found.offline && found.pending) text = 'Timestamps wait for internet';
    else if (found.stamps && found.last) text = `Timestamped ${proofShort(found.last)}, ${proofTime(found.last)}`;
    else text = found.pending ? 'Timestamping' : 'No timestamps yet';
  } else {
    text = found.words === null || found.words === undefined ? 'No timestamps yet' : `Timestamps cover ${part(found.words)} of the writing`;
    tone = Number(found.words) >= 0.9 ? 'good' : 'quiet';
    const flags = found.flags || [];
    const jump = (found.jumps || [])[0];
    if (flags.includes('jump') && jump) facts.push(`${proofCount(jump.words, 'word')} in ${jump.minutes < 1 ? 'under a minute' : proofCount(Math.round(jump.minutes), 'minute')}`);
    if (flags.includes('late') && found.early) facts.push(`${proofCount(found.early, 'word')} before the first timestamp`);
    if (flags.includes('clock')) facts.push('Clock times and timestamps disagree');
    if (found.offline && found.pending) facts.push('Newest part waits for internet');
  }
  const by = (found.by || []).join(', ');
  const title = found.stamps ? `${proofCount(found.stamps, 'timestamp')}${by ? ` from ${by}` : ''}${found.time === null || found.time === undefined ? '' : `, ${part(found.time)} of the time`}` : '';
  return { text, tone, facts, title };
}

function proofRecordRow(data) {
  const line = proofStampLine(data);
  const since = data.started ? `Since ${proofShort(data.started)}` : 'On';
  return h(
    'div',
    { class: 'pf-in pf-rec' },
    h('span', { class: 'pf-key', text: 'Record' }),
    h(
      'div',
      { class: 'pf-rec-text' },
      h('span', { text: since }),
      line ? h('small', { class: `pf-stamp ${line.tone}`, title: line.title || null, text: line.text }) : null,
      ...(line ? line.facts.map((fact) => h('small', { class: 'pf-stamp-fact', text: fact })) : []),
    ),
  );
}

function proofVerdict(got) {
  const checked = got.verify || {};
  const ok = Boolean(checked.ok);
  const stamps = checked.stamps || {};
  const reasons = (checked.reasons || []).slice(0, 3);
  return h(
    'div',
    { class: `pf-verdict ${ok ? 'good' : 'fail'}`, role: ok ? null : 'alert' },
    h('span', { class: 'pf-seal', html: icon(ok ? 'proofShield' : 'proofBroken', 20) }),
    h(
      'div',
      {},
      h('b', { text: ok ? 'Seal checks out' : 'Seal broken' }),
      ok && checked.code ? h('small', { class: 'pf-verdict-code', text: checked.code }) : null,
      ok && stamps.last ? h('small', { text: `Timestamped up to ${proofShort(stamps.last)}, ${proofTime(stamps.last)}` }) : null,
      ...(ok ? [] : reasons.map((reason) => h('small', { text: reason }))),
    ),
  );
}

function proofCopy(code) {
  const done = () => toast('Check code copied', 'ok');
  if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(code).then(done, () => toast('Could not copy', true));
}

function proofShare(data) {
  const got = data.received;
  const sealed = got ? null : proofSealed(data);
  const name = got ? got.name || `${proofStem()}.manicule` : `${proofStem()}.manicule`;
  const words = Number.isFinite(S.words) && S.words !== null ? S.words : histWordsOf(S.source || '');
  const cited = proofSources();
  const item = (label, text) => h('div', { class: 'pf-in' }, h('span', { class: 'pf-key', text: label }), h('span', { text }));
  const button = got ? null : h('button', { type: 'button', class: 'pill solid wide pf-big', html: `${icon('upload', 17)}<span>Share for review</span>`, onclick: proofShareNow });
  const code = sealed
    ? h(
        'div',
        { class: 'pf-code' },
        h('div', {}, h('b', { text: sealed.code }), h('small', { text: 'Check code' })),
        h('button', { type: 'button', class: 'round small pf-copy', title: 'Copy check code', html: icon('copy', 15), onclick: () => proofCopy(sealed.code) }),
      )
    : null;
  const where = !got && PROOF.where ? h('button', { type: 'button', class: 'round pf-where', title: 'Show in folder', html: icon('folder', 16), onclick: () => api('/api/reveal', { path: PROOF.where }) }) : null;
  const mark = got ? proofSealed(data) : sealed;
  const sub = mark ? `Sealed ${proofShort(mark.t)}, ${proofTime(mark.t)}` : got ? 'Received' : 'One file, not shared yet';
  return h(
    'aside',
    { class: 'pf-share' },
    h('div', { class: 'pf-head' }, h('h3', { text: got ? 'Received' : 'Share' }), h('button', { type: 'button', class: 'round pf-close', title: 'Close (Esc)', html: icon('close', 16), onclick: proofBack })),
    h('div', { class: 'pf-file' }, proofFileIcon(data), h('div', { class: 'pf-name' }, h('b', { text: name, title: name }), h('small', { text: sub }), code), where),
    got ? proofVerdict(got) : null,
    h(
      'div',
      { class: 'pf-inside' },
      item('Draft', proofCount(words, 'word')),
      item('Sources', cited ? `${cited} cited` : 'None cited'),
      proofRecordRow(data),
    ),
    button,
  );
}

function proofAlarm(data) {
  const got = data.received;
  if (got && got.verify && !got.verify.ok) {
    const reasons = (got.verify.reasons || []).slice(0, 2).join('. ');
    return h('div', { class: 'pf-broken', role: 'alert', html: `${icon('proofBroken', 18)}<span><b>Seal broken.</b> ${escapeProof(reasons)}</span>` });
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
  const marks = data.marks || [];
  const legend = [
    marks.some((mark) => mark.cited) ? h('span', {}, h('i', { class: 'cited' }), 'Pasted, cited') : null,
    marks.some((mark) => !mark.cited) ? h('span', {}, h('i', { class: 'loose' }), 'Pasted') : null,
    (data.milestones || []).length ? h('span', {}, h('i', { class: 'mile' }), 'Shared') : null,
  ].filter(Boolean);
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
        busy && legend.length ? h('div', { class: 'pf-legend' }, ...legend) : null,
        busy ? h('button', { type: 'button', class: 'pill soft small pb-go', title: 'Watch it being written', html: `${icon('pbPlay', 14)}<span>Playback</span>`, onclick: () => pbOpen() }) : null,
      ),
    ),
    proofLedger(data),
    busy ? h('div', { class: 'pf-plotbox' }) : null,
    busy ? proofSessions(data) : null,
  );
  const main = h('main', { class: 'pf-main' }, proofAlarm(data), sheet);
  PROOF.root.replaceChildren(main, proofShare(data));
  ['.pf-in', '.pf-row', '.pf-fact'].forEach((kind) => PROOF.root.querySelectorAll(kind).forEach((row, index) => row.style.setProperty('--i', index)));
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
  if (!PROOF.root) return;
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
    PROOF.width = 0;
    PROOF.watch = new ResizeObserver(() => {
      const box = PROOF.root && PROOF.root.querySelector('.pf-plotbox');
      const wide = box ? box.clientWidth : 0;
      if (!wide || wide === PROOF.width) return;
      PROOF.width = wide;
      requestAnimationFrame(proofDrawChart);
    });
    PROOF.watch.observe(PROOF.root);
  }
  document.documentElement.classList.add('proof-open');
  proofPaint();
  const box = PROOF.root.querySelector('.pf-plotbox');
  PROOF.width = box ? box.clientWidth : 0;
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
  if (PROOF.busy || !S.path || (PROOF.data && PROOF.data.received)) return;
  PROOF.busy = true;
  try {
    const path = S.path;
    const where = String(PROOF.where || '');
    const last = where.slice(0, Math.max(0, where.lastIndexOf('/'), where.lastIndexOf('\\')));
    const [chosen] = (await chooseFiles({ save: true, title: 'Share for review', purpose: 'export', ext: 'manicule', name: `${proofStem()}.manicule`, start: last || PROOF.folder || '' })) || [];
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
  const button = PROOF.root.querySelector('.pf-big');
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
        { label: 'Seal anyway', run: () => proofSealAnyway(path, target) },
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
    toast(`Saved ${String(answer.path).split(/[\\/]/).pop()}${stamped ? '' : ', without a timestamp'}`, 'ok', [{ label: 'Show in folder', run: () => api('/api/reveal', { path: answer.path }) }]);
    if (await proofLoad()) proofPaint();
  } finally {
    const now = PROOF.root && PROOF.root.querySelector('.pf-big');
    if (now) {
      now.classList.remove('busy');
      now.removeAttribute('aria-busy');
    }
  }
}

function proofStampsSetting(file) {
  const on = localStorage.getItem('studio.stamps') !== 'off';
  const field = h(
    'div',
    { class: 'field pf-setting' },
    segmented(
      [
        { value: 'on', label: 'On' },
        { value: 'off', label: 'Off' },
      ],
      on ? 'on' : 'off',
      (value) => localStorage.setItem('studio.stamps', value),
    ),
  );
  const row = typeof settingRow === 'function' ? settingRow('Timestamps', field, true) : h('div', { class: 'row' }, h('label', { text: 'Timestamps' }), field, h('span'));
  row.title = 'Sends only a fingerprint of the record to public timestamp servers';
  file.append(row);
}

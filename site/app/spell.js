const SPELL = { lang: 'en', missing: new Set(), worker: null, failed: false, known: new Map(), asked: new Set(), queue: new Set(), timer: 0, waiting: 0, used: new Set(), skipped: new Set(), variant: 'en-GB', names: new Set(), namesAt: 0 };

function spellMode() {
  const saved = localStorage.getItem('studio.spelling');
  return saved === 'en-GB' || saved === 'en-US' ? saved : 'auto';
}

const SPELL_LANGS = { en: 'en', english: 'en', fr: 'fr', french: 'fr', 'fran\u00e7ais': 'fr', francais: 'fr', es: 'es', spanish: 'es', 'espa\u00f1ol': 'es', espanol: 'es', de: 'de', german: 'de', deutsch: 'de', nl: 'nl', dutch: 'nl', nederlands: 'nl' };

function spellLang() {
  const raw = typeof headerValue === 'function' ? String(headerValue('language') || '').trim().toLowerCase() : '';
  if (!raw) return 'en';
  return SPELL_LANGS[raw] || SPELL_LANGS[raw.split(/[-_]/)[0]] || 'other';
}

function spellOn() {
  if (SPELL.failed || typeof Worker === 'undefined' || typeof S === 'undefined' || !S.path) return false;
  const lang = spellLang();
  return lang === 'en' || (lang !== 'other' && !SPELL.missing.has(lang));
}

function spellSync() {
  const lang = spellLang();
  if (lang === SPELL.lang) return;
  SPELL.lang = lang;
  SPELL.known.clear();
  SPELL.asked.clear();
  SPELL.queue.clear();
}

function spellVariant() {
  const mode = spellMode();
  return mode === 'auto' ? SPELL.variant : mode;
}

function spellHome() {
  return String(navigator.language || '').toLowerCase() === 'en-us' ? 'en-US' : 'en-GB';
}

function spellWords() {
  try {
    const list = JSON.parse(localStorage.getItem('studio.words') || '[]');
    return Array.isArray(list) ? list.filter((word) => typeof word === 'string' && word) : [];
  } catch (error) {
    return [];
  }
}

function spellWorker() {
  if (SPELL.worker || SPELL.failed) return SPELL.worker;
  try {
    SPELL.worker = new Worker('/Manicule/app/vendor/spell.js');
  } catch (error) {
    SPELL.failed = true;
    return null;
  }
  SPELL.worker.onmessage = (event) => spellAnswer(event.data || {});
  SPELL.worker.onerror = () => {
    SPELL.failed = true;
    SPELL.waiting = 0;
    SPELL.worker = null;
    spellRefresh();
  };
  const mine = spellWords();
  if (mine.length) SPELL.worker.postMessage({ kind: 'add', words: mine });
  return SPELL.worker;
}

function spellAsk(word) {
  if (SPELL.known.has(word) || SPELL.asked.has(word)) return;
  SPELL.asked.add(word);
  SPELL.queue.add(word);
  if (!SPELL.timer) SPELL.timer = setTimeout(spellSend, 140);
}

function spellSend() {
  SPELL.timer = 0;
  const words = [...SPELL.queue];
  SPELL.queue.clear();
  const worker = spellWorker();
  if (!worker || !words.length) return;
  SPELL.waiting += 1;
  worker.postMessage(SPELL.lang === 'en' ? { kind: 'check', words } : { kind: 'check', words, lang: SPELL.lang });
}

function spellBusy() {
  return SPELL.queue.size > 0 || SPELL.waiting > 0;
}

function spellAnswer(data) {
  if (data.kind === 'fixes') {
    if (data.lang !== SPELL.lang) return;
    Object.keys(data.words || {}).forEach((word) => {
      const verdict = SPELL.known.get(word);
      if (verdict && !verdict.ok) {
        verdict.gb = data.words[word];
        verdict.us = data.words[word];
      }
    });
    return;
  }
  if (data.failed) {
    SPELL.waiting = Math.max(0, SPELL.waiting - 1);
    SPELL.missing.add(data.failed);
    spellRefresh();
    return;
  }
  if (!data.words) return;
  SPELL.waiting = Math.max(0, SPELL.waiting - 1);
  if ((data.lang || 'en') !== SPELL.lang) return;
  Object.keys(data.words).forEach((word) => SPELL.known.set(word, data.words[word]));
  spellRefresh();
}

function spellNames() {
  const now = Date.now();
  if (now - SPELL.namesAt < 2500 || typeof S === 'undefined') return SPELL.names;
  SPELL.namesAt = now;
  const names = new Set();
  const source = String(S.source || '');
  const cut = source.indexOf('\n---');
  let inside = false;
  const take = (line) => (line.match(/\p{Lu}[\p{L}\p{M}'-]{2,}/gu) || []).forEach((word) => names.add(spellBase(word)));
  if (cut > 0) source.slice(0, cut).split('\n').forEach(take);
  source.slice(Math.max(0, cut)).split('\n').forEach((line) => {
    const text = line.trim();
    if (text.startsWith(':::')) inside = text !== ':::';
    else if (inside) take(text);
  });
  SPELL.names = names;
  return names;
}

function spellBase(word) {
  return word.toLowerCase().split(String.fromCharCode(0x2019)).join("'").replace(/'s$|'$/, '');
}

function spellNamed(word) {
  if (word[0] === word[0].toLowerCase()) return false;
  const base = spellBase(word);
  return spellNames().has(base) || SPELL.used.has(base);
}

function spellBad(word) {
  const verdict = SPELL.known.get(word);
  if (!verdict || SPELL.skipped.has(word.toLowerCase()) || spellNamed(word)) return false;
  return !(verdict.ok & (spellVariant() === 'en-US' ? 2 : 1));
}

function spellFixes(word) {
  const verdict = SPELL.known.get(word);
  const list = (verdict && (spellVariant() === 'en-US' ? verdict.us : verdict.gb)) || [];
  if (!list.length && verdict && SPELL.lang !== 'en' && SPELL.worker) SPELL.worker.postMessage({ kind: 'hurry', lang: SPELL.lang, word });
  return list;
}

function spellForget(word) {
  const base = word.toLowerCase();
  [...SPELL.known.keys()].forEach((key) => {
    if (key !== word && key.toLowerCase().startsWith(base.slice(0, Math.max(3, base.length - 2)))) {
      SPELL.known.delete(key);
      SPELL.asked.delete(key);
    }
  });
}

function spellLearn(word) {
  const list = spellWords();
  if (!list.includes(word)) {
    list.push(word);
    localStorage.setItem('studio.words', JSON.stringify(list));
  }
  const worker = spellWorker();
  if (worker) worker.postMessage({ kind: 'add', words: [word] });
  SPELL.known.set(word, { ok: 3, gb: null, us: null });
  spellForget(word);
  spellRefresh();
}

function spellSkip(word) {
  SPELL.skipped.add(word.toLowerCase());
  spellRefresh();
}

function spellPick(mode) {
  if (mode === 'auto') localStorage.removeItem('studio.spelling');
  else localStorage.setItem('studio.spelling', mode);
  spellRefresh();
}

function spellRefresh() {
  if (typeof flowSpellRefresh === 'function') flowSpellRefresh();
}

document.addEventListener('pointerover', (event) => {
  const mark = event.target instanceof Element ? event.target.closest('.sp-miss') : null;
  if (mark && SPELL.lang !== 'en') spellFixes(mark.textContent);
});

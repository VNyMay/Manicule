import nspell from 'nspell';
import affGB from './node_modules/dictionary-en-gb/index.aff';
import dicGB from './node_modules/dictionary-en-gb/index.dic';
import affUS from './node_modules/dictionary-en/index.aff';
import dicUS from './node_modules/dictionary-en/index.dic';

const SOURCES = { 'en-GB': [affGB, dicGB], 'en-US': [affUS, dicUS] };
const SPELLS = {};
const EXTRA = new Set();
const CURLY = String.fromCharCode(0x2019);

function spell(lang) {
  if (!SPELLS[lang]) {
    SPELLS[lang] = nspell(SOURCES[lang][0], SOURCES[lang][1]);
    EXTRA.forEach((word) => SPELLS[lang].add(word));
  }
  return SPELLS[lang];
}

function plain(word) {
  return String(word).split(CURLY).join("'").replace(/^['-]+|['-]+$/g, '');
}

function right(lang, word) {
  const checker = spell(lang);
  const base = plain(word);
  if (base.length < 2 || checker.correct(base)) return true;
  if (/'s$/i.test(base) && checker.correct(base.slice(0, -2))) return true;
  if (base.includes('-')) {
    const parts = base.split('-').filter(Boolean);
    if (parts.length > 1 && parts.every((part) => right(lang, part))) return true;
  }
  return false;
}

function swaps(lang, base) {
  const out = [];
  for (let i = 0; i < base.length - 1; i += 1) {
    if (base[i] === base[i + 1]) continue;
    const next = base.slice(0, i) + base[i + 1] + base[i] + base.slice(i + 2);
    if (spell(lang).correct(next)) out.push(next);
  }
  return out;
}

function fixes(lang, word) {
  const base = plain(word);
  const upper = base[0] !== base[0].toLowerCase();
  const found = [...swaps(lang, base), ...spell(lang).suggest(base)];
  const out = [];
  found.forEach((item) => {
    const shown = upper ? item[0].toUpperCase() + item.slice(1) : item;
    if (shown !== base && !out.includes(shown)) out.push(shown);
  });
  return out.slice(0, 5);
}

self.onmessage = (event) => {
  const data = event.data || {};
  if (data.kind === 'add') {
    (data.words || []).forEach((word) => {
      EXTRA.add(word);
      Object.values(SPELLS).forEach((checker) => checker.add(word));
    });
    self.postMessage({ id: data.id });
    return;
  }
  if (data.kind === 'check') {
    const words = {};
    (data.words || []).forEach((word) => {
      const gb = right('en-GB', word);
      const us = right('en-US', word);
      words[word] = { ok: (gb ? 1 : 0) + (us ? 2 : 0), gb: gb ? null : fixes('en-GB', word), us: us ? null : fixes('en-US', word) };
    });
    self.postMessage({ id: data.id, words });
  }
};

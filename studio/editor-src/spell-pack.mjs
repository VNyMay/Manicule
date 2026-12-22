import fs from 'node:fs';
import nspell from 'nspell';
import parseCodes from 'nspell/lib/util/rule-codes.js';

const [affPath, dicPath, outPath] = process.argv.slice(2);
const aff = fs.readFileSync(affPath, 'utf8');
const dic = fs.readFileSync(dicPath, 'utf8');
const base = nspell(aff);
const { rules, flags } = base;
const NEED = flags.NEEDAFFIX;
const FORBID = flags.FORBIDDENWORD;
const ONLY = flags.ONLYINCOMPOUND;
const KEEP = flags.KEEPCASE;
const CIRCUM = flags.CIRCUMFIX;

function lines(name) {
  const out = [];
  for (const line of aff.split(/\r?\n/)) {
    const parts = line.trim().split(/\s+/);
    if (parts[0] === name && parts.length >= 3) out.push([parts[1], parts[2]]);
  }
  return out;
}

function applied(word, rule) {
  const out = [];
  for (const entry of rule.entries) {
    if (entry.match && !entry.match.test(word)) continue;
    const stripped = entry.remove ? word.replace(entry.remove, '') : word;
    const next = rule.type === 'SFX' ? stripped + entry.add : entry.add + stripped;
    if (next) out.push([next, entry.continuation || []]);
  }
  return out;
}

const words = new Set();
const forbid = new Set();
const keep = new Set();

function emit(word, codes) {
  if (codes.includes(FORBID)) {
    forbid.add(word);
    return;
  }
  if (codes.includes(ONLY) || codes.includes(NEED) || codes.includes(CIRCUM)) return;
  if (codes.includes(KEEP)) keep.add(word);
  words.add(word);
}

function expand(stem, codes) {
  if (codes.includes(FORBID)) {
    forbid.add(stem);
    return;
  }
  if (codes.includes(ONLY)) return;
  if (!codes.includes(NEED)) emit(stem, codes);
  const prefixes = codes.map((code) => rules[code]).filter((rule) => rule && rule.type === 'PFX');
  const suffixed = [];
  for (const code of codes) {
    const rule = rules[code];
    if (!rule || rule.type !== 'SFX') continue;
    for (const [form, more] of applied(stem, rule)) {
      emit(form, more);
      suffixed.push([form, rule.combineable, more]);
      for (const extra of more) {
        const second = rules[extra];
        if (!second || second.type !== 'SFX') continue;
        for (const [twice, last] of applied(form, second)) {
          emit(twice, last);
          if (rule.combineable && second.combineable) suffixed.push([twice, true, last]);
        }
      }
    }
  }
  for (const rule of prefixes) {
    for (const [form, more] of applied(stem, rule)) {
      emit(form, more);
      for (const extra of more) {
        const next = rules[extra];
        if (next && next.type === 'SFX') for (const [both, last] of applied(form, next)) emit(both, last);
      }
    }
    if (!rule.combineable) continue;
    for (const [form, combineable, more] of suffixed) {
      if (!combineable) continue;
      for (const [both, last] of applied(form, rule)) emit(both, [...more, ...last].filter((code) => code !== CIRCUM));
    }
  }
  for (const [form, , more] of suffixed) {
    for (const extra of more) {
      const rule = rules[extra];
      if (rule && rule.type === 'PFX') for (const [both, last] of applied(form, rule)) emit(both, last.filter((code) => code !== CIRCUM));
    }
  }
}

const rows = dic.split(/\r?\n/);
for (let i = 1; i < rows.length; i += 1) {
  let line = rows[i];
  if (!line || line.charCodeAt(0) === 9) continue;
  line = line.replace(/\\\//g, '\u0000');
  const cut = line.search(/[\s]/);
  const head = cut < 0 ? line : line.slice(0, cut);
  const slash = head.indexOf('/');
  const stem = (slash < 0 ? head : head.slice(0, slash)).replace(/\u0000/g, '/').trim();
  const codes = slash < 0 ? [] : parseCodes(flags, head.slice(slash + 1));
  if (stem && !stem.startsWith('#')) expand(stem, codes);
}

let compound = [];
if (/^COMPOUNDRULE/m.test(aff) && flags.FLAG !== 'long' && flags.FLAG !== 'num') {
  const full = nspell(aff, dic);
  compound = full.compoundRules.map((rule) => [`^(?:${rule.source})$`, rule.flags]).filter(([source]) => source.length < 400000);
}

const apostrophe = /^([^'\s]{1,8})'(.+)$/;
const counts = new Map();
for (const word of words) {
  const found = apostrophe.exec(word);
  if (found && words.has(found[2])) counts.set(found[1].toLowerCase(), (counts.get(found[1].toLowerCase()) || 0) + 1);
}
const elide = [...counts].filter(([, count]) => count >= 150).map(([prefix]) => prefix).sort();
const elided = new Set(elide);
for (const word of [...words]) {
  const found = apostrophe.exec(word);
  if (found && elided.has(found[1].toLowerCase()) && words.has(found[2])) words.delete(word);
}

const tried = (aff.match(/^TRY\s+(\S+)/m) || [])[1] || '';
const meta = {
  v: 2,
  try: [...new Set(tried)].join(''),
  rep: lines('REP').map(([from, to]) => [from.replace(/_/g, ' ').replace(/^\^|\$$/g, ''), to.replace(/_/g, ' ')]).filter(([from]) => from),
  iconv: lines('ICONV'),
  elide,
  forbid: [...forbid].filter((word) => !words.has(word)),
  keep: [...keep],
  compound,
  min: Number(flags.COMPOUNDMIN) || 3,
};
const encoded = [...words].map((word) => Buffer.from(word, 'utf8')).sort(Buffer.compare);
const parts = [Buffer.from(JSON.stringify(meta) + '\n', 'utf8')];
encoded.forEach((item) => parts.push(item, Buffer.from('\n')));
fs.writeFileSync(outPath + '.part', Buffer.concat(parts));
fs.renameSync(outPath + '.part', outPath);
process.stdout.write(JSON.stringify({ words: encoded.length, elide: elide.length, compound: compound.length }) + '\n');

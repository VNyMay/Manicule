const SMART_KEY = 'studio.smart';
const SMART_FRACTIONS = { '1/2': '\u00bd', '1/3': '\u2153', '2/3': '\u2154', '1/4': '\u00bc', '3/4': '\u00be' };
const SMART_SWAPS = [
  [/(?:\u2014|-)>$/, '\u2192'],
  [/\u2190>$/, '\u2194'],
  [/\u2190-$/, '\u2190'],
  [/<-$/, '\u2190'],
  [/\u2264>$/, '\u21d4'],
  [/\u2264=$/, '\u21d0'],
  [/=+>$/, '\u21d2'],
  [/<=$/, '\u2264'],
  [/>=$/, '\u2265'],
  [/!=$/, '\u2260'],
  [/\+-$/, '\u00b1'],
  [/~=$/, '\u2248'],
  [/<<$/, '\u00ab'],
  [/>>$/, '\u00bb'],
  [/--$/, '\u2014'],
  [/\.\.\.$/, '\u2026'],
  [/\(tm\)$/i, '\u2122'],
  [/\(c\)$/i, (match, before) => (/\([ab]\)/i.test(before) ? null : '\u00a9')],
  [/\(r\)$/i, (match, before) => (/\([pq]\)/i.test(before) ? null : '\u00ae')],
  [/(\d) x (\d)$/, (match) => `${match[1]} \u00d7 ${match[2]}`],
  [/(^|[\s(])(1\/2|1\/3|2\/3|1\/4|3\/4)([\s.,;:!?)])$/, (match) => `${match[1]}${SMART_FRACTIONS[match[2]]}${match[3]}`],
  [/(^|[\s([{\u2014\u00ab\u2018\u201c])"$/, (match) => `${match[1]}\u201c`],
  [/"$/, '\u201d'],
  [/(^|[\s([{\u2014\u00ab\u2018\u201c])'$/, (match) => `${match[1]}\u2018`],
  [/'$/, '\u2019'],
];

function flowSmartOn() {
  return localStorage.getItem(SMART_KEY) !== '0';
}

function flowSmartToggle() {
  const on = !flowSmartOn();
  localStorage.setItem(SMART_KEY, on ? '1' : '0');
  if (typeof toast === 'function') toast(on ? 'Smart symbols on' : 'Smart symbols off');
  return on;
}

function flowSmartSwap(swap, match, before, after = '') {
  if (!flowSmartOn()) return null;
  if (mathOpenAt(before + after, before.length)) return null;
  const word = before.split(/\s/).pop() || '';
  if (/:\/\/|^www\./i.test(word)) return null;
  return typeof swap === 'function' ? swap(match, before) : swap;
}

const FlowSmart = () => TT.Extension.create({
  name: 'flowSmart',
  addInputRules() {
    return SMART_SWAPS.map(([find, swap]) => new TT.InputRule({
      find,
      handler: ({ state, range, match }) => {
        const $from = state.doc.resolve(range.from);
        const before = $from.parent.textBetween(0, $from.parentOffset, undefined, '\ufffc');
        const after = $from.parent.textBetween($from.parentOffset, $from.parent.content.size, undefined, '\ufffc');
        const out = flowSmartSwap(swap, match, before, after);
        if (out === null || out === undefined) return null;
        state.tr.insertText(out, range.from, range.to);
        return undefined;
      },
    }));
  },
});

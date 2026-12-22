const BLANK_ART = {
  files: () => [
    h('i', { class: 'bk-doc bk-back' }, h('b'), h('b'), h('b')),
    h('i', { class: 'bk-doc bk-mid' }, h('b'), h('b'), h('b')),
    h('i', { class: 'bk-doc bk-front' }, h('em'), h('b'), h('b'), h('b')),
  ],
  check: () => [h('i', { class: 'bk-sheet' }, ...[0, 1, 2].map((n) => h('span', { class: 'bk-tick', style: `--n:${n}` }, h('u'), h('b'))))],
  proof: () => {
    const art = h('i', { class: 'bk-plot' });
    art.innerHTML = '<svg viewBox="0 0 120 64" preserveAspectRatio="none"><path class="bk-axis" d="M6 58H114"/><path class="bk-grow" d="M6 56C28 54 34 44 52 40S78 24 94 18 108 10 114 8"/></svg><span class="bk-pulse"></span>';
    return [art];
  },
  sources: () => [
    h('i', { class: 'bk-src bk-src-a' }, h('em'), h('b'), h('b')),
    h('i', { class: 'bk-src bk-src-b' }, h('em'), h('b'), h('b'), h('span', { class: 'bk-cite' })),
  ],
  inbox: () => [h('i', { class: 'bk-note bk-note-a' }, h('b'), h('b')), h('i', { class: 'bk-note bk-note-b' }, h('b'), h('b')), h('i', { class: 'bk-slot' })],
};

function blankArt(kind) {
  const make = BLANK_ART[kind] || BLANK_ART.files;
  return h('div', { class: `bk-art bk-${kind}`, 'aria-hidden': 'true' }, ...make());
}

function blankBlock(kind, text) {
  return h('div', { class: `bk-block bk-block-${kind}` }, blankArt(kind), text ? h('span', { class: 'bk-text', text }) : null);
}

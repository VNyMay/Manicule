window.deckReady = (async () => {
  await document.fonts.ready;
  await Promise.all([...document.images].map((img) => (img.complete ? null : new Promise((done) => { img.onload = done; img.onerror = done; }))));

  const over = (el) => el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1;
  const lastText = (el, mark) => {
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    let found = null;
    while (walk.nextNode()) if (walk.currentNode !== mark && walk.currentNode.textContent.trim()) found = walk.currentNode;
    return found;
  };
  const wordsIn = (el, mark) => el.textContent.replace(mark ? mark.textContent : '', '').trim().split(/\s+/).filter(Boolean).length;
  const clip = (el, test) => {
    if (!test()) return;
    const mark = document.createTextNode('…');
    el.append(mark);
    let guard = 600;
    while (test() && wordsIn(el, mark) > 1 && guard > 0) {
      guard -= 1;
      const node = lastText(el, mark);
      if (!node) break;
      const math = node.parentElement && node.parentElement.closest('.katex');
      if (math && math !== el && el.contains(math)) {
        math.remove();
      } else {
        const words = node.textContent.replace(/\s+$/, '').split(/(\s+)/);
        words.splice(-2, 2);
        node.textContent = words.join('');
        if (!node.textContent.trim()) node.remove();
      }
      const tail = lastText(el, mark);
      if (tail) tail.textContent = tail.textContent.replace(/[\s,;:.…-]+$/, '');
      el.querySelectorAll('em, i, strong, b, u, sub, sup, span:not(.katex *)').forEach((item) => {
        if (!item.textContent.trim() && !item.querySelector('img, svg')) item.remove();
      });
    }
  };
  const lines = (el) => Math.round(el.getBoundingClientRect().height / (parseFloat(getComputedStyle(el).lineHeight) || 1));
  const ratioOf = (img) => (img.naturalWidth || 4) / (img.naturalHeight || 3);
  const natural = (stage) => {
    if (stage.classList.contains('chart')) {
      const box = stage.querySelector('svg').viewBox.baseVal;
      return { w: box.width || 4, h: box.height || 3 };
    }
    if (stage.classList.contains('photos')) {
      return { w: [...stage.querySelectorAll('img')].reduce((sum, img) => sum + ratioOf(img), 0), h: 1 };
    }
    const item = stage.querySelector('.ess');
    const base = item.getBoundingClientRect();
    const edges = { l: Infinity, t: Infinity, r: -Infinity, b: -Infinity };
    item.querySelectorAll(':scope > * > *, :scope > :not(figure)').forEach((el) => {
      const box = el.getBoundingClientRect();
      if (!box.width || !box.height) return;
      edges.l = Math.min(edges.l, box.left);
      edges.t = Math.min(edges.t, box.top);
      edges.r = Math.max(edges.r, box.right);
      edges.b = Math.max(edges.b, box.bottom);
    });
    if (edges.l === Infinity) return { x: 0, y: 0, w: item.scrollWidth || 1, h: item.scrollHeight || 1 };
    return { x: edges.l - base.left, y: edges.t - base.top, w: edges.r - edges.l, h: edges.b - edges.t };
  };

  document.querySelectorAll('.slide.split').forEach((slide) => {
    const stage = slide.querySelector('.stage');
    if (!stage) return;
    const size = natural(stage);
    if (size.w / size.h > 3) slide.classList.replace('split', 'stack');
  });

  document.querySelectorAll('.one').forEach((line) => clip(line, () => over(line)));

  document.querySelectorAll('.hl, .statement').forEach((head) => {
    const cap = head.classList.contains('statement') ? 6 : 3;
    let hk = 1;
    while (lines(head) > cap && hk > 0.74) {
      hk -= 0.04;
      head.style.setProperty('--hk', hk.toFixed(3));
    }
    clip(head, () => lines(head) > cap);
  });

  document.querySelectorAll('.fit').forEach((col) => {
    const shrink = (floor) => {
      let k = 1;
      col.style.setProperty('--k', '1');
      while (over(col) && k > floor) {
        k -= 0.03;
        col.style.setProperty('--k', k.toFixed(3));
      }
    };
    const drops = [...col.querySelectorAll('.drop')].reverse().sort((a, b) => a.classList.contains('qt') - b.classList.contains('qt'));
    shrink(0.8);
    while (over(col) && drops.length) {
      const gone = drops.shift();
      const holder = gone.parentElement;
      gone.remove();
      if (holder.classList.contains('pts') && !holder.children.length) holder.remove();
      shrink(0.8);
    }
    shrink(0.64);
    col.querySelectorAll('.hl, .statement, .sub').forEach((head) => clip(head, () => over(col)));
  });

  document.querySelectorAll('.stage').forEach((stage) => {
    const room = stage.getBoundingClientRect();
    const pad = stage.classList.contains('card') ? 52 : 0;
    const width = Math.max(room.width - pad, 10);
    const height = Math.max(room.height - pad, 10);
    stage.style.flex = 'none';
    if (stage.classList.contains('chart')) {
      const svg = stage.querySelector('svg');
      const size = natural(stage);
      const s = Math.min(width / size.w, height / size.h);
      svg.style.width = `${size.w * s}px`;
      svg.style.height = `${size.h * s}px`;
      stage.style.width = `${size.w * s}px`;
      stage.style.height = `${size.h * s}px`;
    } else if (stage.classList.contains('photos')) {
      const frames = [...stage.querySelectorAll('.pf')];
      const ratios = frames.map((frame) => ratioOf(frame.querySelector('img')));
      const subs = frames.map((frame) => frame.querySelector('.psub'));
      const below = Math.max(0, ...subs.map((sub) => (sub ? sub.getBoundingClientRect().height + 10 : 0)));
      const gap = 18 * (frames.length - 1);
      const tall = Math.min((width - gap) / ratios.reduce((sum, value) => sum + value, 0), height - below);
      frames.forEach((frame, index) => {
        const img = frame.querySelector('img');
        img.style.width = `${Math.floor(tall * ratios[index])}px`;
        img.style.height = `${Math.floor(tall)}px`;
        frame.style.flex = 'none';
        frame.style.width = `${Math.floor(tall * ratios[index])}px`;
      });
      stage.style.width = `${frames.reduce((sum, frame) => sum + parseFloat(frame.style.width), 0) + gap}px`;
      stage.style.height = `${tall + below}px`;
    } else {
      const item = stage.querySelector('.ess');
      const size = natural(stage);
      const s = Math.min(width / size.w, height / size.h, 1.8);
      item.style.transform = `translate(${-size.x * s}px, ${-size.y * s}px) scale(${s})`;
      stage.style.width = `${size.w * s + pad}px`;
      stage.style.height = `${size.h * s + pad}px`;
    }
    stage.style.alignSelf = 'flex-start';
  });

  document.querySelectorAll('.vlab, .psub').forEach((line) => clip(line, () => over(line)));

  const problems = [];
  document.querySelectorAll('.slide').forEach((slide, index) => {
    const frame = slide.getBoundingClientRect();
    const name = `slide ${index + 1}`;
    if (over(slide)) problems.push(`${name}: content is larger than the slide`);
    slide.querySelectorAll('.fit, .one').forEach((el) => {
      if (over(el)) problems.push(`${name}: ${el.className} overflows: ${el.textContent.trim().slice(0, 60)}`);
    });
    slide.querySelectorAll('.kick, .hl, .statement, .lead, li, .q, .who, .sub, .by, .ref, .vlab, .vsrc, .psub, .foot span, .stage, .ess').forEach((el) => {
      const box = el.getBoundingClientRect();
      if (!box.width && !box.height) return;
      const holder = el.parentElement.closest('.fit, .stage, .vis');
      const room = holder ? holder.getBoundingClientRect() : frame;
      const slack = el.classList.contains('ess') ? 2 : 1;
      const outside = (outer) => box.left < outer.left - slack || box.right > outer.right + slack || box.top < outer.top - slack || box.bottom > outer.bottom + slack;
      if (outside(room) || outside(frame)) problems.push(`${name}: ${el.className || el.tagName.toLowerCase()} spills out: ${el.textContent.trim().slice(0, 60)}`);
    });
  });
  return problems;
})();

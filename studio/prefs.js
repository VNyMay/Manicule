(() => {
  const STAMP = 'studio.prefs-changed';
  const saved = window.SAVED_PREFS || {};
  const newer = (Number(saved[STAMP]) || 0) >= (Number(localStorage.getItem(STAMP)) || 0);
  if (newer) Object.keys(saved).forEach((key) => localStorage.setItem(key, saved[key]));
  const set = Storage.prototype.setItem;
  const remove = Storage.prototype.removeItem;
  let timer = 0;
  const send = () => {
    timer = 0;
    const out = {};
    for (let i = 0; i < localStorage.length; i += 1) {
      const key = localStorage.key(i);
      if (key.startsWith('studio.')) out[key] = localStorage.getItem(key);
    }
    fetch('/api/prefs', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(out), keepalive: true }).catch(() => null);
  };
  const push = () => {
    clearTimeout(timer);
    timer = setTimeout(send, 250);
  };
  const flush = () => {
    if (!timer) return;
    clearTimeout(timer);
    send();
  };
  window.addEventListener('pagehide', flush);
  window.addEventListener('beforeunload', flush);
  const changed = () => {
    set.call(localStorage, STAMP, String(Math.max(Date.now(), (Number(localStorage.getItem(STAMP)) || 0) + 1)));
    push();
  };
  Storage.prototype.setItem = function (key, value) {
    set.call(this, key, value);
    if (this === localStorage && String(key).startsWith('studio.') && key !== STAMP) changed();
  };
  Storage.prototype.removeItem = function (key) {
    remove.call(this, key);
    if (this === localStorage && String(key).startsWith('studio.') && key !== STAMP) changed();
  };
  if (!newer || Object.keys(saved).length === 0) push();
})();

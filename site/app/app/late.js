(() => {
  const baseExport = window.exportAs;
  const ROUTES = { docx: '/api/export_docx', slides: '/api/export_slides' };
  const MAKING = { docx: 'Making your Word file…', slides: 'Making your slides…' };
  window.exportAs = async function (kind) {
    if (!window.MANICULE_IPAD || !['pdf', 'docx', 'slides'].includes(kind)) return baseExport(kind);
    if (S.busyExport) return;
    const blocking = !S.dirty && S.issues.filter((item) => item.level === 'error').length;
    if (blocking) {
      toast(`Fix ${blocking === 1 ? 'this problem' : `these ${blocking} problems`} first, then export again.`, true, [{ label: 'Show me', run: () => checkOpen() }]);
      return;
    }
    const { api, engine } = window.MANICULE_IPAD;
    S.busyExport = true;
    exportBusy(true);
    setStatus('busy');
    if (kind !== 'pdf') toast(MAKING[kind]);
    try {
      await settle();
      let answer;
      if (kind === 'pdf') answer = await engine.print({ path: api.state().path, store: api.store }).catch((error) => ({ error: String(error) }));
      else {
        const body = kind === 'slides' && typeof SHAPE !== 'undefined' ? { path: S.path, theme: SHAPE.theme, density: SHAPE.density } : {};
        answer = (await api.call(ROUTES[kind], body).catch((error) => ({ error: String(error) }))) || { error: 'Could not export' };
      }
      setStatus(answer.problems ? 'bad' : 'ok');
      if (answer.error) {
        toast(String(answer.error).replace(/^\w+: /, ''), true, answer.problems ? [{ label: 'Show me', run: () => checkOpen() }] : []);
        return;
      }
      if (answer.name) {
        const copied = await api.call('/api/copy_export', { name: answer.name, path: answer.name, kind }).catch((error) => ({ error: String(error) }));
        if (copied.error) toast(String(copied.error).replace(/^\w+: /, ''), true);
        else toast(answer.name, 'ok', [{ label: 'Share', run: () => api.call('/api/copy_export', { name: answer.name, path: answer.name, kind }) }]);
      }
    } finally {
      S.busyExport = false;
      exportBusy(false);
    }
  };
})();

document.addEventListener('DOMContentLoaded', () => {
  if (typeof fitScale !== 'function' || typeof phoneOn !== 'function' || typeof zoomRound !== 'function') return;
  const baseFit = fitScale;
  fitScale = function () {
    const scroll = document.getElementById('scroll');
    if (!phoneOn() || !scroll) return baseFit.apply(this, arguments);
    const style = getComputedStyle(scroll);
    const inset = parseFloat(style.paddingLeft) + parseFloat(style.paddingRight);
    if (!inset) return baseFit.apply(this, arguments);
    const page = typeof S !== 'undefined' && S.pages.length ? S.pages[0] : { w: 595 };
    return Math.max(0.3, Math.min(1.6, zoomRound((scroll.clientWidth - inset - 20) / page.w)));
  };
});

(() => {
  const style = document.createElement('style');
  style.id = 'ipad-paged-notes';
  style.textContent = '.flow-sheet.paged .fb[data-kind="notedef"]{height:0!important;min-height:0!important;margin:0!important;padding:0!important;border:0!important;overflow:hidden!important;opacity:0}';
  document.head.append(style);
})();

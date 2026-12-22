const FILE_ART_TONES = {
  pdf: { band: '#e0353b', ink: '#b3262b', fold: '#ffd3d4', label: 'PDF', size: 9 },
  docx: { band: '#2563eb', ink: '#1d4fc4', fold: '#d3e1ff', label: 'DOCX', size: 7.4 },
  manicule: { band: '#4651b8', ink: '#343e9a', fold: '#dcdff7', label: '', size: 0 },
};

const FILE_ART_KINDS = { pdf: 'pdf', docx: 'docx', doc: 'docx', manicule: 'manicule', eb: 'manicule', sealed: 'manicule', map: 'map' };

function fileArtKind(ext) {
  return FILE_ART_KINDS[String(ext || '').toLowerCase().replace(/^\./, '')] || '';
}

function fileArtSheet(tone) {
  const face = `<path d="M10 3.5h14.2L32.5 11.8V34.5a2.5 2.5 0 0 1-2.5 2.5H10a2.5 2.5 0 0 1-2.5-2.5V6A2.5 2.5 0 0 1 10 3.5Z" fill="#ffffff" stroke="${tone.ink}" stroke-width="1.5" stroke-linejoin="round"/>`;
  const fold = `<path d="M24.2 3.5v6.3a2 2 0 0 0 2 2h6.3" fill="${tone.fold}" stroke="${tone.ink}" stroke-width="1.5" stroke-linejoin="round"/>`;
  const shade = `<path d="M8.25 30.5h23.5v4a2.5 2.5 0 0 1-2.5 2.5h-18.5a2.5 2.5 0 0 1-2.5-2.5Z" fill="${tone.fold}" opacity=".7"/>`;
  return face + shade + fold;
}

function fileArtLines(tone, top, count) {
  return Array.from({ length: count }, (_, i) => `<path d="M12 ${top + i * 3.6}h${i === count - 1 ? 9 : 14}" stroke="${tone.ink}" stroke-width="1.5" stroke-linecap="round" opacity=".38"/>`).join('');
}

function fileArtBand(tone) {
  return `<rect x="3.5" y="18.5" width="25.5" height="10.5" rx="2.6" fill="${tone.band}"/><rect x="3.5" y="18.5" width="25.5" height="10.5" rx="2.6" fill="none" stroke="${tone.ink}" stroke-width="1"/><text x="16.25" y="26.55" text-anchor="middle" fill="#ffffff" font-family="'Segoe UI', system-ui, sans-serif" font-size="${tone.size}" font-weight="800" letter-spacing=".2">${tone.label}</text>`;
}

function fileArtSeal() {
  return '<circle cx="28.5" cy="29.5" r="8.4" fill="#f5b300" stroke="#9a6a00" stroke-width="1.5"/><circle cx="28.5" cy="29.5" r="5.6" fill="none" stroke="#ffffff" stroke-width="1" opacity=".55"/><path d="M25.3 29.7l2.2 2.2 4.3-4.6" fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>';
}

function fileArtMap() {
  const ink = '#0a7d5d';
  const card = (x, y, solid) => `<rect x="${x}" y="${y}" width="14" height="9.5" rx="2.6" fill="${solid ? '#10a37c' : '#e3f8ef'}" stroke="${ink}" stroke-width="1.5"/><path d="M${x + 3.5} ${y + 3.6}h${solid ? 7 : 6.5}" stroke="${solid ? '#ffffff' : ink}" stroke-width="1.5" stroke-linecap="round" opacity="${solid ? '.85' : '.45'}"/>`;
  return `<path d="M20 14.5v4.5M20 19c0 0-8.5 0-8.5 5.5M20 19c0 0 8.5 0 8.5 5.5" fill="none" stroke="${ink}" stroke-width="1.5" stroke-linecap="round"/>${card(13, 5, true)}${card(4.5, 24.5, false)}${card(21.5, 24.5, false)}`;
}

function fileArt(kind, size = 36) {
  const key = FILE_ART_KINDS[kind] || kind;
  const open = `<svg class="file-art file-art-${key}" viewBox="0 0 40 40" width="${size}" height="${size}" aria-hidden="true" focusable="false">`;
  if (key === 'map') return `${open}${fileArtMap()}</svg>`;
  const tone = FILE_ART_TONES[key];
  if (!tone) return '';
  if (key === 'manicule') return `${open}${fileArtSheet(tone)}${fileArtLines(tone, 11.5, 3)}${fileArtSeal()}</svg>`;
  return `${open}${fileArtSheet(tone)}${fileArtLines(tone, 10.5, 2)}${fileArtBand(tone)}</svg>`;
}

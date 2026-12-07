/**
 * Hand-built inline SVG charts for the generated site (no chart library). Colors come from the page's tokens
 * (var(--c1) …), so one chart reads in both themes. Every bar carries its own label: no legend lookups, no axis
 * guessing. Each chart is role="img" with a title a screen reader can read.
 */
const esc = (s: unknown) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const fmt = (n: number) => n.toLocaleString('en-US');

export type Bar = { label: string; value: number; note?: string; color?: string };

/** Horizontal bars with the name on the left and the figure at the end of each bar. */
export function hbars(title: string, bars: Bar[], opts: { unit?: string; width?: number; rowH?: number; left?: number; fs?: number } = {}): string {
  const W = opts.width ?? 640, rowH = opts.rowH ?? 34, left = opts.left ?? 190, fs = opts.fs ?? 14, right = 120;
  const max = Math.max(...bars.map((b) => b.value), 1), H = bars.length * rowH + 8, plot = W - left - right;
  const rows = bars.map((b, i) => {
    const y = i * rowH + 6, w = Math.max(2, (b.value / max) * plot);
    return `<text x="${left - 10}" y="${y + rowH / 2 + 1}" text-anchor="end" dominant-baseline="middle" font-size="${fs}">${esc(b.label)}</text>` +
      `<rect x="${left}" y="${y + 4}" width="${w.toFixed(1)}" height="${rowH - 12}" rx="4" fill="${b.color ?? 'var(--c1)'}"/>` +
      `<text class="v" x="${(left + w + 8).toFixed(1)}" y="${y + rowH / 2 + 1}" dominant-baseline="middle" font-size="${fs + 1}">${fmt(b.value)}${opts.unit ? ' ' + esc(opts.unit) : ''}${b.note ? `<tspan font-weight="400" fill="var(--muted)"> · ${esc(b.note)}</tspan>` : ''}</text>`;
  }).join('');
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(title)}"><title>${esc(title)}</title><line class="ax" x1="${left}" y1="2" x2="${left}" y2="${H - 2}"/>${rows}</svg>`;
}

export type Stack = { label: string; parts: { value: number; color: string }[]; note?: string };
/** Horizontal stacked bars (for example build time and review time per story), total at the end. */
export function stacked(title: string, rows: Stack[], opts: { unit?: string; width?: number; rowH?: number; left?: number; fs?: number } = {}): string {
  const W = opts.width ?? 640, rowH = opts.rowH ?? 30, left = opts.left ?? 70, fs = opts.fs ?? 14;
  const tot = (r: Stack) => r.parts.reduce((a, p) => a + p.value, 0);
  // Room on the right for the longest end label, so no label runs past the chart's edge.
  const right = Math.max(150, ...rows.map((r) => Math.ceil((`${fmt(tot(r))} ${opts.unit ?? ''}`.length + (r.note ? r.note.length + 3 : 0)) * fs * 0.56) + 12));
  const max = Math.max(...rows.map(tot), 1), H = rows.length * rowH + 8, plot = W - left - right;
  const body = rows.map((r, i) => {
    const y = i * rowH + 6; let x = left;
    const segs = r.parts.map((p) => { const w = (p.value / max) * plot; const s = `<rect x="${x.toFixed(1)}" y="${y + 4}" width="${Math.max(0, w - 1).toFixed(1)}" height="${rowH - 11}" rx="3" fill="${p.color}"/>`; x += w; return s; }).join('');
    return `<text x="${left - 10}" y="${y + rowH / 2 + 1}" text-anchor="end" dominant-baseline="middle" font-size="${fs}" class="v">${esc(r.label)}</text>${segs}` +
      `<text class="v" x="${(x + 8).toFixed(1)}" y="${y + rowH / 2 + 1}" dominant-baseline="middle" font-size="${fs}">${fmt(tot(r))}${opts.unit ? ' ' + esc(opts.unit) : ''}${r.note ? `<tspan font-weight="400" fill="var(--muted)"> · ${esc(r.note)}</tspan>` : ''}</text>`;
  }).join('');
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(title)}"><title>${esc(title)}</title><line class="ax" x1="${left}" y1="2" x2="${left}" y2="${H - 2}"/>${body}</svg>`;
}

export type Lane = { label: string; from: string; to: string; color?: string; note?: string };
export type Mark = { date: string; label: string; kind?: 'gate' | 'live' | 'next' };
const day = (d: string) => Math.round(Date.parse(d + 'T00:00:00Z') / 86400000);
const short = (d: string) => new Date(d + 'T00:00:00Z').toLocaleDateString('en-US', { day: 'numeric', month: 'short', timeZone: 'UTC' });

/** A timeline: one row per stage, a bar from its first to its last day of work, and a mark for each gate. */
export function timeline(title: string, lanes: Lane[], marks: Mark[], opts: { width?: number; rowH?: number; left?: number; fs?: number } = {}): string {
  const W = opts.width ?? 1100, rowH = opts.rowH ?? 34, left = opts.left ?? 190, fs = opts.fs ?? 14, top = 54, right = 24;
  const all = [...lanes.flatMap((l) => [l.from, l.to]), ...marks.map((m) => m.date)].map(day);
  const d0 = Math.min(...all) - 1, d1 = Math.max(...all) + 1, plot = W - left - right, ppd = plot / (d1 - d0);
  const x = (d: string) => left + (day(d) - d0) * ppd;
  const H = top + lanes.length * rowH + 16;
  let grid = '';
  for (let d = d0 + 1; d < d1; d++) {
    const date = new Date(d * 86400000).toISOString().slice(0, 10), gx = left + (d - d0) * ppd;
    const weekend = [0, 6].includes(new Date(d * 86400000).getUTCDay());
    if (weekend) grid += `<rect x="${gx.toFixed(1)}" y="${top - 6}" width="${ppd.toFixed(1)}" height="${H - top}" fill="var(--panel2)"/>`;
    if ((d - d0) % 2 === 1 || d1 - d0 < 14) grid += `<text x="${(gx + ppd / 2).toFixed(1)}" y="${H - 2}" text-anchor="middle" font-size="${fs - 3}" fill="var(--muted)">${esc(short(date))}</text>`;
  }
  const rows = lanes.map((l, i) => {
    const y = top + i * rowH, x1 = x(l.from), w = Math.max(ppd * 0.8, x(l.to) + ppd - x1 - 2);
    return `<text x="${left - 10}" y="${y + rowH / 2}" text-anchor="end" dominant-baseline="middle" font-size="${fs}" class="v">${esc(l.label)}</text>` +
      `<rect x="${(x1 + 1).toFixed(1)}" y="${y + 6}" width="${w.toFixed(1)}" height="${rowH - 13}" rx="5" fill="${l.color ?? 'var(--c1)'}"/>` +
      (l.note ? (w > l.note.length * fs * 0.56 + 16
        ? `<text x="${(x1 + 10).toFixed(1)}" y="${y + rowH / 2}" dominant-baseline="middle" font-size="${fs - 1}" style="fill:var(--panel);font-weight:700">${esc(l.note)}</text>`
        : `<text x="${(x1 + w + 8).toFixed(1)}" y="${y + rowH / 2}" dominant-baseline="middle" font-size="${fs - 1}" fill="var(--muted)" style="paint-order:stroke;stroke:var(--panel);stroke-width:5px">${esc(l.note)}</text>`) : '');
  }).join('');
  const ms = marks.map((m, i) => {
    const mx = x(m.date) + ppd / 2, col = m.kind === 'live' ? 'var(--green)' : m.kind === 'next' ? 'var(--c2)' : 'var(--c4)';
    const up = i % 2 === 0;
    return `<line x1="${mx.toFixed(1)}" y1="${top - 8}" x2="${mx.toFixed(1)}" y2="${H - 16}" stroke="${col}" stroke-width="2" ${m.kind === 'next' ? 'stroke-dasharray="5 4"' : ''}/>` +
      `<rect x="${(mx - 7).toFixed(1)}" y="${top - 22}" width="14" height="14" transform="rotate(45 ${mx.toFixed(1)} ${top - 15})" fill="${col}"/>` +
      `<text x="${mx.toFixed(1)}" y="${up ? 12 : 26}" text-anchor="middle" font-size="${fs - 1}" class="v">${esc(m.label)}</text>`;
  }).join('');
  return `<svg viewBox="0 0 ${W} ${H + 4}" role="img" aria-label="${esc(title)}"><title>${esc(title)}</title>${grid}<line class="ax" x1="${left}" y1="${top - 6}" x2="${left}" y2="${H - 14}"/>${ms}${rows}</svg>`;
}

/** A small ring: a share of a whole, with the figure in the middle. */
export function ring(title: string, part: number, whole: number, size = 120, color = 'var(--c1)'): string {
  const r = size / 2 - 9, c = 2 * Math.PI * r, f = whole ? part / whole : 0;
  return `<svg viewBox="0 0 ${size} ${size}" width="${size}" height="${size}" role="img" aria-label="${esc(title)}"><title>${esc(title)}</title>` +
    `<circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="var(--track)" stroke-width="12"/>` +
    `<circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="${color}" stroke-width="12" stroke-linecap="round" stroke-dasharray="${(c * f).toFixed(1)} ${c.toFixed(1)}" transform="rotate(-90 ${size / 2} ${size / 2})"/>` +
    `<text class="v" x="50%" y="50%" text-anchor="middle" dominant-baseline="central" font-size="${size * 0.23}">${part}/${whole}</text></svg>`;
}

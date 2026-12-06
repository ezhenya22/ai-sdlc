/**
 * Renders the repository's Markdown documents as pages (used by scripts/build-site.ts; ADR-004).
 * Each page gets: a table of contents from its own headings, an anchor on every heading, an anchor on every id the
 * document defines (a story heading, a criterion bullet, a table row whose first cell is an id), and a link from every
 * other mention of that id back to its definition. Links to other documents point at their rendered pages.
 */
import { existsSync, readFileSync } from 'node:fs';
import { marked, type Tokens } from 'marked';

export const ID_RX = /\b(?:REQ|ST|ADR|MS|DEP|CR|WS|RC|NL|RF|CF|PF|PM|WE|CC|BF|FH|Q|M|C|G)-\d{1,3}\b|\bAC-\d{2}\.\d{1,2}\b/g;
const esc = (s: string) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
export const slug = (s: string) => s.toLowerCase().replace(/<[^>]+>/g, '').replace(/&[a-z]+;/g, '').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 70);

export type Doc = { path: string; out: string; title: string; kicker: string; meta: [string, string][]; toc: { level: number; id: string; text: string }[]; html: string; ids: string[]; words: number };

/** `key: value` lines of the front matter (lists are skipped) and the body after it. */
export function frontMatter(src: string): { meta: Record<string, string>; body: string } {
  const m = src.match(/^---\n([\s\S]*?)\n---\n/);
  if (!m) return { meta: {}, body: src };
  const meta: Record<string, string> = {};
  for (const line of m[1].split('\n')) { const k = line.match(/^([a-z_]+):\s*(.+)$/); if (k) meta[k[1]] = k[2].replace(/^["']|["']$/g, ''); }
  return { meta, body: src.slice(m[0].length) };
}

/**
 * @param path   the Markdown file, from the repo root
 * @param out    the page it becomes, from the repo root
 * @param pages  Markdown path → rendered page path, for links between documents
 * @param repo   the GitHub address, for links to files that have no page
 */
export function renderDoc(path: string, out: string, kicker: string, pages: Record<string, string>, repo: string, source?: string): Doc {
  const { meta, body } = frontMatter(source ?? readFileSync(path, 'utf8'));
  const up = '../'.repeat(out.split('/').length - 1);
  const dir = path.includes('/') ? path.slice(0, path.lastIndexOf('/')) : '';
  const toc: Doc['toc'] = [];
  const seen = new Map<string, number>();
  const defined = new Set<string>();
  // an id that a heading defines belongs to that heading, not to an earlier table row that lists it
  const headingIds = new Set([...body.matchAll(/^#{2,4}\s+((?:ST|REQ|ADR|RC|CR|G|MS|DEP)-\d{1,3})\b/gm)].map((m) => m[1]));
  let title = '';
  const uniq = (id: string) => { const n = seen.get(id) ?? 0; seen.set(id, n + 1); return n ? `${id}-${n + 1}` : id; };
  const resolve = (href: string): string => {
    if (/^(https?:|mailto:|#)/.test(href)) return href;
    const [file, hash] = href.split('#');
    const norm = (p: string) => { const parts: string[] = []; for (const s of p.split('/')) { if (s === '..') parts.pop(); else if (s && s !== '.') parts.push(s); } return parts.join('/'); };
    const cands = [norm(file), norm(`${dir}/${file}`)];
    const fromRoot = cands.find((p) => p in pages) ?? cands.find((p) => existsSync(p)) ?? cands[0];
    if (fromRoot in pages) return up + pages[fromRoot] + (hash ? `#${hash}` : '');
    if (/\.(html|png|svg)$/.test(fromRoot)) return up + fromRoot + (hash ? `#${hash}` : '');
    return `${repo}/blob/main/${fromRoot}`;
  };

  const renderer = new marked.Renderer();
  renderer.heading = function ({ tokens, depth }: Tokens.Heading) {
    const inner = this.parser.parseInline(tokens);
    const text = inner.replace(/<[^>]+>/g, '');
    if (depth === 1 && !title) { title = text; return ''; }
    const own = text.match(/^((?:ST|REQ|ADR|RC|CR|G|MS|DEP)-\d{1,3})\b/)?.[1];
    const id = uniq(own && !defined.has(own) ? own : slug(text));
    if (own && id === own) defined.add(own);
    if (depth <= 3) toc.push({ level: depth, id, text });
    return `<h${depth} id="${id}"><a class="anchor" href="#${id}" aria-label="Link to this section">#</a>${inner}</h${depth}>\n`;
  };
  renderer.link = function ({ href, tokens }: Tokens.Link) { return `<a href="${esc(resolve(href))}">${this.parser.parseInline(tokens)}</a>`; };
  renderer.codespan = ({ text }: Tokens.Codespan) => {
    const t = text.replace(/&amp;/g, '&');
    if (/^[\w./-]+\.(md|html|yaml|json|jsonl|ts|tsx|sql|sh|py|css|yml)$/.test(t) && (t.includes('/') || t in pages)) return `<a class="file" href="${esc(resolve(t))}"><code>${text}</code></a>`;
    return `<code>${text}</code>`;
  };
  renderer.table = function (t: Tokens.Table) {
    const cell = (c: Tokens.TableCell) => this.parser.parseInline(c.tokens);
    const head = `<tr>${t.header.map((c) => `<th>${cell(c)}</th>`).join('')}</tr>`;
    const rows = t.rows.map((r) => {
      const first = cell(r[0]).replace(/<[^>]+>/g, '').trim();
      const own = first.match(new RegExp(`^(?:${ID_RX.source})$`)) && !defined.has(first) && !headingIds.has(first) ? first : '';
      if (own) defined.add(own);
      return `<tr${own ? ` id="${own}"` : ''}>${r.map((c, i) => `<td${i === 0 && own ? ' class="idc"' : ''}>${cell(c)}</td>`).join('')}</tr>`;
    }).join('\n');
    return `<div class="tw"><table>${head}\n${rows}</table></div>\n`;
  };
  renderer.listitem = function (item: Tokens.ListItem) {
    const inner = this.parser.parse(item.tokens);
    const own = inner.match(/^(?:<p>)?<strong>((?:AC-\d{2}\.\d{1,2})|(?:[A-Z]{1,3}-\d{1,3}))<\/strong>/)?.[1];
    if (own && !defined.has(own) && !headingIds.has(own)) { defined.add(own); return `<li id="${own}" class="def">${inner}</li>\n`; }
    return `<li>${inner}</li>\n`;
  };

  let html = marked.parse(body, { renderer, gfm: true, async: false }) as string;
  // every other mention of an id this document defines becomes a link to it (never inside a tag, a link or a heading)
  html = html.replace(/(<a\b[\s\S]*?<\/a>|<h[1-6]\b[\s\S]*?<\/h[1-6]>|<pre\b[\s\S]*?<\/pre>|<code\b[\s\S]*?<\/code>|<[^>]+>)|([^<]+)/g, (_m, tag, text) => {
    if (tag) return tag;
    return (text as string).replace(ID_RX, (id) => (defined.has(id) ? `<a class="idl" href="#${id}">${id}</a>` : id));
  });
  // an id's own definition should not link to itself
  html = html.replace(/(<(?:li|td)[^>]*?(?:id="[^"]+"[^>]*class="def"|class="idc")[^>]*>(?:<p>)?(?:<strong>)?)<a class="idl" href="#[^"]+">([^<]+)<\/a>/g, '$1$2');

  const m: [string, string][] = [];
  if (meta.version) m.push(['Version', meta.version]);
  if (meta.status) m.push(['Status', meta.status]);
  if (meta.approved_on) m.push(['Approved', meta.approved_on]);
  if (meta.owner) m.push(['Owner', meta.owner]);
  return { path, out, title: title || path, kicker, meta: m, toc, html, ids: [...defined], words: body.split(/\s+/).length };
}

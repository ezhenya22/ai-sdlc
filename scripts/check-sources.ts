/**
 * check-sources: every policy rule carries its source, or says it is a sample (CLAUDE.md "Policy provenance", ADR-006).
 *
 *   npx tsx scripts/check-sources.ts [--rules policy/rules.yaml] [--guidelines policy/guidelines.txt]
 *
 * A rule in policy/rules.yaml passes when it has an `id` and EITHER
 *   - `label: "SAMPLE: configurable, not Walmart policy"` (exactly these words), OR
 *   - `source_url` (http or https), a non-empty `section` and a non-empty `quote` found word for word in
 *     policy/guidelines.txt (the guidelines PDF's extracted text).
 * "Word for word" has one rule for layout and loosens nothing else: every run of spaces and line breaks counts as one
 * space, in the quote and in the text. Case, punctuation and apostrophes stay exact: a straight ' never matches a
 * curly ’ (G1 condition C3). A quote given on a SAMPLE rule is checked the same way.
 * Every failure names its rule. No rules file yet: passes with "0 rules".
 * Exit code: 0 pass · 1 a rule fails · 2 a file can't be read or parsed.
 */
import { existsSync, readFileSync } from 'node:fs';
import { parse } from 'yaml';

export const SAMPLE_LABEL = 'SAMPLE: configurable, not Walmart policy';

export type Finding = { rule: string; problem: string };
export type Result = { rules: number; sampled: number; sourced: number; findings: Finding[] };

export class InputError extends Error {}

export const normalizeSpace = (s: string) => s.replace(/\s+/g, ' ').trim();

function rulesOf(doc: unknown): unknown[] {
  if (doc == null) return [];
  if (Array.isArray(doc)) return doc;
  if (typeof doc === 'object' && 'rules' in (doc as Record<string, unknown>)) {
    const r = (doc as Record<string, unknown>).rules;
    if (r == null) return [];
    if (Array.isArray(r)) return r;
  }
  throw new InputError('the rules file must be a list of rules, or have a top-level `rules:` list');
}

const str = (v: unknown) => (typeof v === 'string' ? v.trim() : typeof v === 'number' ? String(v) : '');

export function checkRules(yamlText: string, guidelines: string | null): Result {
  let doc: unknown;
  try {
    doc = parse(yamlText);
  } catch (e) {
    throw new InputError(`the rules file is not valid YAML (${(e as Error).message.split('\n')[0]})`);
  }
  const rules = rulesOf(doc);
  const text = guidelines == null ? null : normalizeSpace(guidelines);
  const findings: Finding[] = [];
  const seen = new Map<string, number>();
  let sampled = 0;
  let sourced = 0;
  rules.forEach((raw, i) => {
    const r = (raw && typeof raw === 'object' ? raw : {}) as Record<string, unknown>;
    const id = str(r.id) || `rule #${i + 1} (no id)`;
    const add = (problem: string) => findings.push({ rule: id, problem });
    if (!str(r.id)) add('has no `id`');
    seen.set(id, (seen.get(id) ?? 0) + 1);
    if (seen.get(id) === 2) add('the id is used by more than one rule');

    const label = str(r.label);
    const quote = typeof r.quote === 'string' ? r.quote : '';
    const isSample = label === SAMPLE_LABEL;
    if (label && !isSample) add(`its label is not exactly "${SAMPLE_LABEL}"`);

    if (isSample) {
      sampled++;
    } else {
      const url = str(r.source_url);
      const missing = [
        !/^https?:\/\/\S+$/.test(url) && 'a `source_url` (http or https)',
        !str(r.section) && 'a `section`',
        !normalizeSpace(quote) && 'a `quote`',
      ].filter(Boolean);
      if (missing.length) {
        add(`has neither the SAMPLE label nor a source: missing ${missing.join(', ')}`);
        return;
      }
      sourced++;
    }
    if (normalizeSpace(quote)) {
      if (text == null) add('its quote can\'t be checked: policy/guidelines.txt does not exist');
      else if (!text.includes(normalizeSpace(quote))) add('its quote is not found word for word in policy/guidelines.txt');
    }
  });
  return { rules: rules.length, sampled, sourced, findings };
}

export function run(rulesPath: string, guidelinesPath: string): { code: number; out: string } {
  if (!existsSync(rulesPath)) {
    return { code: 0, out: `check-sources: 0 rules (${rulesPath} not written yet) · pass` };
  }
  let res: Result;
  try {
    const g = existsSync(guidelinesPath) ? readFileSync(guidelinesPath, 'utf8') : null;
    res = checkRules(readFileSync(rulesPath, 'utf8'), g);
  } catch (e) {
    const msg = e instanceof InputError ? e.message : `can't read it (${(e as Error).message})`;
    return { code: 2, out: `check-sources: ${rulesPath}: ${msg}` };
  }
  const head = `check-sources: ${res.rules} rules (${res.sourced} sourced, ${res.sampled} SAMPLE)`;
  if (!res.findings.length) return { code: 0, out: `${head} · pass` };
  const lines = res.findings.map((f) => `  FAIL ${f.rule}: ${f.problem}`);
  return { code: 1, out: [`${head} · ${res.findings.length} failing`, ...lines].join('\n') };
}

function arg(name: string, dflt: string) {
  const i = process.argv.indexOf(name);
  return i > 0 && process.argv[i + 1] ? process.argv[i + 1] : dflt;
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const { code, out } = run(arg('--rules', 'policy/rules.yaml'), arg('--guidelines', 'policy/guidelines.txt'));
  (code ? console.error : console.log)(out);
  process.exit(code);
}

import { describe, expect, test } from 'vitest';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { checkRules, run, SAMPLE_LABEL } from './check-sources';

// Invented guideline text for the fixtures: not quoted from any real policy.
const TEXT = 'Section 2. Air travel\nSeats in the front cabin may be booked when the\nlongest leg is over nine hours.\nIt’s the traveler’s job to book early.';
const sourced = (over: Record<string, string> = {}) => ({
  id: 'XX-01', source_url: 'https://example.com/guidelines.pdf', section: 'Air travel',
  quote: 'may be booked when the longest leg is over nine hours.', ...over,
});
const yaml = (rules: unknown[]) => JSON.stringify({ rules });

describe('check-sources', () => {
  test('a sourced rule whose quote is in the text passes, across a line break', () => {
    expect(checkRules(yaml([sourced()]), TEXT).findings).toEqual([]);
  });
  test('a rule labeled SAMPLE with the exact words passes with no source', () => {
    const r = checkRules(yaml([{ id: 'XX-02', label: SAMPLE_LABEL, value: 14 }]), null);
    expect(r).toMatchObject({ rules: 1, sampled: 1, findings: [] });
  });
  test('a rule with neither label nor source fails and names the rule', () => {
    const r = checkRules(yaml([{ id: 'XX-03', value: 9 }]), TEXT);
    expect(r.findings).toHaveLength(1);
    expect(r.findings[0].rule).toBe('XX-03');
    expect(r.findings[0].problem).toMatch(/neither the SAMPLE label nor a source/);
  });
  test.each([['source_url', 'not a url'], ['section', ''], ['quote', '   ']])('a missing or blank %s fails', (k, v) => {
    expect(checkRules(yaml([sourced({ [k]: v })]), TEXT).findings[0].rule).toBe('XX-01');
  });
  test('a quote changed by one character fails', () => {
    const r = checkRules(yaml([sourced({ quote: 'may be booked when the longest leg is over nine hour.' })]), TEXT);
    expect(r.findings[0].problem).toMatch(/not found word for word/);
  });
  test('a straight apostrophe does not match a curly one (G1 condition C3)', () => {
    const bad = checkRules(yaml([sourced({ quote: "It's the traveler's job" })]), TEXT);
    expect(bad.findings[0].problem).toMatch(/not found word for word/);
    expect(checkRules(yaml([sourced({ quote: 'It’s the traveler’s job' })]), TEXT).findings).toEqual([]);
  });
  test('case is not loosened', () => {
    expect(checkRules(yaml([sourced({ quote: 'MAY BE BOOKED' })]), TEXT).findings).toHaveLength(1);
  });
  test('a label that is close but not exact fails', () => {
    const r = checkRules(yaml([{ id: 'XX-04', label: 'SAMPLE' }]), TEXT);
    expect(r.findings.map((f) => f.problem).join(' ')).toMatch(/not exactly/);
  });
  test('a sourced rule fails when the guidelines text is missing', () => {
    expect(checkRules(yaml([sourced()]), null).findings[0].problem).toMatch(/guidelines.txt does not exist/);
  });
  test('a quote on a SAMPLE rule is still checked', () => {
    const r = checkRules(yaml([{ id: 'XX-05', label: SAMPLE_LABEL, quote: 'not in the text' }]), TEXT);
    expect(r.findings).toHaveLength(1);
  });
  test('duplicate ids and a missing id fail', () => {
    const r = checkRules(yaml([sourced(), sourced(), { label: SAMPLE_LABEL }]), TEXT);
    expect(r.findings.map((f) => f.rule)).toEqual(['XX-01', 'rule #3 (no id)']);
  });
  test('the CLI: no rules file passes with 0 rules; a failing rule exits 1; bad YAML exits 2', () => {
    const d = mkdtempSync(join(tmpdir(), 'cs-'));
    expect(run(join(d, 'rules.yaml'), join(d, 'g.txt'))).toEqual({ code: 0, out: expect.stringContaining('0 rules') });
    writeFileSync(join(d, 'g.txt'), TEXT);
    writeFileSync(join(d, 'rules.yaml'), 'rules:\n  - id: XX-09\n    value: 3\n');
    const r = run(join(d, 'rules.yaml'), join(d, 'g.txt'));
    expect(r.code).toBe(1);
    expect(r.out).toContain('FAIL XX-09');
    writeFileSync(join(d, 'rules.yaml'), 'rules: [unclosed');
    expect(run(join(d, 'rules.yaml'), join(d, 'g.txt')).code).toBe(2);
    writeFileSync(join(d, 'rules.yaml'), 'rules: 5');
    expect(run(join(d, 'rules.yaml'), join(d, 'g.txt')).code).toBe(2);
  });
});

// ST-04: the real rules file against the real guidelines text (ADR-006).
import { readFileSync as readReal } from 'node:fs';
import { parse as parseYaml, stringify as yamlOut } from 'yaml';
describe('ST-04 the build checks every policy rule', () => {
  test('AC-04.4 a rule with neither the SAMPLE label nor a source, a section and a quote found word for word fails the build and names the rule', () => {
    const real = readReal('policy/rules.yaml', 'utf8');
    const text = readReal('policy/guidelines.txt', 'utf8');
    expect(checkRules(real, text).findings).toEqual([]);                    // the real file passes today
    const doc = parseYaml(real) as { rules: Record<string, unknown>[] };
    const broken = doc.rules.map((r) => (r.id === 'PF-04' ? { id: 'PF-04', title: r.title } : r));
    const r1 = checkRules(yamlOut({ ...doc, rules: broken }), text);
    expect(r1.findings.map((f) => f.rule)).toEqual(['PF-04']);
    expect(r1.findings[0].problem).toMatch(/neither the SAMPLE label nor a source/);
    const oneChar = doc.rules.map((r) => (r.id === 'PF-01' ? { ...r, quote: String(r.quote).replace('9 hours', '8 hours') } : r));
    const r2 = checkRules(yamlOut({ ...doc, rules: oneChar }), text);
    expect(r2.findings).toEqual([{ rule: 'PF-01', problem: 'its quote is not found word for word in policy/guidelines.txt' }]);
  });
});

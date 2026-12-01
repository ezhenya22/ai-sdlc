import { describe, expect, test } from 'vitest';
import { readFileSync } from 'node:fs';
import { parse as parseYaml, stringify as yamlOut } from 'yaml';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { checkRules, run } from '../../../scripts/check-sources';

// ST-04: the real rules file against the real guidelines text (ADR-006). The build runs scripts/check-sources.ts on
// every push (.github/workflows/app.yml); this proves what that step does with an unsourced or altered rule.
describe('ST-04 the build checks every policy rule', () => {
  test('AC-04.4 a rule with neither the SAMPLE label nor a source, a section and a quote found word for word fails the build and names the rule', () => {
    const real = readFileSync('policy/rules.yaml', 'utf8');
    const text = readFileSync('policy/guidelines.txt', 'utf8');
    expect(checkRules(real, text).findings).toEqual([]);                    // the real file passes today
    const doc = parseYaml(real) as { rules: Record<string, unknown>[] };
    const broken = doc.rules.map((r) => (r.id === 'PF-04' ? { id: 'PF-04', title: r.title } : r));
    const r1 = checkRules(yamlOut({ ...doc, rules: broken }), text);
    expect(r1.findings.map((f) => f.rule)).toEqual(['PF-04']);
    expect(r1.findings[0].problem).toMatch(/neither the SAMPLE label nor a source/);
    const oneChar = doc.rules.map((r) => (r.id === 'PF-01' ? { ...r, quote: String(r.quote).replace('9 hours', '8 hours') } : r));
    const r2 = checkRules(yamlOut({ ...doc, rules: oneChar }), text);
    expect(r2.findings).toEqual([{ rule: 'PF-01', problem: 'its quote is not found word for word in policy/guidelines.txt' }]);

    // "the build fails": the CI step runs the same script, which exits 1 and names the rule (review J1)
    const d = mkdtempSync(join(tmpdir(), 'st04-'));
    writeFileSync(join(d, 'rules.yaml'), yamlOut({ ...doc, rules: broken }));
    const failed = run(join(d, 'rules.yaml'), 'policy/guidelines.txt');
    expect(failed.code).toBe(1);
    expect(failed.out).toContain('FAIL PF-04:');
    expect(run('policy/rules.yaml', 'policy/guidelines.txt').code).toBe(0);
  });
});

import { describe, expect, test } from 'vitest';
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { checkSeed } from '../../../scripts/check-seed';

// AC-09.6: the release check computes the seeded room's measures in the database and compares them with the values
// recorded with the seed (supabase/seed/expected.json); it fails and names the measure that differs.
describe('ST-09 the seed check', () => {
  test('AC-09.6 the release check passes on the recorded values, and fails naming the measure when one differs', async () => {
    const ok = await checkSeed('supabase/seed/expected.json');
    expect(ok.code).toBe(0);
    const d = mkdtempSync(join(tmpdir(), 'seed-'));
    const wrong = JSON.parse(readFileSync('supabase/seed/expected.json', 'utf8'));
    wrong['M-02'].shown = '85%';
    writeFileSync(join(d, 'expected.json'), JSON.stringify(wrong));
    const bad = await checkSeed(join(d, 'expected.json'));
    expect(bad.code).toBe(1);
    expect(bad.out).toContain('FAIL M-02');
    expect(bad.out).not.toContain('FAIL M-01');
  }, 60000);
});

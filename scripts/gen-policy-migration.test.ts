import { describe, expect, test } from 'vitest';
import { readFileSync, readdirSync } from 'node:fs';
import { generate, latestPolicyMigration } from './gen-policy-migration';

// ADR-006 step 4: the policy_rules table is written by a generated migration, and a stale one fails the build.
describe('ST-04 the policy_rules migration is generated from policy/rules.yaml', () => {
  test('the newest generated migration is exactly what policy/rules.yaml gives today', () => {
    const latest = latestPolicyMigration(readdirSync('supabase/migrations'));
    expect(latest, 'no generated policy_rules migration: run npx tsx scripts/gen-policy-migration.ts').toBeTruthy();
    const want = generate(readFileSync('policy/rules.yaml', 'utf8'));
    expect(readFileSync(`supabase/migrations/${latest}`, 'utf8')).toBe(want.sql);
    expect(latest).toContain(want.hash);
  });
  test('a rules file changed by one character gives a different migration', () => {
    const yaml = readFileSync('policy/rules.yaml', 'utf8');
    expect(generate(yaml.replace('Air Travel', 'Air travel')).hash).not.toBe(generate(yaml).hash);
  });
});

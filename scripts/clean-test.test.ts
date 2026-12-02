import { describe, expect, it } from 'vitest';
import { cutoffMinutes, LIVE_REF, refuseTarget } from './clean-test';

describe('clean-test (ADR-010: the TEST project is emptied, the live one never)', () => {
  it('refuses a missing connection string', () => {
    expect(refuseTarget(undefined)).toMatch(/not set/);
  });
  it('refuses a connection string that names the live project', () => {
    expect(refuseTarget(`postgresql://postgres.${LIVE_REF}:x@aws-0-us-east-2.pooler.supabase.com:5432/postgres`)).toMatch(/live project/);
  });
  it('accepts another project', () => {
    expect(refuseTarget('postgresql://postgres.abcdefghijklmnopqrst:x@aws-0-us-east-2.pooler.supabase.com:5432/postgres')).toBeNull();
  });
  it('keeps anything younger than 2 hours by default, and never less than 30 minutes', () => {
    expect(cutoffMinutes(['node', 'clean-test.ts'])).toBe(120);
    expect(cutoffMinutes(['node', 'clean-test.ts', '--older-than-minutes', '45'])).toBe(45);
    expect(() => cutoffMinutes(['node', 'clean-test.ts', '--older-than-minutes', '5'])).toThrow(/30 or more/);
  });
});

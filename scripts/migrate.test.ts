import { describe, expect, test } from 'vitest';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { migrationFiles, plan, sha256 } from './migrate';

describe('migrate', () => {
  test('files are taken in name order, and only names shaped like a migration', () => {
    const d = mkdtempSync(join(tmpdir(), 'mig-'));
    for (const f of ['20261201000000_b.sql', '20261130000000_a.sql', 'notes.sql', '2026_bad.sql', '20261130000000_a.sql.bak']) writeFileSync(join(d, f), '');
    expect(migrationFiles(d)).toEqual(['20261130000000_a.sql', '20261201000000_b.sql']);
    expect(migrationFiles(join(d, 'missing'))).toEqual([]);
  });
  test('an applied file with the same content is skipped, a new one is pending, a changed one is refused', () => {
    const files = [{ name: 'a', sha256: sha256('x') }, { name: 'b', sha256: sha256('y') }, { name: 'c', sha256: sha256('z') }];
    const p = plan(files, [{ name: 'a', sha256: sha256('x') }, { name: 'c', sha256: sha256('old') }]);
    expect(p).toEqual({ pending: ['b'], skipped: ['a'], changed: ['c'] });
  });
});

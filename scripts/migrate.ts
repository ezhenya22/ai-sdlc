/**
 * migrate: apply supabase/migrations/*.sql, in file-name order, to the database named by an environment variable.
 *
 *   npx tsx scripts/migrate.ts [--env SUPABASE_TEST_DB_URL] [--dry-run]
 *
 * Default target is the TEST project (ADR-010). The live project is migrated only at the deploy step, on the owner's
 * word, by naming its variable explicitly. The connection string is read from the environment and never printed.
 * Each file runs in its own transaction and is recorded in ops.applied_migrations with its SHA-256; a file already
 * applied is skipped, and an applied file whose content changed is refused (write a new migration instead).
 * No migration files: nothing to do, exit 0, whether or not the variable is set.
 * Exit code: 0 applied or nothing to do · 1 a migration failed or an applied file changed · 2 setup problem.
 */
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';

export type Applied = { name: string; sha256: string };
export type Plan = { pending: string[]; skipped: string[]; changed: string[] };

export const sha256 = (s: string) => createHash('sha256').update(s).digest('hex');

export function migrationFiles(dir: string): string[] {
  if (!existsSync(dir)) return [];
  return readdirSync(dir).filter((f) => /^\d{14}_[a-z0-9_]+\.sql$/.test(f)).sort();
}

export function plan(files: { name: string; sha256: string }[], applied: Applied[]): Plan {
  const done = new Map(applied.map((a) => [a.name, a.sha256]));
  const out: Plan = { pending: [], skipped: [], changed: [] };
  for (const f of files) {
    if (!done.has(f.name)) out.pending.push(f.name);
    else if (done.get(f.name) === f.sha256) out.skipped.push(f.name);
    else out.changed.push(f.name);
  }
  return out;
}

export const BOOKKEEPING = `
create schema if not exists ops;
revoke all on schema ops from public, anon, authenticated;
create table if not exists ops.applied_migrations (
  name text primary key, sha256 text not null, applied_at timestamptz not null default now());`;

async function main() {
  const i = process.argv.indexOf('--env');
  const envName = i > 0 ? process.argv[i + 1] : 'SUPABASE_TEST_DB_URL';
  const dir = 'supabase/migrations';
  const names = migrationFiles(dir);
  if (!names.length) return console.log('migrate: no migration files: nothing to do'), 0;
  const url = process.env[envName];
  if (!url) return console.error(`migrate: ${names.length} migration files, but ${envName} is not set`), 2;
  const files = names.map((name) => ({ name, sql: readFileSync(join(dir, name), 'utf8') })).map((f) => ({ ...f, sha256: sha256(f.sql) }));

  const { default: pg } = await import('pg');
  // Supabase requires TLS. Its certificate chain is not in Node's default store, so the test project is reached
  // encrypted without chain verification (demo data only, ADR-010). The live deploy must verify: see supabase/README.md.
  const client = new pg.Client({ connectionString: url.replace(/[?&]sslmode=[^&]*/, ''), ssl: { rejectUnauthorized: false } });
  await client.connect();
  try {
    await client.query(BOOKKEEPING);
    const applied = (await client.query<Applied>('select name, sha256 from ops.applied_migrations')).rows;
    const p = plan(files, applied);
    if (p.changed.length) {
      console.error(`migrate: already applied, and changed since: ${p.changed.join(', ')}. Write a new migration instead.`);
      return 1;
    }
    console.log(`migrate (${envName}): ${p.pending.length} to apply, ${p.skipped.length} already applied`);
    if (process.argv.includes('--dry-run')) { p.pending.forEach((n) => console.log(`  would apply ${n}`)); return 0; }
    for (const name of p.pending) {
      const f = files.find((x) => x.name === name)!;
      try {
        await client.query('begin');
        await client.query(f.sql);
        await client.query('insert into ops.applied_migrations (name, sha256) values ($1, $2)', [f.name, f.sha256]);
        await client.query('commit');
        console.log(`  applied ${name}`);
      } catch (e) {
        await client.query('rollback');
        console.error(`  FAILED ${name}: ${(e as Error).message}`);
        return 1;
      }
    }
    return 0;
  } finally {
    await client.end();
  }
}

if (import.meta.url === `file://${process.argv[1]}`) {
  main().then((code) => process.exit(code ?? 0), (e) => { console.error(`migrate: ${(e as Error).message}`); process.exit(2); });
}

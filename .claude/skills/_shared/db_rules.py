#!/usr/bin/env python3
"""The database-write rules of ADR-009, as patterns one place owns: "a static app reads through row-level security and
writes only through one database function per action". build-story (its self-check) and review-code (its rule pass)
both read the code and the migrations through this file, so the maker and the checker can never disagree on what a
direct write is.

  direct_writes(js_text)        -> [{table, method, line}]   app or edge-function code that writes a table directly
  loose_write_calls(js_text)    -> [{method, line}]          an insert/update/upsert/delete call in a file that also
                                                             calls .from( and that direct_writes() did not match
                                                             (a stored query builder, a table in a variable)
  strip_js_comments(text)       -> text                      // and /* */ comments blanked, strings kept
  strip_sql_comments(text)      -> text                      -- and /* */ comments blanked (nested, as Postgres does)
  write_grants(sql)             -> [{kind, privileges, target, roles, line, text}]   guest roles allowed to write
                                                             (also `alter table … owner to <guest>`: the owner may do
                                                             anything, and `alter policy … to <guest>`: the policy's
                                                             command is not visible there, so it counts as a write)
  policies(sql)                 -> [{name, table, command, roles, line}]             FOR defaults to ALL, TO to public
  write_policies(sql)           -> the policies above whose command is not select and whose roles include a guest
  functions(sql)                -> [{schema, name, line}]    every CREATE [OR REPLACE] FUNCTION, lowercased
  created_tables(sql)           -> [{table, line}]           schema-qualified, lowercased ("public" when none)
  revoked(sql)                  -> {table or "*all*": {role: set of privileges}}
  tables_without_revoke(sqls)   -> [{table, missing}]        a created table whose insert, update and delete are not
                                                             revoked from anon and authenticated (Supabase grants ALL
                                                             on new tables in public to both by default)

Comments are blanked (replaced by spaces, line breaks kept) before any pattern runs, so a commented-out grant is not a
finding and a comment between `.from(…)` and `.insert(` does not hide one; line numbers stay true.
Patterns, not a parser: what they cannot see is listed in each skill's review_rules.md. Standard library only.
Runs under `python3 -I`.
"""
import sys
sys.dont_write_bytecode = True       # before any other import: no __pycache__ in the skills folder
import re

GUEST_ROLES = ('anon', 'authenticated', 'public')
WRITE_METHODS = ('insert', 'update', 'upsert', 'delete')
WRITE_PRIVILEGES = ('insert', 'update', 'delete', 'truncate', 'all')
MUST_REVOKE = ('insert', 'update', 'delete')
MUST_REVOKE_FROM = ('anon', 'authenticated')


def _line(text, pos):
    return text.count('\n', 0, pos) + 1


def _blank(s):
    return re.sub(r'[^\n]', ' ', s)


# ── comments ────────────────────────────────────────────────────────────────
def strip_js_comments(text):
    """`//` and `/* */` comments replaced by spaces (line breaks kept). Strings and template literals are kept, so a
    URL like 'https://x' is not cut. Regular-expression literals are not recognized: a `//` inside one is cut."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c in '\'"`':
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == '\\' else 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith('//', i):
            j = text.find('\n', i)
            j = n if j < 0 else j
            out.append(_blank(text[i:j]))
            i = j
        elif text.startswith('/*', i):
            j = text.find('*/', i + 2)
            j = n if j < 0 else j + 2
            out.append(_blank(text[i:j]))
            i = j
        else:
            out.append(c)
            i += 1
    return ''.join(out)


def strip_sql_comments(text):
    """`--` line comments and `/* */` block comments (nested, as in Postgres) replaced by spaces, line breaks kept.
    Single-quoted strings and double-quoted names are kept. Dollar-quoted bodies are scanned like code: a comment
    inside a function body is a comment."""
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c in '\'"':
            j = i + 1
            while j < n:
                if text[j] == c:
                    if j + 1 < n and text[j + 1] == c:      # '' or "" is an escaped quote
                        j += 2
                        continue
                    break
                j += 1
            out.append(text[i:j + 1])
            i = j + 1
        elif text.startswith('--', i):
            j = text.find('\n', i)
            j = n if j < 0 else j
            out.append(_blank(text[i:j]))
            i = j
        elif text.startswith('/*', i):
            depth, j = 1, i + 2
            while j < n and depth:
                if text.startswith('/*', j):
                    depth, j = depth + 1, j + 2
                elif text.startswith('*/', j):
                    depth, j = depth - 1, j + 2
                else:
                    j += 1
            out.append(_blank(text[i:j]))
            i = j
        else:
            out.append(c)
            i += 1
    return ''.join(out)


# ── app code: supabase-js writes ────────────────────────────────────────────
_DOT = r'(?:\?\.|\.)'                                   # . or ?.
_GENERIC = r'(?:<[^<>()]*(?:<[^<>()]*>[^<>()]*)*>\s*)?'   # .from<Trip>( · .insert<Row>(
_METHOD_NAME = r'(?P<m>insert|update|upsert|delete)'
_BRACKET = (r'(?:\?\.)?\s*\[\s*(?P<q>[\'"`])(?P<mb>insert|update|upsert|delete)(?P=q)\s*(?:as\s+const\s*)?\]'
            r'\s*(?:\?\.)?\s*\(')
DIRECT_WRITE = re.compile(
    _DOT + r'\s*from\s*' + _GENERIC + r'\(\s*(?P<arg>[^()]*?)\s*\)\s*'
    r'(?:' + _DOT + r'\s*' + _METHOD_NAME + r'\s*' + _GENERIC + r'(?:\?\.\s*)?\(|' + _BRACKET + r')', re.S)
"""A direct table write: `.from(<table>)` then `.insert(` / `.update(` / `.upsert(` / `.delete(`, with `?.`, a
generic on either call (`.from<Trip>('trips')`), a bracket call (`['insert']`, `['insert' as const]`), any
whitespace or line breaks between them (run it on text from strip_js_comments(), so comments between the calls are
gone). The table may be a string, a template literal, `'x' as const` or a variable."""
WRITE_CALL = re.compile(r'(?:' + _DOT + r'\s*' + _METHOD_NAME + r'\s*' + _GENERIC + r'(?:\?\.\s*)?\(|' + _BRACKET + ')',
                        re.S)
"""Any call of a write method, dotted or bracketed: the wider net for loose_write_calls()."""
FROM_CALL = re.compile(_DOT + r'\s*from\s*' + _GENERIC + r'\(', re.S)
_TABLE_NAME = re.compile(r'^\s*([\'"`])([^\'"`]+)\1(?:\s+as\s+const)?\s*$')


def _table_of(arg):
    m = _TABLE_NAME.match(arg)
    return m.group(2) if m else f'(not a literal: {" ".join(arg.split())[:40]})'


def direct_writes(js_text):
    """[{table, method, line}] for every direct table write in JavaScript or TypeScript source."""
    text = strip_js_comments(js_text)
    return [{'table': _table_of(m.group('arg')), 'method': m.group('m') or m.group('mb'), 'line': _line(text, m.start())}
            for m in DIRECT_WRITE.finditer(text)]


def loose_write_calls(js_text):
    """[{method, line}]: write-method calls in a file that also calls `.from(`, not part of a direct_writes() match.
    A query builder kept in a variable (`const q = db.from('trips'); q.insert(…)`) reaches here. A Map's `.delete(`
    does too, which is why a skill grades this a Check, not a Fix."""
    text = strip_js_comments(js_text)
    if not FROM_CALL.search(text):
        return []
    covered = [(m.start(), m.end()) for m in DIRECT_WRITE.finditer(text)]
    out = []
    for m in WRITE_CALL.finditer(text):
        if any(a <= m.start() < b for a, b in covered):
            continue
        out.append({'method': m.group('m') or m.group('mb'), 'line': _line(text, m.start())})
    return out


# ── SQL: names ──────────────────────────────────────────────────────────────
_IDENT = r'(?:"[^"]+"|[A-Za-z_][\w$]*)'
_QNAME = _IDENT + r'(?:\s*\.\s*' + _IDENT + r')?'


def norm_name(name, default_schema='public'):
    """`"Public"."Trips"` → public.trips · `trips` → public.trips. Quoted names keep their case in Postgres; this
    lowercases them anyway, which only matters for a schema with two names differing by case."""
    parts = [p.strip().strip('"').lower() for p in re.split(r'\s*\.\s*', name.strip())]
    return '.'.join(parts) if len(parts) == 2 else f'{default_schema}.{parts[0]}'


def _roles(text):
    return [r.strip().strip('"').lower() for r in re.split(r'\s*,\s*', text.strip()) if r.strip()]


def _guests(roles):
    return [r for r in roles if r in GUEST_ROLES]


# ── SQL: grants ─────────────────────────────────────────────────────────────
GRANT_ON = re.compile(r'\bgrant\s+(?P<privs>[^;]+?)\s+on\s+(?P<target>[^;]+?)\s+to\s+(?P<roles>[^;]+?)'
                      r'(?:\s+with\s+grant\s+option|\s+granted\s+by\s+\S+)?\s*(?:;|\Z)', re.I | re.S)
DEFAULT_PRIVS = re.compile(r'\balter\s+default\s+privileges\b(?P<scope>[^;]*?)\bgrant\s+(?P<privs>[^;]+?)\s+on\s+'
                           r'(?P<objects>tables|sequences|functions|routines|types|schemas)\s+to\s+(?P<roles>[^;]+?)'
                           r'(?:\s+with\s+grant\s+option)?\s*(?:;|\Z)', re.I | re.S)
ALTER_OWNER = re.compile(r'\balter\s+(?:table|view|materialized\s+view|schema)\s+(?:if\s+exists\s+)?(?:only\s+)?'
                         r'(?P<target>' + _QNAME + r')\s+owner\s+to\s+(?P<roles>' + _IDENT + r')\s*(?:;|\Z)', re.I | re.S)
ALTER_POLICY_TO = re.compile(r'\balter\s+policy\s+(?P<name>' + _IDENT + r')\s+on\s+(?P<target>' + _QNAME + r')'
                             r'(?:\s+rename\s+to\s+\S+)?\s+to\s+(?P<roles>[^;]+?)(?=\s+using\b|\s+with\s+check\b|\s*;|\Z)',
                             re.I | re.S)
GRANT_ROLE = re.compile(r'\bgrant\s+(?P<granted>' + _IDENT + r'(?:\s*,\s*' + _IDENT + r')*)\s+to\s+(?P<roles>[^;]+?)'
                        r'(?:\s+with\s+(?:admin|inherit|set)\s+\w+)?\s*(?:;|\Z)', re.I | re.S)
_NOT_TABLE_TARGET = re.compile(r'^\s*(?:function|functions|procedure|routine|all\s+(?:functions|procedures|routines|'
                               r'sequences)\s+in\s+schema|schema|sequence|database|language|large\s+object|'
                               r'tablespace|type|domain|foreign)\b', re.I)
_PRIV_WORDS = {'select', 'insert', 'update', 'delete', 'truncate', 'references', 'trigger', 'all', 'privileges',
               'usage', 'execute', 'create', 'connect', 'temporary', 'temp', 'maintain'}


def _write_privs(privs):
    words = [w.lower() for w in re.findall(r'[A-Za-z_]+', re.sub(r'\([^)]*\)', ' ', privs))]
    return sorted({w for w in words if w in WRITE_PRIVILEGES})


def write_grants(sql):
    """Every statement that lets anon, authenticated or public write a table, in five kinds:
    `table` (GRANT INSERT|UPDATE|DELETE|TRUNCATE|ALL [PRIVILEGES] ON [TABLE] x | ALL TABLES IN SCHEMA s TO …),
    `default` (ALTER DEFAULT PRIVILEGES … GRANT … ON TABLES TO …), `role` (GRANT some_role TO anon: the guest
    inherits whatever that role may do, so it is reported whatever the role holds), `owner` (ALTER TABLE … OWNER TO a
    guest: the owner bypasses grants and, unless forced, row-level security) and `policy` (ALTER POLICY … TO a guest:
    the command is set by CREATE POLICY, not visible here, so it is reported)."""
    text = strip_sql_comments(sql)
    out = []
    for m in DEFAULT_PRIVS.finditer(text):
        privs = _write_privs(m.group('privs'))
        guests = _guests(_roles(m.group('roles')))
        if m.group('objects').lower() == 'tables' and privs and guests:
            out.append({'kind': 'default', 'privileges': privs, 'target': f'future tables{m.group("scope").rstrip()}',
                        'roles': guests, 'line': _line(text, m.start()), 'text': ' '.join(m.group(0).split())})
    default_spans = [(m.start(), m.end()) for m in DEFAULT_PRIVS.finditer(text)]
    for m in GRANT_ON.finditer(text):
        if any(a <= m.start() < b for a, b in default_spans):
            continue
        target = m.group('target')
        if _NOT_TABLE_TARGET.match(target):
            continue
        privs = _write_privs(m.group('privs'))
        guests = _guests(_roles(m.group('roles')))
        if privs and guests:
            out.append({'kind': 'table', 'privileges': privs, 'target': ' '.join(target.split()), 'roles': guests,
                        'line': _line(text, m.start()), 'text': ' '.join(m.group(0).split())})
    for m in ALTER_OWNER.finditer(text):
        guests = _guests(_roles(m.group('roles')))
        if guests:
            out.append({'kind': 'owner', 'privileges': ['all'], 'target': norm_name(m.group('target')), 'roles': guests,
                        'line': _line(text, m.start()), 'text': ' '.join(m.group(0).split())})
    for m in ALTER_POLICY_TO.finditer(text):
        guests = _guests(_roles(m.group('roles')))
        if guests:
            out.append({'kind': 'policy', 'privileges': ['policy'], 'target': f'policy {m.group("name").strip(chr(34))} on '
                        f'{norm_name(m.group("target"))}', 'roles': guests, 'line': _line(text, m.start()),
                        'text': ' '.join(m.group(0).split())})
    for m in GRANT_ROLE.finditer(text):
        if any(a <= m.start() < b for a, b in default_spans):
            continue
        granted = _roles(m.group('granted'))
        if any(g in _PRIV_WORDS for g in granted) or re.search(r'\bon\b', m.group(0), re.I):
            continue
        guests = _guests(_roles(m.group('roles')))
        if guests:
            out.append({'kind': 'role', 'privileges': granted, 'target': 'role membership', 'roles': guests,
                        'line': _line(text, m.start()), 'text': ' '.join(m.group(0).split())})
    return sorted(out, key=lambda g: g['line'])


# ── SQL: policies ───────────────────────────────────────────────────────────
POLICY = re.compile(r'\bcreate\s+policy\s+(?P<name>' + _IDENT + r')\s+on\s+(?P<table>' + _QNAME + r')'
                    r'(?P<rest>[^;]*);', re.I | re.S)
_FOR = re.compile(r'\bfor\s+(select|insert|update|delete|all)\b', re.I)
_TO = re.compile(r'\bto\s+([^;]+?)(?=\busing\b|\bwith\s+check\b|\Z)', re.I | re.S)


def policies(sql):
    """Every CREATE POLICY: {name, table, command, roles, line}. With no FOR clause the command is ALL, and with no
    TO clause the roles are PUBLIC, as in Postgres."""
    text = strip_sql_comments(sql)
    out = []
    for m in POLICY.finditer(text):
        rest = m.group('rest')
        f, t = _FOR.search(rest), _TO.search(rest)
        out.append({'name': m.group('name').strip('"'), 'table': norm_name(m.group('table')),
                    'command': f.group(1).lower() if f else 'all',
                    'roles': _roles(t.group(1)) if t else ['public'], 'line': _line(text, m.start())})
    return out


def write_policies(sql):
    """Policies that let a guest role write: command is not select and the roles include anon, authenticated or public."""
    return [p for p in policies(sql) if p['command'] != 'select' and _guests(p['roles'])]


# ── SQL: functions, tables, revokes ─────────────────────────────────────────
FUNCTION_DEF = re.compile(r'\bcreate\s+(?:or\s+replace\s+)?function\s+(?P<name>' + _QNAME + r')\s*\(', re.I)


def functions(sql):
    """[{schema, name, line}] for each CREATE [OR REPLACE] FUNCTION, any schema, names lowercased."""
    text = strip_sql_comments(sql)
    out = []
    for m in FUNCTION_DEF.finditer(text):
        schema, name = norm_name(m.group('name')).split('.')
        out.append({'schema': schema, 'name': name, 'line': _line(text, m.start())})
    return out


CREATE_TABLE = re.compile(r'\bcreate\s+(?:(?:global\s+|local\s+)?(?:temporary|temp)\s+|unlogged\s+)?table\s+'
                          r'(?:if\s+not\s+exists\s+)?(?P<name>' + _QNAME + r')', re.I)
REVOKE = re.compile(r'\brevoke\s+(?:grant\s+option\s+for\s+)?(?P<privs>[^;]+?)\s+on\s+(?P<target>[^;]+?)\s+from\s+'
                    r'(?P<roles>[^;]+?)(?:\s+(?:cascade|restrict)|\s+granted\s+by\s+\S+)?\s*(?:;|\Z)', re.I | re.S)
ALTER_DEFAULT_REVOKE = re.compile(r'\balter\s+default\s+privileges\b[^;]*?\brevoke\s+(?P<privs>[^;]+?)\s+on\s+tables\s+'
                                  r'from\s+(?P<roles>[^;]+?)(?:\s+(?:cascade|restrict))?\s*(?:;|\Z)', re.I | re.S)


def created_tables(sql):
    text = strip_sql_comments(sql)
    return [{'table': norm_name(m.group('name')), 'line': _line(text, m.start())} for m in CREATE_TABLE.finditer(text)
            if not re.match(r'(?:temporary|temp|global|local)', m.group(0)[6:].strip(), re.I)]


def _privs_set(privs):
    words = {w.lower() for w in re.findall(r'[A-Za-z_]+', re.sub(r'\([^)]*\)', ' ', privs))}
    return set(MUST_REVOKE) | {'truncate'} if 'all' in words else words & set(WRITE_PRIVILEGES)


def revoked(sql):
    """{table: {role: privileges}} from REVOKE … ON [TABLE] x[, y] FROM …. `ALL TABLES IN SCHEMA s` and ALTER DEFAULT
    PRIVILEGES … REVOKE … ON TABLES are stored under "*all*" (they cover every table)."""
    text = strip_sql_comments(sql)
    out = {}

    def add(key, roles, privs):
        for r in roles:
            out.setdefault(key, {}).setdefault(r, set()).update(privs)

    for m in ALTER_DEFAULT_REVOKE.finditer(text):
        add('*all*', _roles(m.group('roles')), _privs_set(m.group('privs')))
    spans = [(m.start(), m.end()) for m in ALTER_DEFAULT_REVOKE.finditer(text)]
    for m in REVOKE.finditer(text):
        if any(a <= m.start() < b for a, b in spans):
            continue
        target = m.group('target').strip()
        if _NOT_TABLE_TARGET.match(target):
            continue
        roles, privs = _roles(m.group('roles')), _privs_set(m.group('privs'))
        if re.match(r'all\s+tables\s+in\s+schema\b', target, re.I):
            add('*all*', roles, privs)
            continue
        target = re.sub(r'^\s*table\s+', '', target, flags=re.I)
        for t in re.split(r'\s*,\s*', target):
            if t.strip():
                add(norm_name(t), roles, privs)
    return out


def tables_without_revoke(sqls):
    """[{table, missing}] for each table created in `sqls` (texts, in order) whose insert, update and delete are not
    revoked from both anon and authenticated anywhere in them. `missing` lists what is left, as "role: privilege"."""
    created, rev = [], {}
    for s in sqls:
        created += created_tables(s)
        for k, roles in revoked(s).items():
            for r, p in roles.items():
                rev.setdefault(k, {}).setdefault(r, set()).update(p)
    out = []
    for c in created:
        missing = [f'{r}: {p}' for r in MUST_REVOKE_FROM for p in MUST_REVOKE
                   if p not in rev.get(c['table'], {}).get(r, set()) | rev.get('*all*', {}).get(r, set())]
        if missing:
            out.append({'table': c['table'], 'missing': missing})
    return out

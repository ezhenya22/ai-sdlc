#!/usr/bin/env python3
"""Secret patterns in text or files: one list, used by review-code (on a story's diff) and release-gate (on the repo
and the built app). It never prints a secret: a hit shows the pattern's name, the file, the line and the first 4
characters followed by "…".

  secret_scan.py PATH [PATH ...]      files, or folders walked (node_modules, .git, dist caches skipped)
  secret_scan.py --diff FILE          a unified diff: only added lines (`+`) are scanned
  --json                              machine-readable

A Supabase key is a JWT; only one whose payload says "role": "service_role" is a secret. The anon key is meant to sit
in the app (row-level security protects the data), so it is not a hit. `.env` files are skipped when walking a
folder (they are gitignored on purpose) but scanned when named directly.
Standard library only. Runs under `python3 -I`.
Exit code: 0 no hit · 1 a hit · 2 a path can't be read.
"""
import argparse, base64, json, os, re, sys

sys.dont_write_bytecode = True

PATTERNS = [  # (name, regex). Add a row to catch a new kind of key.
    ('anthropic-api-key', re.compile(r'sk-ant-[A-Za-z0-9_\-]{20,}')),
    ('supabase-access-token', re.compile(r'\bsbp_[A-Za-z0-9]{30,}')),
    ('supabase-secret-key', re.compile(r'\bsb_secret_[A-Za-z0-9_\-]{20,}')),
    ('github-token', re.compile(r'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})')),
    ('aws-access-key', re.compile(r'\bAKIA[0-9A-Z]{16}\b')),
    ('private-key', re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----')),
    ('openai-api-key', re.compile(r'\bsk-(?:proj-)?[A-Za-z0-9]{32,}')),
    ('service-role-assignment', re.compile(r'SERVICE_ROLE_KEY\s*[:=]\s*["\']?(?!\$\{|process\.env|Deno\.env)[A-Za-z0-9._\-]{20,}')),
]
JWT = re.compile(r'\beyJ[A-Za-z0-9_\-]{10,}\.(eyJ[A-Za-z0-9_\-]{10,})\.[A-Za-z0-9_\-]{10,}')
SKIP_DIRS = {'.git', 'node_modules', '__pycache__', 'coverage', 'playwright-report', 'test-results', '.supabase'}
SKIP_FILES = re.compile(r'(?:^|/)\.env(?:\..*)?$')


def _jwt_role(payload):
    try:
        pad = payload + '=' * (-len(payload) % 4)
        return json.loads(base64.urlsafe_b64decode(pad)).get('role')
    except Exception:
        return None


def mask(s):
    return s[:4] + '…'


def scan_text(text, where=''):
    """[{pattern, file, line, preview}] for every hit in text."""
    hits = []
    for n, line in enumerate(text.splitlines(), 1):
        for name, rx in PATTERNS:
            for m in rx.finditer(line):
                hits.append({'pattern': name, 'file': where, 'line': n, 'preview': mask(m.group(0))})
        for m in JWT.finditer(line):
            if _jwt_role(m.group(1)) == 'service_role':
                hits.append({'pattern': 'supabase-service-role-jwt', 'file': where, 'line': n,
                             'preview': mask(m.group(0))})
    return hits


def scan_diff(text, where='diff'):
    """Hits on added lines of a unified diff only, with the file and the new line number."""
    hits, file, new_no, prev = [], where, 0, ''
    for raw in text.splitlines():
        if raw.startswith('+++ ') and prev.startswith('--- '):   # a file header only right after `--- `
            file = raw[4:].strip()
            file = file[2:] if file.startswith('b/') else file
            prev = raw
            continue
        prev = raw
        m = re.match(r'^@@ -\d+(?:,\d+)? \+(\d+)', raw)
        if m:
            new_no = int(m.group(1)) - 1
            continue
        if raw.startswith('+'):
            new_no += 1
            for h in scan_text(raw[1:], file):
                h['line'] = new_no
                hits.append(h)
        elif not raw.startswith('-'):
            new_no += 1
    return hits


def scan_paths(paths):
    hits = []
    for p in paths:
        if os.path.isdir(p):
            for root, dirs, files in os.walk(p):
                dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
                for f in sorted(files):
                    fp = os.path.join(root, f)
                    if SKIP_FILES.search(fp):
                        continue
                    hits += _scan_file(fp)
        elif os.path.isfile(p):
            hits += _scan_file(p)
        else:
            raise OSError(f'{p}: not found')
    return hits


def _scan_file(fp):
    try:
        with open(fp, encoding='utf-8', errors='strict') as f:
            return scan_text(f.read(), fp)
    except UnicodeDecodeError:
        return []          # a binary file (an image, a font) holds no key a person typed
    except OSError as e:
        raise OSError(f'{fp}: can\'t be read ({e.strerror})')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('paths', nargs='*')
    ap.add_argument('--diff')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    try:
        hits = scan_paths(a.paths)
        if a.diff:
            with open(a.diff, encoding='utf-8') as f:
                hits += scan_diff(f.read())
    except OSError as e:
        print(f'!! {e}', file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps({'hits': hits, 'ok': not hits}, indent=1))
    else:
        for h in hits:
            print(f'SECRET  {h["pattern"]}  {h["file"]}:{h["line"]}  {h["preview"]}')
        print('no secret patterns found' if not hits else f'{len(hits)} secret pattern(s) found')
    return 1 if hits else 0


if __name__ == '__main__':
    sys.exit(main())

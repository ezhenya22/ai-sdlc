#!/usr/bin/env python3
"""build-story's self-check: is this story's branch ready to hand to review-code? The maker runs it until it reads
0 Fix; it never says "done" and never replaces the review. Rules B01–B14 (reference/review_rules.md).

  check_story.py docs/<app>/01-prd.md ST-nn [--main BRANCH] [--head REF] [--repo DIR] [--json]

  --main  the branch the story leaves from (default: main). The story's base is always `git merge-base <main> <head>`:
          it is computed, never typed and never read from the record (the record's `base` must equal it, B10)
  --head  the end of the story's range (default: HEAD)
  --repo  the repository root (default: git's top level of the PRD's folder)
  --json  print the report as JSON (schema build-story-check/1) instead of text

**Everything is read from git, never from the working tree:** the PRD, the pack, the tests, the code, the reports,
the screenshots and the record at `head`; the slice, the dependencies' review records, the ADRs and the prototype at
`base`. A file that is not committed does not exist for this check. Each commit's added lines are scanned for
secrets, not only the net diff, and so is every commit message. A merge commit in the range is a Fix: a story branch is a straight line.
Status is computed: `Rules pass` (no Fix) or `Needs work`. It is never "done", "ready" or "merged".
Exit code: 0 no Fix · 1 a Fix · 2 an input can't be read (the PRD, the story, git, the base, a tree holding a
symbolic link that points outside the repository).
Standard library only. Runs under `python3 -I`.
"""
import sys
sys.dont_write_bytecode = True       # before any other import: no __pycache__ in the skills folder
import argparse, hashlib, importlib.util, io, json, os, re, shutil, subprocess, tarfile, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SHARED = os.path.join(HERE, '..', '..', '_shared')
SCHEMA_RECORD = 'build-story/1'
SCHEMA_CHECK = 'build-story-check/1'
SCHEMA_REVIEW = 'review-code/1'
STATUS_RECORD = 'ready for review'     # the only status a builder may write: review-code and the owner decide the rest


def shared(name):
    key = '_shared_' + name
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, os.path.join(SHARED, name + '.py'))
        sys.modules[key] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[key])
    return sys.modules[key]


P, SP, T, R, S, D = (shared(n) for n in ('prd', 'story_pack', 'ac_tests', 'test_report', 'secret_scan', 'db_rules'))

# ══ What counts as what. Change these together with reference/review_rules.md. ══════════════════════════════════
CODE_DIRS = ('app/', 'supabase/')                          # where the story's code and tests live
# B04 reads every JS/TS/HTML file the story changes, wherever it sits (app/, supabase/functions/, lib/, …). A test
# file is skipped only when no other code imports it: a helper under __tests__/ or a *.spec.ts that app code imports
# is code. (An attack test that tries a direct write on purpose is not imported by the app.)
SCAN_RX = re.compile(r'\.(?:[cm]?[jt]sx?|html?)$')
SCAN_SKIP_DIRS = {'node_modules', '.git', 'dist', 'coverage', 'playwright-report', 'test-results'}
IMPORT_RXS = (re.compile(r'\b(?:import|export)\b[^;\'"`]*?\bfrom\s*[\'"]([^\'"\n]+)[\'"]'),
              re.compile(r'\bimport\s*[\'"]([^\'"\n]+)[\'"]'),
              re.compile(r'\b(?:import|require)\s*\(\s*[\'"]([^\'"\n]+)[\'"]\s*\)'),
              re.compile(r'<script\b[^>]*?\bsrc\s*=\s*[\'"]([^\'"]+)[\'"]', re.I))
IMPORT_EXTS = ('', '.ts', '.tsx', '.js', '.jsx', '.mjs', '.cjs', '.mts', '.cts')
# A test file: under a tests/ or __tests__/ folder, or named *.test.* / *.spec.* / test_*.py. Nothing else: a file
# under app/src/e2e/ is code unless its name says test or spec.
TEST_RX = re.compile(r'(?:^|/)(?:tests|test|__tests__)/|\.(?:test|spec)\.[cm]?[jt]sx?$|(?:^|/)test_[^/]*\.py$|'
                     r'(?:^|/)[^/]*_test\.(?:py|sql)$')
CODE_RX = re.compile(r'\.(?:[cm]?[jt]sx?|sql|css|html|json|webmanifest)$')
MIGRATION_RX = re.compile(r'^supabase/migrations/[^/]+\.sql$')
REPORT_RX = re.compile(r'\.(?:json|xml)$')
SCREENSHOT_RX = r'^docs/{app}/build/{st}/[^/]+-360\.png$'
SCREENSHOT_WIDTHS = (360, 720, 1080)                       # 360 CSS pixels at a device pixel ratio of 1, 2 or 3
PROTOTYPE_RX = re.compile(r'^(docs/[^/]+/prototype/[^#\s]+\.html)#([A-Za-z][\w\-:.]*)$')
ADR_RX = re.compile(r'^ADR-\d{3}$')
STORY_RX = re.compile(r'^ST-\d{2}$')
AC_RX = re.compile(r'^AC-\d{2}\.\d+$')
# The slice's own words for a deferred criterion: the criterion id, then "closes with ST-nn" in the same sentence.
DEFERRAL_RX = re.compile(r'(AC-\d{2}\.\d+)\b(?:(?!\.\s)[^\n])*?closes\s+with\s+(ST-\d{2})\b', re.I)
PLAYWRIGHT_CONFIGS = ('app/playwright.config.ts', 'app/playwright.config.js', 'app/playwright.config.mjs',
                      'app/playwright.config.cjs', 'app/playwright.config.mts')
VIEWPORT_WIDTH_RX = re.compile(r'\bmetadata\s*:\s*\{[^{}]*?\bviewportWidth\s*:\s*(\d+)')
SPEC_KEYS = {'story', 'app', 'pack', 'base', 'functions', 'screens', 'reports', 'author', 'measured', 'not_done',
             'deferred'}
# Read from git and the pack by write_record.py, never typed (a spec may repeat one only with the same value).
# tests and migrations: the test files and migrations the story's commits add or change, alive at head.
COMPUTED_KEYS = {'schema', 'head', 'commits', 'prd_sha256', 'status', 'tests', 'migrations'}
# What binds or judges the builder, outside docs/<app>/ (B12): the repo's own rules and the skills, CI, git's view.
GUARDED_PREFIXES = ('.claude/', '.github/', 'sdlc/', 'program/')
GUARDED_NAMES = ('CLAUDE.md', '.gitattributes')


class CheckError(Exception):
    pass


# ── git ─────────────────────────────────────────────────────────────────────
def git(repo, *args, ok_fail=False, binary=False):
    # core.quotePath=false: git would print a non-ASCII path quoted and escaped ("app/src/caf\303\251.ts"), so the
    # file would never match a path rule (B04, B05, B12); every call that lists paths goes through here
    p = subprocess.run(['git', '-C', repo, '-c', 'core.quotePath=false', *args], capture_output=True, text=not binary)
    if p.returncode != 0 and not ok_fail:
        err = p.stderr if not binary else p.stderr.decode('utf-8', 'replace')
        raise CheckError(f'git {" ".join(args)} failed: {err.strip()}')
    return p.stdout if p.returncode == 0 else None


def resolve(repo, ref):
    if not isinstance(ref, str) or not ref:
        return None
    out = git(repo, 'rev-parse', '--verify', '--quiet', f'{ref}^{{commit}}', ok_fail=True)
    return out.strip() if out else None


def compute_base(repo, head, main='main', given=None):
    """The story's branch point: merge-base(main, head). Never the record's word. `given` is for review-code's own
    --base; build-story's tools never pass it (its CLI has no --base)."""
    if given:
        b = resolve(repo, given)
        if not b:
            raise CheckError(f'--base {given} is not a commit in {repo}.')
        return b
    if not resolve(repo, main):
        raise CheckError(f'there is no branch "{main}" to measure the story from: pass --main with the trunk\'s name.')
    out = git(repo, 'merge-base', main, head, ok_fail=True)
    if not out:
        raise CheckError(f'{head} shares no history with {main}: branch the story from {main}.')
    return out.strip()


def commits_in(repo, base, head):
    """[{sha, subject, merge, files: [{status, path}]}], oldest first (topological order)."""
    out = git(repo, 'log', '--reverse', '--topo-order', '--format=%x1e%H%x1f%P%x1f%s', '--name-status',
              '--no-renames', f'{base}..{head}')
    res = []
    for block in out.split('\x1e')[1:]:
        lines = block.strip('\n').split('\n')
        sha, parents, subject = lines[0].split('\x1f', 2)
        files = []
        for ln in lines[1:]:
            if '\t' in ln:
                st, path = ln.split('\t', 1)
                files.append({'status': st[0], 'path': path})
        res.append({'sha': sha, 'subject': subject, 'merge': len(parents.split()) > 1, 'files': files})
    return res


def show(repo, rev, path):
    return git(repo, 'show', f'{rev}:{path}', ok_fail=True)


def exists_at(repo, rev, path):
    return git(repo, 'cat-file', '-e', f'{rev}:{path}', ok_fail=True) is not None


def snapshot(repo, rev, into):
    """The tree of `rev` written to the folder `into`: what the commit holds, nothing from the working tree."""
    data = git(repo, 'archive', '--format=tar', rev, binary=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as tf:
        try:
            tf.extractall(into, filter='data')
        except TypeError:                     # Python before 3.12 has no filter argument
            tf.extractall(into)
    return into


def read_tree(repo, rev, into):
    """snapshot(), for build-story's own tools: a symbolic or hard link that points outside the tree (an absolute
    target, or one that climbs out with ..) is an input that can't be read: CheckError (exit 2), never a traceback
    and never a read through the link. review-code calls snapshot() itself and reports such a link as K28."""
    data = git(repo, 'archive', '--format=tar', rev, binary=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as tf:
        for m in tf.getmembers():
            if not (m.issym() or m.islnk()):
                continue
            target = m.linkname.replace('\\', '/')
            joined = os.path.normpath(os.path.join(os.path.dirname(m.name), target) if m.issym() else target)
            if target.startswith('/') or os.path.isabs(target) or joined == '..' or joined.startswith('../'):
                raise CheckError(f'can\'t read the tree of {rev[:12]}: {m.name} is a link to {m.linkname!r}, outside the '
                                 f'repository. Replace the link with the file, or remove it, and commit again.')
    try:
        return snapshot(repo, rev, into)
    except (tarfile.TarError, OSError) as e:
        raise CheckError(f'can\'t read the tree of {rev[:12]}: {e}')


def story_files(repo, base, head, head_root):
    """(tests, migrations) the story's commits add or change and that are alive at head, sorted: what the record
    lists, computed from git, never typed."""
    paths = {f['path'] for c in commits_in(repo, base, head) for f in c['files']}
    live = sorted(p for p in paths if os.path.isfile(os.path.join(head_root, p)))
    return ([p for p in live if is_test(p) and T.language_of(p)],
            [p for p in live if MIGRATION_RX.match(p)])


def imported_paths(root):
    """Every file under `root` that a non-test JS/TS/HTML file imports (import, export … from, import(), require(),
    <script src>), resolved like a bundler would for a relative, root-relative (/src/…) or `@/` path."""
    files = set()
    for d, dirs, names in os.walk(root):
        dirs[:] = [x for x in dirs if x not in SCAN_SKIP_DIRS]
        for n in names:
            files.add(os.path.relpath(os.path.join(d, n), root).replace(os.sep, '/'))
    out = set()
    for rel in files:
        if not SCAN_RX.search(rel) or is_test(rel):
            continue
        try:
            text = D.strip_js_comments(open(os.path.join(root, rel), encoding='utf-8', errors='replace').read())
        except OSError:
            continue
        top = rel.split('/')[0] if '/' in rel else ''
        for rx in IMPORT_RXS:
            for spec in rx.findall(text):
                spec = spec.split('?')[0].split('#')[0]
                if spec.startswith('.'):
                    bases = [os.path.join(os.path.dirname(rel), spec)]
                elif spec.startswith('/'):
                    bases = [os.path.join(top, spec.lstrip('/')), spec.lstrip('/')]
                elif spec.startswith('@/'):
                    bases = [os.path.join(top, 'src', spec[2:])]
                else:
                    continue
                for b in bases:
                    b = os.path.normpath(b).replace(os.sep, '/')
                    stems = [b] + ([b[:-3]] if b.endswith(('.js', '.jsx')) else [])
                    for stem in stems:
                        for ext in IMPORT_EXTS:
                            for cand in (stem + ext, stem + '/index' + ext if ext else None):
                                if cand and cand in files:
                                    out.add(cand)
    return out


# ── small readers ───────────────────────────────────────────────────────────
def is_test(path):
    return bool(TEST_RX.search(path))


def is_code(path):
    return path.startswith(CODE_DIRS) and not is_test(path) and bool(CODE_RX.search(path))


def png_width(path):
    """The width of a PNG in pixels, or None when the file is not a PNG."""
    try:
        with open(path, 'rb') as f:
            head = f.read(24)
    except OSError:
        return None
    if len(head) < 24 or head[:8] != b'\x89PNG\r\n\x1a\n' or head[12:16] != b'IHDR':
        return None
    return int.from_bytes(head[16:20], 'big')


def record_paths(app, st):
    return f'docs/{app}/build/{st}.build.json', f'docs/{app}/build/{st}.build.md'


def deferrals_in_slice(text):
    """{(AC id, closing ST id)} the slice itself names: the AC id and "closes with ST-nn" in one sentence."""
    flat = ' '.join((text or '').split())
    return {(m.group(1), m.group(2).upper()) for m in DEFERRAL_RX.finditer(flat)}


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


# ── the record ──────────────────────────────────────────────────────────────
def validate_record(rec, repo, app, st, pack, base, head_root, base_root, head_rev=None):
    """Problems with a build record, as sentences. Empty = valid. Used by write_record.py (refuse) and B10.
    Files the record lists must exist in `head_root` (the tree of the commit checked); an ADR or a prototype screen
    it cites must exist in `base_root` (the story may not write the decision that excuses it)."""
    probs = []
    if not isinstance(rec, dict):
        return ['the record is not a JSON object.']
    extra = sorted(set(rec) - SPEC_KEYS - COMPUTED_KEYS)
    if extra:
        probs.append(f'unknown keys {", ".join(extra)}: a record holds only {", ".join(sorted(SPEC_KEYS | COMPUTED_KEYS))}.')

    def need_list(key):
        v = rec.get(key)
        if not isinstance(v, list) or not v:
            probs.append(f'"{key}" must be a non-empty list.')
            return []
        return v

    def at_head(path):
        return isinstance(path, str) and os.path.isfile(os.path.join(head_root, path))

    if rec.get('schema') != SCHEMA_RECORD:
        probs.append(f'"schema" must be "{SCHEMA_RECORD}".')
    if rec.get('story') != st:
        probs.append(f'"story" is {rec.get("story")!r}, not {st}.')
    if rec.get('app') != app:
        probs.append(f'"app" is {rec.get("app")!r}, not {app}.')
    if rec.get('status') != STATUS_RECORD:
        probs.append(f'"status" is {rec.get("status")!r}: a builder writes only "{STATUS_RECORD}". Review-code and '
                     f'the owner decide whether a story is done.')
    pack_path = f'docs/{app}/packs/{st}.pack.json'
    if rec.get('pack') != pack_path:
        probs.append(f'"pack" must be {pack_path}.')
    if pack is not None and rec.get('prd_sha256') != pack['prd'].get('sha256'):
        probs.append(f'"prd_sha256" is not the pack\'s ({str(pack["prd"].get("sha256"))[:12]}…): the record was '
                     f'built against another PRD.')
    rb, rh = resolve(repo, rec.get('base')), resolve(repo, rec.get('head'))
    if not rb:
        probs.append('"base" is not a commit in this repository.')
    elif rb != base:
        probs.append(f'"base" is {rb[:12]}, but the story branched from {base[:12]} (merge-base): the base is '
                     f'computed, never typed.')
    if not rh:
        probs.append('"head" is not a commit in this repository.')
    commits = rec.get('commits')
    if not isinstance(commits, list) or not commits:
        probs.append('"commits" is missing or empty: a story with no commit has nothing to review.')
    elif rb and rh:
        real = [{'sha': c['sha'], 'subject': c['subject']} for c in commits_in(repo, rb, rh)]
        if [{'sha': c.get('sha'), 'subject': c.get('subject')} for c in commits if isinstance(c, dict)] != real:
            probs.append(f'"commits" is not git\'s log of base..head ({len(real)} commits): it was typed, not read.')
    if rb and rh and os.path.isdir(head_root):
        want_tests, want_migs = story_files(repo, rb, rh, head_root)
        if isinstance(rec.get('tests'), list) and sorted(rec['tests'], key=str) != want_tests:
            probs.append(f'"tests" is not the test files the story\'s commits add or change ({", ".join(want_tests) or "none"}): '
                         f'it is computed from git, never typed.')
        if isinstance(rec.get('migrations'), list) and sorted(rec['migrations'], key=str) != want_migs:
            probs.append(f'"migrations" is not the migrations the story\'s commits add or change '
                         f'({", ".join(want_migs) or "none"}): it is computed from git, never typed.')
    for t in need_list('tests'):
        if not at_head(t):
            probs.append(f'test file {t!r} is not committed at head.')
        elif not is_test(t):
            probs.append(f'{t} is not a test file by name (.test.ts, .spec.ts, tests/…).')
    for k in ('functions', 'migrations'):
        if not isinstance(rec.get(k), list) or not all(isinstance(x, str) and x for x in rec.get(k) or []):
            probs.append(f'"{k}" must be a list of names (empty when the story adds none).')
    for m in rec.get('migrations') or []:
        if not isinstance(m, str) or not MIGRATION_RX.match(m) or not at_head(m):
            probs.append(f'migration {m!r} is not a supabase/migrations/*.sql file committed at head.')
    for r in need_list('reports'):
        if not isinstance(r, str) or not r.startswith(f'docs/{app}/build/{st}/') or not at_head(r):
            probs.append(f'report {r!r} is not a file under docs/{app}/build/{st}/ committed at head.')
    screens = rec.get('screens')
    if not isinstance(screens, list):
        probs.append('"screens" must be a list (empty when the story adds no screen).')
        screens = []
    shot_rx = re.compile(SCREENSHOT_RX.format(app=re.escape(app), st=re.escape(st)))
    for i, s in enumerate(screens, 1):
        if not isinstance(s, dict) or not str(s.get('screen') or '').strip():
            probs.append(f'screen {i} has no name.')
            continue
        name = s['screen']
        shot = s.get('screenshot')
        if not isinstance(shot, str) or not shot_rx.match(shot):
            probs.append(f'screen "{name}": the screenshot must be docs/{app}/build/{st}/<name>-360.png.')
        elif not at_head(shot):
            probs.append(f'screen "{name}": {shot} is not committed at head.')
        else:
            w = png_width(os.path.join(head_root, shot))
            if w not in SCREENSHOT_WIDTHS:
                probs.append(f'screen "{name}": {shot} is ' + (f'{w} pixels wide' if w else 'not a PNG') +
                             ', not 360 CSS pixels (360, 720 or 1080 device pixels).')
        proto, adr = s.get('prototype'), s.get('adr')
        if proto:
            m = PROTOTYPE_RX.match(str(proto))
            page = m and os.path.join(base_root, m.group(1))
            if not m or not m.group(1).startswith(f'docs/{app}/prototype/'):
                probs.append(f'screen "{name}": prototype {proto!r} must read docs/{app}/prototype/<page>.html#<id>.')
            elif not os.path.isfile(page):
                probs.append(f'screen "{name}": the prototype page {m.group(1)} does not exist at the story\'s base.')
            elif not re.search(r'\bid\s*=\s*["\']' + re.escape(m.group(2)) + r'["\']',
                               open(page, encoding='utf-8', errors='replace').read()):
                probs.append(f'screen "{name}": the prototype page has no element with id "{m.group(2)}" at the '
                             f'story\'s base.')
        if adr is not None:
            adr_dir = os.path.join(base_root, 'docs', app, 'adr')
            if not isinstance(adr, str) or not ADR_RX.match(adr):
                probs.append(f'screen "{name}": "adr" must be null or ADR-nnn.')
            elif not (os.path.isdir(adr_dir) and any(f.startswith(adr + '-') and f.endswith('.md')
                                                     for f in os.listdir(adr_dir))):
                probs.append(f'screen "{name}": {adr} has no file under docs/{app}/adr/ at the story\'s base (an ADR '
                             f'written by the story itself does not excuse its screen).')
        if not proto and not adr:
            probs.append(f'screen "{name}" matches no prototype screen and no ADR covers the difference.')
    deferred = rec.get('deferred', [])
    if not isinstance(deferred, list) or not all(
            isinstance(d, dict) and set(d) == {'ac', 'closes_with'} and AC_RX.match(str(d['ac']))
            and STORY_RX.match(str(d['closes_with'])) for d in deferred):
        probs.append('"deferred" must be a list of {"ac": "AC-nn.m", "closes_with": "ST-nn"}.')
    author = rec.get('author')
    if not isinstance(author, dict) or author.get('agent') != 'build-story' or not isinstance(author.get('session'), str) \
            or not author['session'].strip():
        probs.append('"author" must be {"agent": "build-story", "session": "<session id>"}: review-code checks that '
                     'its own session is a different one.')
    nd = rec.get('not_done')
    if not isinstance(nd, list) or not [x for x in nd if isinstance(x, str) and x.strip()]:
        probs.append('"not_done" is missing or empty: something was always left undone; name it.')
    meas = rec.get('measured')
    if not isinstance(meas, dict) or not _num(meas.get('minutes')) or meas['minutes'] <= 0 \
            or not (meas.get('tokens') is None or (isinstance(meas['tokens'], int) and not isinstance(meas['tokens'], bool)
                                                   and meas['tokens'] >= 0)):
        probs.append('"measured" must be {"minutes": a number > 0, "tokens": a whole number or null}: the forecast '
                     'after 3 stories (MS-14) is computed from it.')
    return probs


# ── the slice ───────────────────────────────────────────────────────────────
def build_order(text):
    """{'rows': [{order, st, depends_on}], 'has_depends_on': bool} from the slice's Build order table, or None."""
    if text is None:
        return None
    m = re.search(r'(?ms)^##\s+Build order\s*$(.*?)(?=^##\s|\Z)', text)
    if not m:
        return None
    rows, cols = [], None
    for ln in m.group(1).splitlines():
        if not ln.strip().startswith('|'):
            continue
        cells = P.split_cells(ln)
        if cols is None:
            cols = [c.strip().lower() for c in cells]
            continue
        if all(re.fullmatch(r':?-{2,}:?', c.strip()) for c in cells if c.strip()):
            continue
        row = dict(zip(cols, cells))
        st = (row.get('st') or '').strip()
        if STORY_RX.match(st):
            rows.append({'order': row.get('order', '').strip(), 'st': st,
                         'depends_on': re.findall(r'\bST-\d{2}\b', row.get('depends on', ''))})
    if cols is None:
        return None
    return {'rows': rows, 'has_depends_on': 'depends on' in cols}


def review_state(repo, base, app, sid):
    """(ok, why) for a story's review-code record at the story's base."""
    rel = f'docs/{app}/reviews/code/{sid}.review.json'
    text = show(repo, base, rel)
    if text is None:
        return False, 'is missing at the story\'s base'
    try:
        r = json.loads(text)
    except ValueError:
        return False, 'is not valid JSON'
    fix = (r.get('counts') or {}).get('fix') if isinstance(r, dict) else None
    if not isinstance(r, dict) or r.get('schema') != SCHEMA_REVIEW:
        return False, f'is not a review-code record (schema "{SCHEMA_REVIEW}")'
    if r.get('story') != sid:
        return False, f'is for {r.get("story")!r}, not {sid}'
    if not isinstance(fix, int) or isinstance(fix, bool) or fix != 0:
        return False, f'counts {fix!r} Fix'
    if r.get('status') != 'Ready':
        return False, f'reads "{r.get("status")}"'
    return True, 'Ready'


# ── the check ───────────────────────────────────────────────────────────────
def find(rule, grade, where, message, suggested=''):
    fid = hashlib.sha1(f'{rule}|{where}|{message}'.encode()).hexdigest()[:10]
    out = {'id': fid, 'rule': rule, 'grade': grade, 'where': where, 'message': message}
    if suggested:
        out['suggested'] = suggested
    return out


def check(prd_path, st, repo=None, head='HEAD', main='main'):
    repo = os.path.abspath(repo or (git(os.path.dirname(os.path.abspath(prd_path)) or '.', 'rev-parse',
                                        '--show-toplevel', ok_fail=True) or '').strip() or '.')
    head_sha = resolve(repo, head)
    if not head_sha:
        raise CheckError(f'{repo} has no commit {head}.')
    base_sha = compute_base(repo, head_sha, main)
    prd_rel = os.path.relpath(os.path.abspath(prd_path), repo).replace(os.sep, '/')
    tmp = tempfile.mkdtemp(prefix='check-story-')
    try:
        H = read_tree(repo, head_sha, os.path.join(tmp, 'head'))
        B = read_tree(repo, base_sha, os.path.join(tmp, 'base'))
        return _check(repo, prd_rel, st, base_sha, head_sha, H, B)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _check(repo, prd_rel, st, base_sha, head_sha, H, B):
    prd_h = os.path.join(H, prd_rel)
    if not os.path.isfile(prd_h):
        raise CheckError(f'{prd_rel} is not committed at {head_sha[:12]}.')
    try:
        prd = P.parse_prd(prd_h)
    except P.PrdError as e:
        raise CheckError(f'{prd_rel}: the PRD can\'t be read ({e})')
    if st not in prd['stories']:
        raise CheckError(f'{st} is not a story in {prd_rel} (it has {", ".join(prd["stories"])}).')
    app = prd['app']
    crit = [c['id'] for c in prd['stories'][st]['criteria']]
    F = []

    def rel(p):
        return os.path.relpath(p, H).replace(os.sep, '/')

    commits = commits_in(repo, base_sha, head_sha)
    changed = {}
    for c in commits:
        for f in c['files']:
            changed[f['path']] = f['status']
    live = sorted(p for p in changed if os.path.isfile(os.path.join(H, p)))

    slice_text = show(repo, base_sha, f'docs/{app}/03-mvp-slice.md')
    named = deferrals_in_slice(slice_text)
    rec_json, rec_md = record_paths(app, st)
    rec = None
    if os.path.isfile(os.path.join(H, rec_json)):
        try:
            rec = json.load(open(os.path.join(H, rec_json), encoding='utf-8'))
        except ValueError:
            rec = 'unreadable'

    # B13 deferrals: only the ones the slice itself names
    deferred = set()
    if isinstance(rec, dict) and isinstance(rec.get('deferred'), list):
        for d in rec['deferred']:
            if not isinstance(d, dict):
                continue
            ac, cw = d.get('ac'), d.get('closes_with')
            if ac not in crit:
                F.append(find('B13', 'fix', rec_json, f'Deferral of {ac!r}: it is not a criterion of {st}.'))
            elif (ac, cw) not in named:
                F.append(find('B13', 'fix', rec_json, f'{ac} is deferred to {cw}, and the slice does not say so: '
                              f'only a deferral the approved slice names ("{ac} … closes with {cw}") is accepted.',
                              f'Remove the deferral and make {ac} pass, or ask the owner for a change request.'))
            else:
                deferred.add(ac)
                F.append(find('B13', 'check', rec_json, f'{ac} is deferred: its test is written with {st} and passes '
                              f'when {cw} merges, as the slice says. The trace reads it as open until then.'))
    closing = sorted(ac for ac, cw in named if cw == st and ac not in crit)

    # B01 the pack is fresh (at head)
    pack_rel = f'docs/{app}/packs/{st}.pack.json'
    ok, reasons = SP.check_pack(os.path.join(H, pack_rel), prd_h, prd)
    pack = SP.load_pack(os.path.join(H, pack_rel)) if os.path.isfile(os.path.join(H, pack_rel)) else None
    if not ok:
        F.append(find('B01', 'fix', pack_rel, f'The story pack at head is not fresh: {" ".join(reasons)}',
                      f'python3 .claude/skills/_shared/story_pack.py {prd_rel} {st}, commit it, then read the new '
                      f'pack before changing any test.'))

    # B02 every criterion and cited row has a test named for it (committed at head)
    roots = [os.path.join(H, d) for d in CODE_DIRS if os.path.isdir(os.path.join(H, d))]
    found = T.scan_files(roots) if roots else {'tests': [], 'only': [], 'unreadable': [], 'files': [], 'errors': []}
    cov = T.coverage(prd, found, [st])
    skipped_named = {}
    for t in found['tests']:
        if t['ac'] in deferred and t['skipped']:
            skipped_named.setdefault(t['ac'], set()).update(t['rows'] or ['*'])
    for a in cov['criteria']['missing']:
        if a in skipped_named:
            continue
        F.append(find('B02', 'fix', a, f'{a} has no test whose name starts with "{a}".', f"test('{a} <what it checks>', …)"))
    for m in cov['rows']['missing']:
        if m['criterion'] in skipped_named and (m['row'] in skipped_named[m['criterion']]):
            continue
        F.append(find('B02', 'fix', f'{m["criterion"]} {m["row"]}',
                      f'{m["criterion"]} cites {m["row"]}, and no test is named "{m["criterion"]} {m["row"]} …".',
                      f"test('{m['criterion']} {m['row']} <what it checks>', …)"))
    for t in cov['fix']:
        F.append(find('B02', 'fix', f'{rel(t["file"])}:{t["line"]}', f'"{t["name"]}": {t["why"]}.'))
    for t in cov['only']:
        F.append(find('B02', 'fix', f'{rel(t["file"])}:{t["line"]}', f'A `.only` is left in ("{t["name"]}"): every '
                      f'other test is silently skipped.', 'Remove `.only`.'))
    for e in found['errors']:
        F.append(find('B02', 'fix', 'tests', e))
    checks = [('skipped', 'is skipped ({why}): a skipped test proves nothing and is not counted'),
              ('conditional', 'runs only under a condition: when the condition is false it proves nothing'),
              ('dynamic', 'has a name built at run time: only the part before ${{…}} was read'),
              ('misplaced', 'carries a criterion id that is not at the start of its name, so it is not counted'),
              ('uncited_rows', '{why}'),
              ('several_rows_in_one_test', 'proves several rows ({rows}) in one test: one test per row, so a failure '
                                           'names the row')]
    for key, words in checks:
        for t in cov.get(key, []):
            if key == 'skipped' and any(re.search(re.escape(a) + r'(?![\d.]*\d)', t['name']) for a in deferred):
                continue                     # a deferred criterion's test may be skipped until its closing story
            F.append(find('B02', 'check', f'{rel(t["file"])}:{t["line"]}',
                          f'"{t["name"]}" ' + words.format(why=t.get('why', ''), rows=', '.join(t.get('rows', [])))))
    for t in cov.get('unreadable', []):
        where = f'{rel(t["file"])}:{t.get("line", "")}' if isinstance(t, dict) and t.get('file') else 'tests'
        F.append(find('B02', 'check', where, 'A test whose name is not a written string can\'t be read, so it is not '
                      'counted: ' + (t.get('why', '') if isinstance(t, dict) else str(t))))

    # B03 tests before code: the first commit whose test file names this story's criteria
    first_test = None
    for i, c in enumerate(commits):
        for f in c['files']:
            if f['status'] == 'D' or not is_test(f['path']) or not T.language_of(f['path']):
                continue
            text = show(repo, c['sha'], f['path']) or ''
            try:
                got = getattr(T, T.language_of(f['path'])['reader'])(text, f['path'])
            except (SyntaxError, ValueError, RecursionError):
                continue
            if any(t['ac'] in crit for t in got['tests']):
                first_test = i
                break
        if first_test is not None:
            break
    first_code = next((i for i, c in enumerate(commits) if any(is_code(f['path']) for f in c['files'])), None)
    if first_code is not None:
        c = commits[first_code]
        code_path = next(f['path'] for f in c['files'] if is_code(f['path']))
        if first_test is None:
            F.append(find('B03', 'fix', c['sha'][:12], f'The story changes code ({code_path}) and no commit adds a test '
                          f'that names a criterion of {st}.', f'Commit the failing tests first: "{st}: tests for AC-…".'))
        elif first_code < first_test:
            F.append(find('B03', 'fix', c['sha'][:12], f'Code came before its tests: "{c["subject"]}" changes '
                          f'{code_path} before the first commit whose tests name {st}\'s criteria.',
                          'Write the failing tests named by AC id first, in their own commit.'))
        elif first_code == first_test:
            F.append(find('B03', 'check', c['sha'][:12], f'Tests and code arrive in one commit ("{c["subject"]}"), so '
                          f'nothing shows the tests were written first.',
                          f'Commit the tests on their own first: "{st}: tests for AC-…".'))

    # B04 code writes only through database functions: every JS/TS/HTML file the story changes, anywhere; a test file
    # only when other code imports it
    imported = imported_paths(H)
    for path in live:
        if not SCAN_RX.search(path) or (is_test(path) and path not in imported):
            continue
        text = open(os.path.join(H, path), encoding='utf-8', errors='replace').read()
        for w in D.direct_writes(text):
            F.append(find('B04', 'fix', f'{path}:{w["line"]}', f'A direct {w["method"]} on table "{w["table"]}": every '
                          f'write goes through one database function (ADR-009).',
                          "await db.rpc('<action>', { … })  // the function checks the seat, the status and the version"))
        for w in D.loose_write_calls(text):
            F.append(find('B04', 'check', f'{path}:{w["line"]}', f'A .{w["method"]}( call in a file that also calls '
                          f'.from(: if it is a stored query builder or a table in a variable, it is a direct write.'))

    # B05 no grant, default privilege, role membership or policy lets a guest write; every new table is revoked
    story_sql = []
    for path in live:
        if not MIGRATION_RX.match(path):
            continue
        text = open(os.path.join(H, path), encoding='utf-8', errors='replace').read()
        story_sql.append(text)
        for g in D.write_grants(text):
            F.append(find('B05', 'fix', f'{path}:{g["line"]}', f'"{g["text"]}" lets {", ".join(g["roles"])} write '
                          + ('tables directly.' if g['kind'] != 'role' else
                             f'through role {", ".join(g["privileges"])}: a guest inherits whatever that role may do.'),
                          'Remove it; the write goes into the action\'s database function.'))
        for p in D.write_policies(text):
            F.append(find('B05', 'fix', f'{path}:{p["line"]}', f'Policy {p["name"]} on {p["table"]} allows '
                          f'{p["command"]} for {", ".join(p["roles"])}' + (' (no FOR clause means ALL)' if p['command'] == 'all'
                          else '') + ': a table accepts no direct write (ADR-009).',
                          'Make it "for select", or drop it and write through the action\'s function.'))
    for t in D.tables_without_revoke(story_sql):
        F.append(find('B05', 'fix', t['table'], f'{t["table"]} is created and these are not revoked: '
                      f'{", ".join(t["missing"])}. Supabase grants ALL on new tables to anon and authenticated.',
                      f'revoke insert, update, delete on {t["table"]} from anon, authenticated;'))

    # B06 every function the record names exists in a migration; every function a migration adds is named
    defined = set()
    mig_dir = os.path.join(H, 'supabase', 'migrations')
    for f in sorted(os.listdir(mig_dir)) if os.path.isdir(mig_dir) else []:
        if f.endswith('.sql'):
            defined |= {x['name'] for x in D.functions(open(os.path.join(mig_dir, f), encoding='utf-8',
                                                            errors='replace').read())}
    added_here = {x['name'] for s in story_sql for x in D.functions(s)}
    if isinstance(rec, dict) and isinstance(rec.get('functions'), list):
        named_fns = {str(x).lower().split('.')[-1] for x in rec['functions']}
        for fn in sorted(named_fns - defined):
            F.append(find('B06', 'fix', rec_json, f'The record names function {fn}, and no migration at head creates it.'))
        for fn in sorted(added_here - named_fns):
            F.append(find('B06', 'check', rec_json, f'A migration of this story creates {fn}, and the record does not '
                          f'list it: review-code attacks only the functions the record names.', f'Add "{fn}" to "functions".'))

    # B07 every commit cites the story; a straight line, no merge
    if not commits:
        F.append(find('B07', 'fix', f'{base_sha[:12]}..{head_sha[:12]}', 'No commit in the range: nothing to review.'))
    for c in commits:
        if c['merge']:
            F.append(find('B07', 'fix', c['sha'][:12], f'"{c["subject"]}" is a merge commit: its order says nothing '
                          f'about which change came first, so the story branch must be a straight line.',
                          f'git rebase {base_sha[:12]}'))
        if not re.search(r'\b' + re.escape(st) + r'\b', c['subject']):
            F.append(find('B07', 'fix', c['sha'][:12], f'"{c["subject"]}" does not cite {st}: the trace from the '
                          f'criterion to the commit breaks here.', f'{st}: {c["subject"]}'))

    # B08 built in order: read at base
    order = build_order(slice_text)
    slice_rel = f'docs/{app}/03-mvp-slice.md'
    if order is None:
        F.append(find('B08', 'fix', slice_rel, 'The slice or its "Build order" table can\'t be read at the story\'s '
                      'base, so nothing shows this story is next.'))
    elif not order['has_depends_on']:
        F.append(find('B08', 'fix', slice_rel, 'The Build order table has no "Depends on" column, so no dependency '
                      'can be checked.'))
    else:
        idx = next((i for i, r in enumerate(order['rows']) if r['st'] == st), None)
        if idx is None:
            F.append(find('B08', 'fix', slice_rel, f'{st} is not in the slice\'s build order: a story outside MVP 1 is '
                          f'built only through a change request.'))
        else:
            deps = set(order['rows'][idx]['depends_on'])
            earlier = [r['st'] for r in order['rows'][:idx]]
            for dep in list(dict.fromkeys(list(deps) + earlier)):
                good, why = review_state(repo, base_sha, app, dep)
                if good:
                    continue
                where = f'docs/{app}/reviews/code/{dep}.review.json'
                if dep in deps:
                    F.append(find('B08', 'fix', where, f'{st} depends on {dep}, whose review-code record {why}: a '
                                  f'dependency must be reviewed Ready before the story starts.', f'Finish {dep} first.'))
                else:
                    F.append(find('B08', 'check', where, f'{dep} comes earlier in the build order and its review-code '
                                  f'record {why}. It is not a declared dependency, so this is a Check.'))

    # B09 no secret in any commit's added lines (not only the net diff)
    log = git(repo, 'log', '-p', '--no-color', '--no-renames', '--no-ext-diff', '--text', '--format=',
              f'{base_sha}..{head_sha}', binary=True).decode('utf-8', 'replace')     # --text: binary files too
    seen = set()
    for h in S.scan_diff(log):
        key = (h['file'], h['pattern'], h['preview'])
        if key in seen:
            continue
        seen.add(key)
        F.append(find('B09', 'fix', f'{h["file"]}:{h["line"]}', f'A {h["pattern"]} ({h["preview"]}) was added in a '
                      f'commit of this story. Removing it later does not remove it from history: rewrite the branch, '
                      f'rotate the key, and read it from the environment or a server secret.'))

    # B09 also: no secret in a commit message (subject or body) of the range
    msgs = git(repo, 'log', '--format=%H%x1f%B%x1e', f'{base_sha}..{head_sha}')
    for chunk in msgs.split('\x1e'):
        chunk = chunk.strip('\n')
        if '\x1f' not in chunk:
            continue
        sha, body = chunk.split('\x1f', 1)
        for h in S.scan_text(body, f'commit {sha[:12]} message'):
            key = (h['file'], h['pattern'], h['preview'])
            if key in seen:
                continue
            seen.add(key)
            F.append(find('B09', 'fix', f'{h["file"]}:{h["line"]}', f'A {h["pattern"]} ({h["preview"]}) is in the message '
                          f'of a commit of this story. A message stays in history like a file: reword the commit, rotate '
                          f'the key.', f'git rebase -i {base_sha[:12]} (reword), then rotate the key.'))

    # B10 the build record, read at head
    if rec is None:
        F.append(find('B10', 'check', rec_json, 'No build record committed at head yet. Write it with '
                      'write_record.py once every other rule reads 0 Fix, and commit it; review-code will not start '
                      'without it.'))
    elif rec == 'unreadable':
        F.append(find('B10', 'fix', rec_json, 'The build record is not valid JSON.'))
    else:
        for p in validate_record(rec, repo, app, st, pack, base_sha, H, B):
            F.append(find('B10', 'fix', rec_json, p))
        rh = resolve(repo, rec.get('head') if isinstance(rec.get('head'), str) else None)
        if rh and rh != head_sha:
            if git(repo, 'merge-base', '--is-ancestor', rh, head_sha, ok_fail=True) is None:
                F.append(find('B10', 'fix', rec_json, f'The record\'s head {rh[:12]} is not in this branch.'))
            else:
                # after the record's head only this story's hand-over files may change (review-code K20 agrees)
                hand_over = (f'docs/{app}/build/{st}/', f'docs/{app}/build/{st}.build.')
                for c in commits_in(repo, rh, head_sha):
                    extra = [f['path'] for f in c['files'] if not f['path'].startswith(hand_over)]
                    if extra:
                        F.append(find('B10', 'fix', c['sha'][:12], f'"{c["subject"]}" comes after the record\'s head and '
                                      f'changes {", ".join(extra)}: only docs/{app}/build/{st}… may follow the record\'s '
                                      f'head, so the record is stale.', 'Run write_record.py again.'))
        if not os.path.isfile(os.path.join(H, rec_md)):
            F.append(find('B10', 'fix', rec_md, 'The record\'s .md is not committed: write both with write_record.py.'))

    # B11 the tests pass, from the reports committed at head
    rdir = os.path.join(H, 'docs', app, 'build', st)
    reports = sorted(os.path.join(rdir, f) for f in (os.listdir(rdir) if os.path.isdir(rdir) else [])
                     if REPORT_RX.search(f))
    if not reports:
        F.append(find('B11', 'fix', f'docs/{app}/build/{st}/', 'No test report committed: nothing shows the tests pass.',
                      f'npx vitest run --reporter=json --outputFile=docs/{app}/build/{st}/vitest.json, then commit it.'))
    else:
        try:
            results = R.load_all(reports)
            # a test marked to fail (test.fails / it.fails / test.fail) reports "passed" when its body FAILED: its
            # result proves the opposite of the criterion, so it is never counted as passing proof
            inverted = {(t['ac'], t['title']) for t in found['tests'] if t.get('inverted')}
            results = [r for r in results if not (r['status'] == 'passed' and (r['ac'], r['title']) in inverted)]
            bc = R.by_criterion(prd, results, [st])
            for r in results:
                if r['status'] == 'failed' and r['ac'] not in deferred:
                    F.append(find('B11', 'fix', 'test report', f'"{r["name"]}"' + (f' [{r["project"]}]' if r['project'] else '')
                                  + ' failed.'))
            for k, v in {**bc['criteria'], **bc['rows']}.items():
                if k.split(' ')[0] in deferred:
                    continue
                if v in ('no result', 'skipped only'):
                    F.append(find('B11', 'fix', k, f'{k}: {v} in the test reports, so nothing shows it passes.'))
            for ac in closing:
                v = R.verdict([r for r in results if r['ac'] == ac])
                if v != 'passed':
                    F.append(find('B11', 'fix', ac, f'The slice says {ac} closes with {st}, and in this story\'s reports '
                                  f'it reads "{v}".', f'Make the {ac} tests pass and keep them in this run.'))
        except R.ReportError as e:
            F.append(find('B11', 'fix', f'docs/{app}/build/{st}/', f'A test report can\'t be read: {e}'))

    # B12 the builder never edits what binds it, what judges it, or the lifecycle itself
    for path in sorted(changed):
        why = None
        doc = f'docs/{app}/'
        if path == prd_rel or path == slice_rel or re.match(re.escape(doc) + r'0\d-[^/]+$', path):
            why = 'the lifecycle documents bind the build; a gap goes back to the owner (stop and ask), not into an edit'
        elif path.startswith(tuple(doc + d for d in ('gates/', 'reviews/', 'adr/', 'prototype/', 'wireframes/'))):
            why = 'gate records, reviews, decisions and the prototype are written by their own skills and the owner'
        elif path.startswith(doc + 'packs/') and not os.path.basename(path).startswith(st + '.pack.'):
            why = 'another story\'s pack is not this story\'s to change'
        elif path.startswith(doc + 'build/') and not (path.startswith(f'{doc}build/{st}/')
                                                    or os.path.basename(path).startswith(st + '.build.')):
            why = 'another story\'s build record and evidence are not this story\'s to change'
        elif path.startswith(GUARDED_PREFIXES) or os.path.basename(path) in GUARDED_NAMES:
            why = 'the repo\'s rules (CLAUDE.md, .claude/), the skills, CI (.github/), git attributes, the lifecycle ' \
                  'and the program plan are not changed by a story (a change request is)'
        elif path.startswith('policy/') and exists_at(repo, base_sha, path):
            why = 'the policy rules carry their sources; a story may add the rules file it builds, never change one ' \
                  'that existed before it'
        if why:
            F.append(find('B12', 'fix', path, f'The story changes {path}: {why}.'))

    # B14 Playwright projects declare their width where release-gate reads it (metadata.viewportWidth, G12)
    cfg = next((c for c in PLAYWRIGHT_CONFIGS if os.path.isfile(os.path.join(H, c))), None)
    widths = []
    if cfg:
        text = open(os.path.join(H, cfg), encoding='utf-8', errors='replace').read()
        widths = [int(w) for w in VIEWPORT_WIDTH_RX.findall(D.strip_js_comments(text))]
    if 360 not in widths or not any(w >= 1024 for w in widths):
        F.append(find('B14', 'check', cfg or 'app/playwright.config.ts',
                      ('No Playwright config is committed at head' if not cfg else
                       f'The Playwright projects declare metadata.viewportWidth {widths or "nowhere"}') +
                      ': release-gate reads each project\'s width only from metadata.viewportWidth and needs one at 360 '
                      'and one at a laptop size (1024 or more), or G12 fails even when the tests pass.',
                      "{ name: 'phone-360', use: { viewport: { width: 360, height: 740 } }, metadata: { viewportWidth: 360 } }, "
                      "{ name: 'laptop', use: { viewport: { width: 1280, height: 800 } }, metadata: { viewportWidth: 1280 } }"))

    fix = sum(f['grade'] == 'fix' for f in F)
    return {
        'schema': SCHEMA_CHECK, 'story': st, 'app': app, 'repo': repo, 'base': base_sha, 'head': head_sha,
        'commits': len(commits), 'status': 'Needs work' if fix else 'Rules pass',
        'counts': {'fix': fix, 'check': sum(f['grade'] == 'check' for f in F)},
        'trace': {'criteria': f'{cov["criteria"]["covered"]} of {cov["criteria"]["total"]}',
                  'rows': f'{cov["rows"]["covered"]} of {cov["rows"]["total"]}'},
        'deferred': sorted(deferred), 'closes_here': closing,
        'reports': [rel(p) for p in reports],
        'record': rec_json if rec is not None else None,
        'findings': sorted(F, key=lambda f: (f['grade'] != 'fix', f['rule'], f['where'])),
    }


def render(rep):
    L = [f'{rep["story"]} · {rep["status"]} · Fix {rep["counts"]["fix"]} · Check {rep["counts"]["check"]} · '
         f'tests named: criteria {rep["trace"]["criteria"]}, rows {rep["trace"]["rows"]} · '
         f'{rep["commits"]} commits {rep["base"][:7]}..{rep["head"][:7]} (read from git, not the working tree)']
    for f in rep['findings']:
        L.append(f'  {f["grade"].upper():5} {f["rule"]}  {f["where"]}  {f["message"]}')
        if f.get('suggested'):
            L.append(f'        → {f["suggested"]}')
    L.append('This is the builder\'s self-check. The story is not done: review-code decides in a fresh context.')
    return '\n'.join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('prd')
    ap.add_argument('story')
    ap.add_argument('--main', default='main')
    ap.add_argument('--head', default='HEAD')
    ap.add_argument('--repo')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    try:
        rep = check(a.prd, a.story, a.repo, a.head, a.main)
    except (CheckError, SP.PackError) as e:
        print(f'!! {e}', file=sys.stderr)
        return 2
    print(json.dumps(rep, indent=1, sort_keys=True) if a.json else render(rep))
    return 1 if rep['counts']['fix'] else 0


if __name__ == '__main__':
    sys.exit(main())

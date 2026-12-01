#!/usr/bin/env python3
"""review-code: the checker for one built story. It never runs in the session that wrote the code.

  check_code.py ST-01 --app travel --reviewer-session ID                      rule pass → reviews/code/ST-01.rules.*
  check_code.py ST-01 --app travel --reviewer-session ID --stub > j.json      the criteria a fresh reviewer answers
  check_code.py ST-01 --app travel --reviewer-session ID --judgments j.json   rule pass + judgments → ST-01.review.*
  options: --repo DIR (default: the folder above this skill that holds sdlc/) · --main BRANCH (default main) ·
           --base REF (default: merge-base of --main and the record's head) · --prd PATH (in the head tree) ·
           --reports FILE ... · --tests PATH ... (in the head tree) · --json (print the record) · --quiet

**Everything is read from git, never from the working tree**, the same way build-story's self-check reads it
(`compute_base`, `snapshot`, `deferrals_in_slice` and `build_order` are imported from
build-story/tools/check_story.py):
  the build record                    at HEAD (build-story commits it after head: "ST-nn: build record")
  code, tests, the PRD, the pack,     a snapshot of the record's head
  reports, screenshots
  the slice, the prototype, the ADRs  a snapshot of the base (what the gates approved)
  the diff and every commit's lines   git diff / git log -p base..head, read as text, no renames; head..HEAD too
The base is computed (merge-base of --main and head), never taken from the record: the record's base must equal it.

Rule ids K01–K28 (reference/review_rules.md). Judgment criteria J1–J8 (reference/rubric_code.md), answered by a
fresh reviewer with a quote the script finds: a J1–J7 pass in the head side of the diff; a J8 pass also in the pack or
the build record; a check or a fix also in the pack or the removed lines. No quote may come from a diff marker line.
Exit code: 0 Rules pass (rule run) or Ready (judged run) · 1 otherwise · 2 an input can't be read (no build record at
HEAD, no PRD, a head that is not a commit, no base, an unreadable report or judgments file). On exit 2 nothing is
written.
"""
import sys
sys.dont_write_bytecode = True       # before any other import: no __pycache__ in the skills folder
import argparse, datetime as dt, hashlib, importlib.util, json, os, re, shutil, subprocess, tarfile, io, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.dirname(os.path.dirname(HERE))
REF = os.path.join(os.path.dirname(HERE), 'reference')


def shared(name):
    """A module of _shared, loaded by path once (so `python3 -I` works and the error classes are one class)."""
    key = '_shared_' + name
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, os.path.join(SKILLS, '_shared', name + '.py'))
        sys.modules[key] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[key])
    return sys.modules[key]


def maker(name, path):
    """A tool of another skill, loaded by path once: the checker reads the same facts the maker reads."""
    key = '_maker_' + name
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, os.path.join(SKILLS, path))
        sys.modules[key] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[key])
    return sys.modules[key]


P, SP, T, R, S, D = (shared(n) for n in ('prd', 'story_pack', 'ac_tests', 'test_report', 'secret_scan', 'db_rules'))
CS = maker('check_story', 'build-story/tools/check_story.py')

SCHEMA = 'review-code/1'
RECORD_SCHEMA = 'build-story/1'
READY_FOR_REVIEW = 'ready for review'
MIN_QUOTE_CHARS = 12          # the same bar as review-doc: a quote must point at one place
MIN_QUOTE_WORDS = 2
SAME_QUOTE_NOTE = 3
SCREENSHOT_WIDTHS = (360, 720, 1080)   # 360 CSS pixels at a device pixel ratio of 1, 2 or 3 (PNG header only)
SESSION_ID = re.compile(r'^[a-z0-9][a-z0-9_-]{7,}$')   # a session id shape (UUID-like), after strip + casefold
RECORD_ONLY_CRITERION = 'J8'           # the one criterion that judges the build record itself
CODE_CRITERIA = {f'J{i}' for i in range(1, 8)}   # a pass on these rests on the code: the head side of the diff
RECORD_FIELDS = {  # field: (type, required)
    'schema': (str, True), 'story': (str, True), 'prd_sha256': (str, True), 'pack': (str, False),
    'base': (str, True), 'head': (str, True), 'commits': (list, True), 'tests': (list, True),
    'functions': (list, True), 'migrations': (list, True), 'screens': (list, True), 'author': (dict, True),
    'not_done': (list, True), 'status': (str, True), 'reports': (list, False), 'deferred': (list, False),
}
CODE_FILE = re.compile(r'\.(?:[cm]?[jt]sx?|vue|svelte|sql|py)$')
APP_CODE = re.compile(r'\.(?:[cm]?[jt]sx?|vue|svelte)$')
UI_FILE = re.compile(r'^app/src/.*\.(?:tsx|jsx|vue|svelte|html)$')
TEST_FILE = re.compile(r'(?:^|/)(?:tests?|__tests__|e2e)/|\.(?:test|spec)\.[cm]?[jt]sx?$|(?:^|/)test_[^/]*\.py$')
IGNORED_OK = re.compile(r'(?:^|/)(?:node_modules|dist|build|coverage|playwright-report|test-results|\.supabase|'
                        r'__pycache__|logs)(?:/|$)|(?:^|/)\.env(?:\..*)?$|\.(?:log|pyc)$|(?:^|/)\.DS_Store$')
# The direct-write, grant, policy, function and table patterns live in _shared/db_rules.py (shared with build-story),
# so the maker and the checker never disagree on what a direct write is. Only the RLS line is read here.
SQL_RLS = re.compile(r'\balter\s+table\s+(?:only\s+)?(?:if\s+exists\s+)?(?P<name>' + D._QNAME + r')\s+enable\s+row\s+level\s+security',
                     re.I)
ST_ID = re.compile(r'\bST-\d{2}\b')
GIT_C = ['-c', 'core.quotePath=false']
DIFF_FLAGS = ['--no-color', '--text', '--no-textconv', '--no-ext-diff', '--no-renames', '--src-prefix=a/', '--dst-prefix=b/']
NOT_CHECKED = [
    'That each "no" cell of "Who may do what" this story touches is refused by a request sent straight to the server: '
    'K23 checks a security test names the row, not what the test does.',
    'What the screenshots show: a person compares each one with its prototype screen (table above).',
    'Where the test reports came from: the script reads the reports committed at head (and any given with --reports); '
    'it does not prove CI produced them from that commit (K22 only cross-checks their test names against the tests at head).',
    'Whether each test asserts its criterion\'s Then: J1.',
]


class InputError(Exception):
    pass


class Findings:
    def __init__(self):
        self.items = []

    def add(self, rule, grade, where, message, suggested=None, quote=None):
        fid = hashlib.sha1(f'{rule}|{where}|{message}'.encode()).hexdigest()[:8]
        self.items.append({'id': fid, 'rule': rule, 'grade': grade, 'where': where, 'message': message,
                           'quote': quote, 'suggested': suggested, 'source': 'rule'})


# ── git ──────────────────────────────────────────────────────────────────────
def find_repo(start):
    d = os.path.abspath(start)
    while True:
        if os.path.isdir(os.path.join(d, 'sdlc')):
            return d
        if os.path.dirname(d) == d:
            return None
        d = os.path.dirname(d)


def git(repo, *args, ok_fail=False, binary=False):
    p = subprocess.run(['git', '-C', repo, *GIT_C, *args], capture_output=True, text=not binary,
                       **({} if binary else {'errors': 'replace'}))
    if p.returncode:
        if ok_fail:
            return None
        err = p.stderr.decode('utf-8', 'replace') if binary else p.stderr
        raise InputError(f'git {" ".join(args)}: {err.strip() or "failed"}')
    return p.stdout


def resolve_ref(repo, ref):
    """The commit sha a ref names, or '' when it names none."""
    if not isinstance(ref, str) or not ref:
        return ''
    out = git(repo, 'rev-parse', '--verify', '--quiet', f'{ref}^{{commit}}', ok_fail=True)
    return out.strip() if out else ''


def snapshot(repo, rev, into):
    """The tree of `rev` in a folder: build-story's `snapshot()`. When its safe extraction refuses a member (a symlink
    that points outside the tree), extract again without links; K28 reports the link."""
    try:
        return CS.snapshot(repo, rev, into)
    except CS.CheckError as e:
        raise InputError(str(e))
    except (tarfile.TarError, OSError):
        # Copied from build-story's snapshot() minus links (check_story.py, snapshot): the minimum to go on.
        shutil.rmtree(into, ignore_errors=True)
        data = git(repo, 'archive', '--format=tar', rev, binary=True)
        with tarfile.open(fileobj=io.BytesIO(data)) as tf:
            tf.extractall(into, members=[m for m in tf.getmembers() if not (m.issym() or m.islnk())], filter='data')
        return into


def prune_links(root, docs):
    """Remove from a snapshot every symbolic link that dangles, leaves the tree or points into the hand-over files:
    nothing is read through such a link (K28 reports each one the range adds)."""
    root_real = os.path.realpath(root)
    hand = os.path.join(root_real, docs, 'build') + os.sep
    for d, dirs, files in os.walk(root):
        for n in files + dirs:
            p = os.path.join(d, n)
            if os.path.islink(p):
                real = os.path.realpath(p)
                if not os.path.exists(real) or not real.startswith(root_real + os.sep) or real.startswith(hand):
                    os.unlink(p)


def name_status(repo, base, head):
    """[(status letter, path)] for base..head with no rename detection, paths raw (NUL-separated, unquoted)."""
    out = git(repo, 'diff', '--name-status', '-z', '--no-renames', f'{base}..{head}')
    toks, res, bad = out.split('\0'), [], []
    i = 0
    while i < len(toks):
        t = toks[i]
        if not t:
            i += 1
            continue
        if re.fullmatch(r'[ADMTUX]\d*', t) and i + 1 < len(toks) and toks[i + 1]:
            res.append((t[0], toks[i + 1]))
            i += 2
        else:
            bad.append(t)
            i += 1
    return res, bad


def read_commits(repo, base, head):
    out = git(repo, 'log', '--topo-order', '--format=%H%x1f%s%x1f%b%x1e', f'{base}..{head}')
    commits = []
    for chunk in out.split('\x1e'):
        chunk = chunk.strip('\n')
        if not chunk:
            continue
        sha, subject, body = (chunk.split('\x1f') + ['', ''])[:3]
        commits.append({'sha': sha, 'subject': subject, 'body': body.strip()})
    return commits


def parse_file_diff(text):
    """One file's diff: {'added': [(line_no, text)], 'removed': [text], 'context': [(line_no, text)],
    'head_hunks': [[(line_no, text)]], 'binary': bool, 'header': bool}. Line numbers are on the head side.
    `head_hunks` holds each hunk's added and unchanged lines, so a quote is read in the file's own line order."""
    f = {'added': [], 'removed': [], 'context': [], 'head_hunks': [], 'binary': False, 'header': False}
    new_no, in_hunk = 0, False
    for raw in text.splitlines():
        if raw.startswith('diff --git '):
            f['header'] = True
            in_hunk = False
            continue
        if not in_hunk:
            if raw.startswith('Binary files') or raw.startswith('GIT binary patch'):
                f['binary'] = True
            if raw.startswith('@@'):
                in_hunk = True
            else:
                continue
        if raw.startswith('@@'):
            m = re.match(r'^@@ -\d+(?:,\d+)? \+(\d+)', raw)
            new_no = int(m.group(1)) - 1 if m else 0
            f['head_hunks'].append([])
        elif raw.startswith('+'):
            new_no += 1
            f['added'].append((new_no, raw[1:]))
            f['head_hunks'][-1].append((new_no, raw[1:]))
        elif raw.startswith('-'):
            f['removed'].append(raw[1:])
        elif raw.startswith(' '):
            new_no += 1
            f['context'].append((new_no, raw[1:]))
            f['head_hunks'][-1].append((new_no, raw[1:]))
    return f


def read_diff(repo, base, head, F):
    """{'files': {path: {...status, added, removed, context, binary}}} for base..head, one git diff per path so a
    path with spaces or non-ASCII letters is never split from its header."""
    entries, bad = name_status(repo, base, head)
    if bad:
        F.add('K18', 'Fix', 'git diff --name-status', f'Part of the file list could not be read ({", ".join(repr(b) for b in bad[:3])}).',
              'Check the range for unusual file names; the review must see every file.')
    files = {}
    for st, path in entries:
        # --literal-pathspecs: a path such as app/src/[id].tsx is a file name, never a glob that also matches i.tsx
        text = git(repo, '--literal-pathspecs', 'diff', *DIFF_FLAGS, '-U3', base, head, '--', path)
        f = parse_file_diff(text)
        f['status'] = {'A': 'added', 'D': 'deleted'}.get(st, 'modified')
        if not f['header'] and st != 'T':
            F.add('K18', 'Fix', path, 'The diff of this file has no header that can be read, so its lines can\'t be checked.',
                  'Check the file name and the attributes that apply to it.')
        files[path] = f
    return {'files': files}


# ── inputs ───────────────────────────────────────────────────────────────────
def png_width(path):
    """The width of a PNG from its header, or None when the file is not a PNG. The header only: the image is not
    decoded."""
    try:
        with open(path, 'rb') as f:
            head = f.read(24)
    except OSError:
        return None
    if len(head) < 24 or head[:8] != b'\x89PNG\r\n\x1a\n' or head[12:16] != b'IHDR':
        return None
    return int.from_bytes(head[16:20], 'big')


def default_reports(app, sid):
    base = f'docs/{app}/build'
    return [f'{base}/{sid}/vitest.json', f'{base}/{sid}/playwright.json', f'{base}/{sid}/junit.xml',
            f'{base}/{sid}.vitest.json', f'{base}/{sid}.playwright.json']


def cites(text, ident):
    """True when `text` names `ident` as a whole id (AC-01.1 is not AC-01.10)."""
    return re.search(r'(?<![\w.])' + re.escape(ident) + r'(?![\w])(?!\.\d)', text) is not None


def norm_session(s):
    return s.strip().casefold() if isinstance(s, str) else ''


def read_text(root, rel):
    p = os.path.join(root, rel)
    if not os.path.isfile(p):
        return None
    return open(p, encoding='utf-8', errors='replace').read()


def approved_input(docs, path):
    """True for a path the story may not change: the PRD and the other numbered lifecycle docs, the prototype, the
    wireframes, the ADRs, the gate records, the reviews of the lifecycle documents (not `reviews/code/`, which
    review-code writes), and everything build-story's B12 guards outside docs/<app>/ (its GUARDED_PREFIXES and
    GUARDED_NAMES: .claude/, .github/, sdlc/, program/, and CLAUDE.md or .gitattributes in any folder). Compared without
    case, so `Prototype/` is the prototype too."""
    p, d = path.casefold(), docs.casefold()
    if re.fullmatch(re.escape(d) + r'/\d\d-[^/]+', p):
        return True
    if p.startswith(f'{d}/reviews/') and not p.startswith(f'{d}/reviews/code/'):
        return True
    if p.startswith(tuple(f'{d}/{x}/' for x in ('prototype', 'wireframes', 'adr', 'gates'))):
        return True
    return p.startswith(tuple(x.casefold() for x in CS.GUARDED_PREFIXES)) \
        or p.rsplit('/', 1)[-1] in {n.casefold() for n in CS.GUARDED_NAMES}


# ── the rule pass ────────────────────────────────────────────────────────────
def rule_pass(sid, app, repo, opts, F, tmp):
    """Every K rule. Returns the context the judged pass and the record need."""
    docs = f'docs/{app}'
    rec_rel = f'{docs}/build/{sid}.build.json'

    # the record, committed at HEAD
    text = git(repo, 'show', f'HEAD:{rec_rel}', ok_fail=True)
    if text is None:
        raise InputError(f'{rec_rel}: no build record committed at HEAD. build-story commits it when a story is ready '
                         'for review.')
    try:
        rec = json.loads(text)
    except ValueError as e:
        raise InputError(f'{rec_rel} at HEAD: not JSON ({e})')
    if not isinstance(rec, dict):
        raise InputError(f'{rec_rel} at HEAD: not a JSON object')

    # K01 the build record has the shape build-story writes
    bad = []
    for k, (typ, req) in RECORD_FIELDS.items():
        if k not in rec:
            if req:
                bad.append(f'`{k}` is missing')
        elif not isinstance(rec[k], typ):
            bad.append(f'`{k}` is not a {typ.__name__}')
    if isinstance(rec.get('schema'), str) and rec['schema'] != RECORD_SCHEMA:
        bad.append(f'`schema` is "{rec["schema"]}", not "{RECORD_SCHEMA}"')
    if isinstance(rec.get('story'), str) and rec['story'] != sid:
        bad.append(f'`story` is {rec["story"]}, not {sid}')
    for i, s in enumerate(rec.get('screens') or []):
        if not isinstance(s, dict) or not s.get('screen'):
            bad.append(f'screens[{i}] has no `screen`')
    rec_tests = []
    for t in rec.get('tests') or []:
        f = t.get('file') if isinstance(t, dict) else t if isinstance(t, str) else None
        if isinstance(f, str):
            if os.path.normpath(f).replace(os.sep, '/').startswith(f'{docs}/build/'):
                bad.append(f'test file {f} sits under {docs}/build/ (hand-over files, not tests)')
            else:
                rec_tests.append(os.path.normpath(f).replace(os.sep, '/'))
    if bad:
        F.add('K01', 'Fix', rec_rel, 'The build record is not in the shape build-story writes: ' + '; '.join(bad) + '.',
              'Rerun build-story\'s close step so it writes the record again; never edit the record by hand.')

    # K02 status
    if rec.get('status') != READY_FOR_REVIEW:
        F.add('K02', 'Fix', rec_rel, f'The record says status "{rec.get("status")}", not "{READY_FOR_REVIEW}": the builder '
              'has not handed the story over.', 'Review only a story whose record says "ready for review".')

    # head from the record; base computed the build-story way (K27)
    head = resolve_ref(repo, rec.get('head'))
    if not head:
        raise InputError(f'{rec_rel}: head "{rec.get("head")}" is not a commit in {repo}')
    try:
        base = CS.compute_base(repo, head, opts.main, opts.base)
    except CS.CheckError as e:
        raise InputError(str(e))
    rb = resolve_ref(repo, rec.get('base'))
    if rb != base:
        F.add('K27', 'Fix', rec_rel, f'The record\'s base ({rec.get("base")!r}'
              + (f' = {rb[:10]}' if rb else ', not a commit') + f') is not the story\'s branch point {base[:10]} '
              f'(merge-base of {opts.base or opts.main} and head). Commits between them would never be reviewed.',
              'Let build-story\'s write_record.py compute the base; never type it.')
    now = resolve_ref(repo, 'HEAD')
    handover = f'{docs}/build/{sid}'

    # K20 the checked-out commit is head, or only this story's hand-over files follow it; the tree is clean
    after = []
    if now != head:
        is_anc = subprocess.run(['git', '-C', repo, 'merge-base', '--is-ancestor', head, now]).returncode == 0
        after = [p for _, p in name_status(repo, head, now)[0]] if is_anc else []
        if not is_anc or [p for p in after if not p.startswith(handover)]:
            F.add('K20', 'Fix', 'HEAD', f'The checked-out commit ({now[:10]}) is not the record\'s head ({head[:10]}), and '
                  f'what follows head is not only {handover}… hand-over files.',
                  f'Check out the story branch as build-story left it (code at head, then "{sid}: build record").')
    status = git(repo, 'status', '--porcelain', '-z', '--untracked-files=all', '--ignored')
    dirty, ignored = [], []
    for ent in status.split('\0'):
        if len(ent) < 4:
            continue
        code, path = ent[:2], ent[3:]
        if path.startswith((handover, f'{docs}/reviews/code/')):
            continue
        if code == '!!':
            if not IGNORED_OK.search(path) and path.startswith(('app/', 'supabase/')) \
                    and (TEST_FILE.search(path) or CODE_FILE.search(path)):
                ignored.append(path)
        else:
            dirty.append(path)
    if dirty or ignored:
        F.add('K20', 'Fix', 'working tree', f'{len(dirty) + len(ignored)} file(s) differ from the commit on disk'
              + (f', {len(ignored)} of them git-ignored code or tests' if ignored else '') + f' ({", ".join((dirty + ignored)[:5])}'
              + (' …' if len(dirty) + len(ignored) > 5 else '') + '). The review reads git, but tests run from this tree '
              'would not be the tests of the commit.', f'Commit or remove them; only {handover}… and reviews/code/ may differ.')

    # the trees the review reads: head (code, tests, PRD, pack, reports, screenshots) and base (slice, prototype, ADRs)
    H = snapshot(repo, head, os.path.join(tmp, 'head'))
    B = snapshot(repo, base, os.path.join(tmp, 'base'))
    prune_links(H, docs)
    prune_links(B, docs)
    prd_path = os.path.join(H, opts.prd or f'{docs}/01-prd.md')
    try:
        prd = P.parse_prd(prd_path)
    except P.PrdError as e:
        raise InputError(f'{opts.prd or docs + "/01-prd.md"} at head: the PRD can\'t be read ({e})')
    if sid not in prd['stories']:
        raise InputError(f'{sid} is not a story in the PRD at head')
    story = prd['stories'][sid]
    mine = [c['id'] for c in story['criteria']]

    diff = read_diff(repo, base, head, F)
    commits = read_commits(repo, base, head)
    changed = sorted(diff['files'])

    # K26 no merge commit in the range: the history scan (K10) reads each commit's own added lines, and a merge has none
    merges = [x for x in git(repo, 'rev-list', '--merges', f'{base}..{head}').split() if x]
    if merges:
        F.add('K26', 'Fix', f'{base[:10]}..{head[:10]}', f'{len(merges)} merge commit(s) in the range ({", ".join(m[:10] for m in merges[:3])}): '
              'lines a merge brings in are not read by the per-commit secret scan, and the story is not one line of work.',
              'Rebase the story onto base so the range is a straight line of commits.')

    # K17 something to review besides hand-over files and packs
    work = [p for p in changed if not p.startswith((f'{docs}/build/', f'{docs}/packs/'))]
    if not work:
        F.add('K17', 'Fix', f'{base[:10]}..{head[:10]}', 'Nothing to review: the range changes no file outside '
              f'{docs}/build/ and {docs}/packs/.', 'Point the record at the commits that hold the story\'s code.')

    # K18 the diff must be readable as text
    for path, f in diff['files'].items():
        if f['binary'] and CODE_FILE.search(path):
            F.add('K18', 'Fix', path, 'A code or SQL file shows only as "Binary files differ": its lines can\'t be checked.',
                  'Commit it as text (check .gitattributes) and run again.')
        if path == '.gitattributes' or path.endswith('/.gitattributes'):
            F.add('K18', 'Fix', path, 'The range changes .gitattributes, which can hide a file\'s lines from a diff.',
                  'Change .gitattributes in its own reviewed change, never inside a story.')

    # K19 the approved inputs stay as approved
    for path in changed:
        if approved_input(docs, path):
            F.add('K19', 'Fix', path, 'The story\'s commits change an approved input (a lifecycle document such as the PRD or '
                  'the slice, the prototype, a wireframe, an ADR, a gate record, a document review, the program plan, or '
                  'what binds the builder: CLAUDE.md, .claude/, sdlc/, .github/, .gitattributes). The story would then be '
                  'checked against text the gate never approved.',
                  'Change it through its own maker skill and gate (or a change request); keep the story\'s range to code.')

    # K28 no symlink in the range that points into hand-over files or out of the repository
    for path in changed:
        if diff['files'][path]['status'] == 'deleted':
            continue
        ls = git(repo, 'ls-tree', '-z', head, '--', path) or ''
        if ls.startswith('120000 '):
            target = git(repo, 'cat-file', 'blob', f'{head}:{path}', ok_fail=True) or ''
            resolved = os.path.normpath(os.path.join(os.path.dirname(path), target)).replace(os.sep, '/')
            if os.path.isabs(target) or resolved.startswith('..') or resolved.startswith(f'{docs}/build/'):
                F.add('K28', 'Fix', path, f'A symbolic link to {target!r}, which is '
                      + ('under the hand-over folder' if resolved.startswith(f'{docs}/build/') else 'outside the repository')
                      + ': what it points at is not reviewed code.', 'Commit the file itself.')

    # K03 the pack is this story's, at its path, and what the PRD gives now; the record was built from this PRD
    pack_rel = f'{docs}/packs/{sid}.pack.json'
    pack_path = os.path.join(H, pack_rel)
    if isinstance(rec.get('pack'), str) and os.path.normpath(rec['pack']) != os.path.normpath(pack_rel):
        F.add('K03', 'Fix', rec_rel, f'The record names the pack {rec["pack"]}; the story\'s pack is {pack_rel}.',
              'Build the story from its own pack.')
    ok, reasons = SP.check_pack(pack_path, prd_path, prd)
    try:
        pk = json.load(open(pack_path, encoding='utf-8')) if os.path.isfile(pack_path) else {}
    except ValueError:
        pk = {}
    pack_story = (pk.get('story') or {}).get('id') if isinstance(pk.get('story'), dict) else None
    if os.path.isfile(pack_path) and pack_story != sid:
        ok, reasons = False, [f'the pack at {pack_rel} is the pack of {pack_story}, not {sid}.']
    if not ok:
        F.add('K03', 'Fix', pack_rel, 'The story pack at head is missing, stale or another story\'s: ' + ' '.join(reasons),
              f'Rebuild the pack (`story_pack.py {docs}/01-prd.md {sid}`), and check the code against it.')
    if isinstance(rec.get('prd_sha256'), str) and rec['prd_sha256'] != prd['sha256']:
        F.add('K03', 'Fix', rec_rel, f'The story was built from another PRD text: the record says sha256 '
              f'{rec["prd_sha256"][:12]}…, the PRD at head is {prd["sha256"][:12]}… (v{prd["version"]}).',
              'Rebuild the pack from the current PRD and check what changed for this story before reviewing.')
    pack_texts = []
    for p in (pack_rel, pack_rel[:-5] + '.md'):
        t = read_text(H, p)
        if t is not None:
            pack_texts.append((p, t))

    # K04 a generator never grades its own work (the session ids are self-declared; see SKILL.md)
    author = (rec.get('author') or {}).get('session') if isinstance(rec.get('author'), dict) else None
    rv, au = norm_session(opts.reviewer), norm_session(author)
    if not rv:
        F.add('K04', 'Fix', 'reviewer', 'No reviewer session was given, so nothing shows that the reviewer is not the author.',
              'Run review-code from a fresh session and pass its id with --reviewer-session.')
    elif not SESSION_ID.match(rv):
        F.add('K04', 'Fix', 'reviewer', f'"{opts.reviewer}" is not a session id (at least 8 letters, digits, - or _).',
              'Pass the reviewing session\'s own id.')
    if not au:
        F.add('K04', 'Fix', rec_rel, 'The record names no author session, so nothing shows the reviewer is someone else.',
              'build-story writes `author.session`; rerun its close step.')
    elif rv and rv == au:
        F.add('K04', 'Fix', 'reviewer', f'The reviewer session is the author\'s ({author}): a generator never grades its own work.',
              'Run review-code from a fresh session that did not write this story.')

    # K05 / K16 every criterion and cited row of this story has a test at head whose name cites it
    test_paths = opts.tests or [d for d in ('app', 'supabase', 'tests') if os.path.isdir(os.path.join(H, d))]
    test_paths = list(dict.fromkeys(test_paths + [f for f in rec_tests if os.path.isfile(os.path.join(H, f))
                                                  and not any(f.startswith(d + '/') for d in test_paths)]))
    try:
        found = T.scan_files([os.path.join(H, p) for p in test_paths])
    except Exception as e:
        raise InputError(f'the tests at head can\'t be read ({e})')
    for e in found.get('errors', []):
        raise InputError(f'the tests at head can\'t be read: {e}')
    cov = T.coverage(prd, found, [sid])
    rel = lambda p: os.path.relpath(p, H) if os.path.isabs(p) else p
    ours = lambda name: any(cites(name, a) for a in mine) or bool(re.match(r'AC-' + sid[3:] + r'\.\d', name.split(' > ')[-1]))
    # A criterion the approved slice (at base) defers to a later story has its test written now and skipped until that
    # story merges (build-story B11/B13 accept exactly this). Its skipped test is the test that exists at head; K07
    # still says it does not pass yet. Calibration, 2026-11-30: ST-04's AC-04.3 read K05 Fix here while build-story
    # passed it, so no deferred criterion could ever reach Ready.
    # Both must say so: the slice's sentence ("AC-nn.m … closes with ST-nn") and the record's `deferred` (K25 checks
    # that they agree).
    slice_named = set(CS.deferrals_in_slice(read_text(B, f'{docs}/03-mvp-slice.md')))
    rec_deferred = {(d.get('ac'), d.get('closes_with')) for d in (rec.get('deferred') or []) if isinstance(d, dict)}
    slice_deferred = {ac for ac, to in slice_named & rec_deferred if ac in mine and to != sid}
    skipped_names = [x.get('name', '') for x in cov.get('skipped', [])]
    deferred_skipped = {a for a in slice_deferred if any(cites(n, a) for n in skipped_names)}
    for a in cov['criteria']['missing']:
        if a in deferred_skipped:
            continue
        F.add('K05', 'Fix', a, f'{a} has no test at head whose name starts with it.', f'build-story writes the test first: `test(\'{a} …\')`.')
    for m in cov['rows']['missing']:
        if m['criterion'] in deferred_skipped and any(cites(n, m['criterion']) and m['row'] in n for n in skipped_names):
            continue
        F.add('K05', 'Fix', f'{m["criterion"]} {m["row"]}', f'{m["criterion"]} cites {m["row"]}, and no test names that row.',
              f'One test per row: `test(\'{m["criterion"]} {m["row"]} …\')`.')
    for x in cov['fix']:
        if ours(x['name']):
            F.add('K05', 'Fix', f'{rel(x["file"])}:{x["line"]}', f'"{x["name"]}": {x["why"]}.', 'Name the test by an id the PRD has.')
    for x in cov['only']:
        if rel(x['file']) in changed:
            F.add('K05', 'Fix', f'{rel(x["file"])}:{x["line"]}', f'A `.only` is left in ("{x["name"]}"): the other tests in the '
                  'file do not run.', 'Remove `.only`.')
    for key, why in (('skipped', 'skipped, so it proves nothing'), ('misplaced', 'the criterion id is not at the start of the name'),
                     ('conditional', 'runs only under a condition'), ('dynamic', 'the name is built at run time'),
                     ('uncited_rows', 'names a row its criterion does not cite')):
        for x in cov[key]:
            if key in ('misplaced', 'uncited_rows') and not ours(x.get('name', '')):
                continue          # another story's test: its own review reports it
            if key == 'skipped' and any(cites(x.get('name', ''), a) for a in deferred_skipped):
                F.add('K16', 'Note', f'{rel(x["file"])}:{x["line"]}', f'"{x["name"]}": skipped until the story the slice '
                      'defers it to merges; it proves nothing yet.', 'Unskip it in the closing story.')
                continue
            F.add('K16', 'Check', f'{rel(x["file"])}:{x["line"]}', f'"{x["name"]}": {why}.',
                  'Make each test run unconditionally and start its name with the criterion id.')
    for x in cov.get('unreadable', []):
        F.add('K16', 'Check', f'{rel(x.get("file", "?"))}:{x.get("line", "?")}', f'A test name can\'t be read: {x.get("why", "")}.',
              'Write the name as a plain string literal.')
    for x in cov.get('several_rows_in_one_test', []):
        if ours(x['name']):
            F.add('K16', 'Note', f'{rel(x["file"])}:{x["line"]}', f'"{x["name"]}" proves {len(x["rows"])} rows in one test; '
                  'a failure will not say which row broke.', 'One test per row.')

    # the slice at base: which criteria close with this story (K06, K07) and which this story defers (K25)
    slice_text = read_text(B, f'{docs}/03-mvp-slice.md')
    named = CS.deferrals_in_slice(slice_text)
    order = [r['st'] for r in ((CS.build_order(slice_text) or {}).get('rows') or [])]
    closing = sorted(ac for ac, to in named if to == sid and ac not in mine)

    # K06 / K07 / K08 / K22 the tests pass, from the reports committed at head (plus any given)
    listed = [r for r in rec.get('reports') or [] if isinstance(r, str)]
    for r in listed:
        if not os.path.isfile(os.path.join(H, r)):
            F.add('K06', 'Fix', r, 'The record lists this report, and it is not committed at head.',
                  'Commit the report with the code, as build-story does.')
    paths, seen = [], set()
    for p in [os.path.abspath(x) for x in opts.reports or []] + [os.path.join(H, r) for r in listed + default_reports(app, sid)]:
        k = os.path.realpath(p)
        if os.path.isfile(p) and k not in seen:
            seen.add(k)
            paths.append(p)
    reports_used = [rel(p) if p.startswith(H + os.sep) else p for p in paths]
    results = []
    if not paths:
        F.add('K06', 'Fix', 'test reports', 'No test report was found at head, so nothing shows the tests pass. A builder '
              'saying so is not evidence.', f'Commit the JSON reports under {handover}/ (vitest.json, playwright.json) with the code.')
    else:
        try:
            results = R.load_all(paths)
        except R.ReportError as e:
            raise InputError(str(e))
        if not results:
            F.add('K06', 'Fix', ', '.join(reports_used), 'The test reports hold no result at all.',
                  'Point the record at the reports of the run that includes this story\'s tests.')
        # An expected-to-fail test proves nothing. Vitest reports test.fails as "passed", so only the source can tell:
        # drop any result whose name belongs only to a source test marked inverted (ac_tests), as release-gate does.
        plain = {t['name'] for t in found.get('tests', []) if not t.get('inverted')}
        inv = {t['name'] for t in found.get('tests', []) if t.get('inverted')} - plain
        # only this story's results and those of criteria that close with it: another story's twin is its own review's
        drop = lambda r: r['name'] in inv and r['status'] == 'passed' and (r['ac'] in mine or r['ac'] in closing)
        dropped = [r['name'] for r in results if drop(r)]
        if dropped:
            results = [r for r in results if not drop(r)]
            F.add('K06', 'Check', ', '.join(dropped[:3]), f'{len(dropped)} result(s) of tests marked expected to fail '
                  '(test.fails / it.failing / test.fail()) were not counted as passing: they prove nothing about the criterion.',
                  'Give the criterion an ordinary test that passes.')
    passing = R.by_criterion(prd, results, [sid])

    # K25 a criterion moves to a later story only as the approved slice (at base) says, sentence by sentence
    deferred = {}
    for i, d in enumerate(rec.get('deferred') or []):
        ac = d.get('ac') if isinstance(d, dict) else None
        to = d.get('closes_with') if isinstance(d, dict) else None
        if not isinstance(ac, str) or not isinstance(to, str):
            F.add('K25', 'Fix', f'{rec_rel} deferred[{i}]', 'A deferral needs `ac` and `closes_with`.',
                  'Write {"ac": "AC-nn.m", "closes_with": "ST-nn"}, as the slice names it.')
        elif ac not in mine:
            F.add('K25', 'Fix', ac, f'{ac} is not a criterion of {sid}; only this story\'s criteria can be deferred here.',
                  'Remove the deferral.')
        elif to == sid:
            F.add('K25', 'Fix', ac, f'The record defers {ac} to {sid} itself: a story can\'t close its own criterion later.',
                  f'Make {ac} pass in {sid}.')
        elif (ac, to) not in named:
            F.add('K25', 'Fix', ac, f'The record defers {ac} to {to}, and the slice at base has no sentence that names {ac} '
                  f'and "closes with {to}". Only the approved slice can move a criterion to a later story.',
                  f'Make {ac} pass in this story, or raise a change request that amends the slice.')
        elif sid not in order or to not in order or order.index(to) <= order.index(sid):
            F.add('K25', 'Fix', ac, f'{ac} closes with {to}, which does not come after {sid} in the slice\'s build order, '
                  'so nothing would ever close it.', 'Correct the slice through a change request, or make it pass now.')
        else:
            deferred[ac] = to
    if paths and results:
        for k, v in list(passing['criteria'].items()) + list(passing['rows'].items()):
            if v == 'passed':
                continue
            ac = k.split(' ')[0]
            if ac in deferred:
                F.add('K07', 'Check', k, f'{k} does not pass yet ({v}): it closes with {deferred[ac]}, as the slice says. '
                      'Its test must exist at head (K05); it must pass when that story is reviewed.',
                      f'Nothing to do in {sid}; the review of {deferred[ac]} requires it to pass.')
            else:
                F.add('K07', 'Fix', k, f'{k} does not pass in the reports: {v}.',
                      'Fix the code (or the test) until the report shows it passed; a skipped test proves nothing.')
    # criteria the slice (at base) says close with this story must pass now
    for ac in closing:
        v = R.verdict([r for r in results if r['ac'] == ac])
        if v != 'passed':
            F.add('K07', 'Fix', ac, f'The slice says {ac} "closes with {sid}", and it does not pass in this story\'s '
                  f'reports: {v}.', f'{sid} is the story that makes {ac} pass; include its test in this run.')
    if paths and results:
        for r in results:
            if r['status'] == 'failed' and r['ac'] not in mine and r['ac'] not in closing:
                F.add('K08', 'Fix', r['name'] + (f' [{r["project"]}]' if r['project'] else ''),
                      'A test outside this story fails in the same run: the story may have broken something that worked.',
                      'Fix it before the merge, or show it failed on base too.')
        titles = {t['title'] for t in found['tests']}
        prefixes = []
        for t in found['tests']:
            if t.get('ac') in mine and (t.get('dynamic') or re.search(r'%[sdifjo#]|\$\{|\$[a-z]', t['title'])):
                pre = re.split(r'%[sdifjo#%]|\$\{|\$[a-z]', t['title'])[0]
                if T.parse_name(pre)['ac'] in mine and re.match(r'AC-\d{2}\.\d+(?![\d.])', pre):
                    prefixes.append(pre)
        for r in results:
            if r['ac'] in mine and r['title'] not in titles and not any(r['title'].startswith(p) for p in prefixes):
                F.add('K22', 'Check', r['name'], 'The report has a result for this story whose test is not in the tests at '
                      'head: the report may come from another run or another commit.',
                      'Run the tests at the head commit and commit that report.')

    # K09 the trace: requirement → story → criterion → test → a commit that cites the story
    citing = [c for c in commits if re.search(r'\b' + re.escape(sid) + r'\b', c['subject'] + ' ' + c['body'])]
    if not citing:
        F.add('K09', 'Fix', f'{base[:10]}..{head[:10]}', f'No commit between base and head cites {sid}, so the trace stops at the tests.',
              f'Commit messages cite the story: `{sid}: …` (sdlc/ids.md).')
    for c in commits:
        ids = set(ST_ID.findall(c['subject'] + ' ' + c['body']))
        if not ids:
            F.add('K09', 'Check', c['sha'][:10], f'Commit "{c["subject"]}" cites no story.', f'Start the message with `{sid}: `.')
        elif sid not in ids:
            F.add('K09', 'Check', c['sha'][:10], f'Commit "{c["subject"]}" cites {", ".join(sorted(ids))}, not {sid}: one story per review.',
                  'Move that work to its own story\'s branch.')
    listed_c = {c if isinstance(c, str) else (c.get('sha') if isinstance(c, dict) else None) for c in rec.get('commits') or []}
    in_range = {c['sha'] for c in commits}
    for c in sorted(x for x in listed_c if x):
        if not any(s.startswith(c) for s in in_range):
            F.add('K09', 'Check', rec_rel, f'The record lists commit {c[:10]}, which is not between base and head.',
                  'Rewrite the record from git log base..head.')
    reqs = [r for r in story.get('requirements', []) if r in prd['requirements']]
    if not reqs:
        F.add('K09', 'Fix', sid, f'{sid} names no requirement the PRD has, so the trace has no top.', 'Fix the PRD first (write-prd).')

    # K10 no secret in any line any commit adds: the range, and the hand-over commits after head
    seen_hits = set()
    logs = [(f'{base}..{head}', '')]
    if now != head and after:
        logs.append((f'{head}..{now}', ', in a hand-over commit after head'))
    for rng, where_txt in logs:
        for h in S.scan_diff(git(repo, 'log', '-p', '--topo-order', *DIFF_FLAGS, '--format=commit %H', rng)):
            key = (h['pattern'], h['file'], h['preview'])
            if key in seen_hits:
                continue
            seen_hits.add(key)
            gone = h['file'] in diff['files'] and not any(h['preview'][:-1] in t for _, t in diff['files'][h['file']]['added'])
            F.add('K10', 'Fix', f'{h["file"]}:{h["line"]}', f'A {h["pattern"]} pattern is in an added line ({h["preview"]})'
                  + where_txt + (', in a commit of the range; a later commit removes it, but it stays in history' if gone and not where_txt else '')
                  + '. Treat the key as leaked: rotate it, then remove it from history.',
                  'Read secrets from the environment or the Supabase / GitHub secrets, never from code.')

    # K11 / K12 each screen is in the approved prototype (at base) or an approved ADR (at base) names it; its
    # 360 CSS pixel screenshot is committed at head
    screens = []
    adr_dir = os.path.join(B, docs, 'adr')
    for s in rec.get('screens') or []:
        if not isinstance(s, dict) or not s.get('screen'):
            continue
        name = s['screen']
        proto, adr, shot = s.get('prototype'), s.get('adr'), s.get('screenshot')
        covered, why = False, []
        if proto:
            page, _, frag = str(proto).partition('#')
            target = frag or name
            norm_page = os.path.normpath(page).replace(os.sep, '/')
            html = read_text(B, norm_page)
            if not norm_page.startswith(f'{docs}/prototype/'):
                why.append(f'{page} is not under {docs}/prototype/')
            elif norm_page in changed or any(c.casefold() == norm_page.casefold() for c in changed):
                why.append(f'{page} changes in this range')
            elif html is None:
                why.append(f'the prototype page {page} does not exist at base')
            elif not re.search(r'id\s*=\s*["\']' + re.escape(target) + r'["\']', html):
                why.append(f'{page} has no element with id "{target}"')
            else:
                covered = True
        if adr and not covered:
            m = re.match(r'^(ADR-\d{3})', str(adr))
            hits = sorted(f for f in os.listdir(adr_dir) if m and f.startswith(m.group(1)) and f.endswith('.md')) \
                if m and os.path.isdir(adr_dir) else []
            if not hits:
                why.append(f'{adr} is not an ADR in {docs}/adr at base')
            else:
                arel = f'{docs}/adr/{hits[0]}'
                head_, raw = P.read_head(os.path.join(adr_dir, hits[0]))
                status = head_.get('status') if isinstance(head_.get('status'), str) else ''
                if arel in changed:
                    why.append(f'{m.group(1)} changes in this range')
                elif status.lower() not in ('accepted', 'approved'):
                    why.append(f'{m.group(1)} is "{status or "no status"}", not accepted or approved')
                elif not re.search(r'(?<![\w-])' + re.escape(name) + r'(?![\w-])', raw or ''):
                    why.append(f'{m.group(1)} does not name the screen "{name}"')
                else:
                    covered = True
        if not covered:
            F.add('K11', 'Fix', f'screen {name}', 'The screen is not in the approved prototype and no approved ADR covers the difference'
                  + (f' ({"; ".join(why)})' if why else ' (the record names neither)') + '.',
                  'Match the prototype screen, or record the difference with log-decision, approved before the story, naming the screen.')
        width = None
        if not shot:
            F.add('K12', 'Fix', f'screen {name}', 'No 360 CSS pixel screenshot is named for this screen.',
                  f'Take it with Playwright at a 360 pixel wide viewport into {handover}/ and commit it.')
        else:
            sp = os.path.join(H, shot)
            if not os.path.isfile(sp) or os.path.getsize(sp) == 0:
                F.add('K12', 'Fix', f'screen {name}', f'The screenshot {shot} is not committed at head, or is empty.',
                      'Take the screenshot again and commit it with the code.')
            else:
                width = png_width(sp)
                if width not in SCREENSHOT_WIDTHS:
                    F.add('K12', 'Fix', f'screen {name}', f'The screenshot {shot} is ' + (f'{width} pixels wide' if width else 'not a PNG')
                          + ', not 360 CSS pixels (a PNG 360, 720 or 1080 device pixels wide, read from its header).',
                          'Take it at a 360 pixel wide viewport.')
        screens.append({'screen': name, 'prototype': proto, 'adr': adr, 'screenshot': shot, 'width': width, 'covered': covered})
    ui = [p for p in changed if UI_FILE.match(p) and diff['files'][p]['status'] != 'deleted']
    if ui and not screens:
        F.add('K24', 'Check', ', '.join(ui[:3]) + (' …' if len(ui) > 3 else ''), 'The diff adds or changes screen code, and '
              'the record lists no screen, so nothing is compared with the prototype.',
              'List each new or changed screen in `screens` with its prototype screen and screenshot.')

    # K13 / K21 one database function per write (ADR-009), through _shared/db_rules.py, on the lines the range adds.
    def at(added, n):
        return added[n - 1][0] if 0 < n <= len(added) else '?'
    sql_added = []
    for path, f in diff['files'].items():
        if f['status'] == 'deleted':
            continue
        added = f['added']
        text = '\n'.join(t for _, t in added)
        if APP_CODE.search(path) and not TEST_FILE.search(path):
            for w in D.direct_writes(text):
                F.add('K13', 'Fix', f'{path}:{at(added, w["line"])}', f'A direct table write: `.from({w["table"]!r}).{w["method"]}(`. '
                      'Writes go only through one database function per action (ADR-009).', 'Call the action\'s function with `.rpc(…)`.')
            for w in D.loose_write_calls(text):
                F.add('K13', 'Check', f'{path}:{at(added, w["line"])}', f'A `.{w["method"]}(` call in a file that also calls '
                      '`.from(`: it may be a table write through a stored query builder.',
                      'Write through the action\'s database function; if this is not a table (a Map, a Set), say so in the record.')
        if path.endswith('.sql'):
            sql_added.append(text)
            for g in D.write_grants(text):
                kind = {'default': ' (default privileges for future tables)', 'role': ' (role membership: the guest inherits it)',
                        'owner': ' (ownership: the owner may do anything)', 'policy': ' (a policy moved to a guest role)'}.get(g['kind'], '')
                F.add('K13', 'Fix', f'{path}:{at(added, g["line"])}', f'A {"/".join(p.upper() for p in g["privileges"])} grant on '
                      f'{g["target"]} to {", ".join(g["roles"])}{kind}: tables accept no direct writes (ADR-009).',
                      'Grant EXECUTE on the action function instead.')
            for pol in D.write_policies(text):
                F.add('K13', 'Fix', f'{path}:{at(added, pol["line"])}', f'Policy "{pol["name"]}" on {pol["table"]} lets '
                      f'{", ".join(pol["roles"])} {pol["command"].upper()} (a policy with no FOR clause is FOR ALL): a table write '
                      'that skips the action function.', 'Keep policies to SELECT; write through the action function.')
    bare = lambda t: t[len('public.'):] if t.startswith('public.') else t
    all_sql = '\n'.join(sql_added)
    made_tables = {c['table'] for s_ in sql_added for c in D.created_tables(s_)}
    rls = {D.norm_name(m.group('name')) for m in SQL_RLS.finditer(D.strip_sql_comments(all_sql))}
    for t in sorted(made_tables - rls):
        F.add('K21', 'Check', bare(t), f'The diff creates table `{bare(t)}` and does not enable row level security on it.',
              f'Add `alter table {bare(t)} enable row level security;` in the same migration.')
    for x in D.tables_without_revoke(sql_added):
        F.add('K21', 'Fix', bare(x['table']), f'The diff creates table `{bare(x["table"])}` and does not revoke '
              f'{"; ".join(x["missing"])}. Supabase grants ALL on new tables to anon and authenticated by default.',
              f'Add `revoke insert, update, delete on {bare(x["table"])} from anon, authenticated;` in the same migration.')

    # K14 the record says what it did NOT do
    nd = rec.get('not_done')
    if not isinstance(nd, list) or not [x for x in nd if isinstance(x, str) and x.strip()]:
        F.add('K14', 'Fix', rec_rel, 'The record has no "What I did NOT do". Every run names what it left undone.',
              'build-story fills `not_done`; rerun its close step.')

    # K15 the functions and migrations the record lists are the ones the diff creates
    made = {fn['name'] for s_ in sql_added for fn in D.functions(s_)}
    listed_f = {(x if isinstance(x, str) else (x.get('name') if isinstance(x, dict) else '') or '').lower()
                for x in rec.get('functions') or []} - {''}
    for name in sorted(made - listed_f):
        F.add('K15', 'Check', name, f'The diff creates database function `{name}`, which the record does not list.',
              'List every function the story adds in `functions`.')
    for name in sorted(listed_f - made):
        F.add('K15', 'Check', name, f'The record lists function `{name}`, which the diff does not create.', 'List only what this story adds.')
    migs = {p for p in changed if p.endswith('.sql') and '/migrations/' in '/' + p and diff['files'][p]['status'] != 'deleted'}
    listed_m = {os.path.normpath(x).replace(os.sep, '/') for x in rec.get('migrations') or [] if isinstance(x, str)}
    for p in sorted(migs - listed_m):
        F.add('K15', 'Check', p, 'The diff adds or changes this migration, which the record does not list.', 'List it in `migrations`.')
    for p in sorted(listed_m - migs):
        F.add('K15', 'Check', p, 'The record lists this migration, which the diff does not add or change.', 'List only what this story adds.')

    # K23 each "Who may do what" row the story's criteria cite has a security test at head that names it
    pm_rows = sorted({r for c in story['criteria'] for r in c.get('rows', []) if r.startswith('PM-')})
    if pm_rows:
        sec = os.path.join(H, 'app', 'tests', 'security')
        names = []
        if os.path.isdir(sec):
            try:
                names = [t['name'] for t in T.scan_files([sec])['tests']]
            except Exception:
                names = []
        for r in pm_rows:
            if not any(cites(n, r) for n in names):
                F.add('K23', 'Check', r, f'The story\'s criteria cite {r}, and no test under app/tests/security names it: '
                      'nothing shows the server refuses its "no" cells.', f'Add `test(\'… {r} …\')` to the row-level-security tests.')

    n_crit = len(mine)
    trace = {'requirements': reqs, 'criteria_with_test': cov['criteria']['covered'], 'criteria': n_crit,
             'rows_with_test': cov['rows']['covered'], 'rows': cov['rows']['total'],
             'criteria_passing': sum(v == 'passed' for v in passing['criteria'].values()),
             'rows_passing': sum(v == 'passed' for v in passing['rows'].values()),
             'commits_citing': len(citing), 'commits': len(commits),
             'deferred': [{'ac': a, 'closes_with': t} for a, t in sorted(deferred.items())], 'closes_here': closing}
    owed_c = sum(1 for a, v in passing['criteria'].items() if v != 'passed' and a not in deferred)
    owed_r = sum(1 for k, v in passing['rows'].items() if v != 'passed' and k.split(' ')[0] not in deferred)
    trace['ok'] = n_crit > 0 and bool(reqs) and trace['criteria_with_test'] == n_crit \
        and trace['rows_with_test'] == trace['rows'] and owed_c == 0 and owed_r == 0 and bool(citing)

    # Quote sources, in path order, no diff marker lines. The head side is one text per hunk: its added and unchanged
    # lines sorted by their line number in the head file, so a quote reads the file's own order and never joins two
    # hunks. The removed lines are separate, so a quote can't span both; hand-over files are quoted only as the record.
    head_side, removed = [], []
    for path in changed:
        f = diff['files'][path]
        if path.startswith((f'{docs}/build/', f'{docs}/packs/')):
            continue          # hand-over files are quoted as the record, the pack as the pack
        for hunk in f['head_hunks']:
            if hunk:
                head_side.append((f'diff {path}', '\n'.join(t for _, t in sorted(hunk, key=lambda x: x[0]))))
        if f['removed']:
            removed.append((f'diff {path} (removed lines)', '\n'.join(f['removed'])))
    texts = {'head': head_side, 'removed': removed, 'pack': pack_texts,
             'record': [(rec_rel, json.dumps(rec, indent=1, ensure_ascii=False))]}
    return {'record': rec, 'record_path': rec_rel, 'base': base, 'head': head, 'texts': texts, 'trace': trace,
            'author': author, 'reports': reports_used, 'prd': prd, 'files': changed, 'screens': screens}


# ── the judged pass ──────────────────────────────────────────────────────────
def criteria():
    text = open(os.path.join(REF, 'rubric_code.md'), encoding='utf-8').read()
    return re.findall(r'^###\s+(J\d+)\s+[·—-]\s+(.+)$', text, re.M)


def norm(s):
    s = s.replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"')
    return re.sub(r'\s+', ' ', s).strip().lower()


def found_in(quote, texts):
    q = norm(quote)
    for label, text in texts:
        if q in norm(text):
            return label
    return None


def sources(jid, verdict, texts):
    """Where a quote may come from. A J1–J7 pass rests on the code: the head side of the diff only. A J8 pass may also
    quote the pack or the build record. A check or a fix may also quote the pack or a removed line; only J8 the record."""
    if verdict == 'pass':
        out = texts['head'] + ([] if jid in CODE_CRITERIA else texts['pack'])
    else:
        out = texts['head'] + texts['pack'] + texts['removed']
    if jid == RECORD_ONLY_CRITERION:
        out = out + texts['record']
    return out


def merge(jpath, texts, F):
    try:
        js = json.load(open(jpath, encoding='utf-8'))
    except (OSError, ValueError) as e:
        raise InputError(f'{jpath}: the judgments file can\'t be read ({e})')
    ids = dict(criteria())
    seen, rejected, passed = set(), [], []
    if not isinstance(js, list):
        rejected.append('the judgments file must be a JSON list of judgments, one per criterion')
        js = []
    for j in js:
        if not isinstance(j, dict):
            rejected.append('an entry is not a JSON object'); continue
        jid, verdict = j.get('id'), j.get('verdict')
        if jid not in ids:
            rejected.append(f'{jid}: not a review-code criterion'); continue
        if jid in seen:
            rejected.append(f'{jid}: answered twice; one judgment per criterion (the first one stands)'); continue
        if verdict not in ('pass', 'check', 'fix'):
            rejected.append(f'{jid}: verdict must be pass, check or fix'); continue
        quote = j.get('quote').strip() if isinstance(j.get('quote'), str) else ''
        if not quote:
            rejected.append(f'{jid}: every verdict quotes the diff (J8 and a check or a fix may also quote the pack); a pass '
                            'quotes what it rests on'); continue
        nq = norm(quote)
        if len(nq) < MIN_QUOTE_CHARS or len(nq.split()) < MIN_QUOTE_WORDS:
            rejected.append(f'{jid}: the quote is too short to point at one place (at least {MIN_QUOTE_CHARS} characters '
                            f'and {MIN_QUOTE_WORDS} words)'); continue
        where = found_in(quote, sources(jid, verdict, texts))
        if not where:
            if verdict == 'pass' and jid in CODE_CRITERIA and found_in(quote, texts['pack']):
                hint = f'a {jid} pass rests on the code: quote an added or unchanged line of the diff, or answer check'
            elif verdict == 'pass':
                hint = 'a pass quotes the head side of the diff' + (', the pack or the build record' if jid == RECORD_ONLY_CRITERION else '')
            else:
                hint = 'quote one side of the diff or the pack' + (', or the build record' if jid == RECORD_ONLY_CRITERION else '')
            rejected.append(f'{jid}: quote not found ({hint}; copy it word for word)'); continue
        if verdict != 'pass':
            if not (isinstance(j.get('finding'), str) and j['finding'].strip()):
                rejected.append(f'{jid}: a {verdict} needs `finding`: what is wrong and why it matters'); continue
            if not (isinstance(j.get('suggested'), str) and j['suggested'].strip()):
                rejected.append(f'{jid}: a {verdict} needs `suggested`: the change to make'); continue
        seen.add(jid)
        if verdict == 'pass':
            passed.append({'id': jid, 'quote': quote, 'file': where})
            continue
        F.items.append({'id': hashlib.sha1(f'{jid}|{quote}'.encode()).hexdigest()[:8], 'rule': jid,
                        'grade': 'Fix' if verdict == 'fix' else 'Check', 'where': ids[jid],
                        'message': j['finding'].strip(), 'suggested': j['suggested'].strip(), 'quote': quote,
                        'file': where, 'source': 'judgment'})
    same = {}
    for p in passed:
        same.setdefault(norm(p['quote']), []).append(p['id'])
    for js_ in same.values():
        if len(set(js_)) >= SAME_QUOTE_NOTE:
            F.add('R03', 'Note', 'judgments', f'{len(set(js_))} passes ({", ".join(sorted(set(js_), key=lambda x: int(x[1:])))}) '
                  'rest on one and the same quote.', 'A pass quotes the line that shows its own criterion is met.')
    missing = [j for j in ids if j not in seen]
    return {'criteria': len(ids), 'total': len(ids), 'answered': len(ids) - len(missing), 'missing': missing,
            'rejected': rejected, 'passed': passed}


# ── the record ───────────────────────────────────────────────────────────────
def screens_md(outdir, repo, screens):
    if not screens:
        return ['## Screens', '', 'The record lists no screen.', '']
    L = ['## Screens: the built screen beside the prototype screen', '',
         '| Screen | Built (360 CSS pixels) | Prototype screen | ADR | Width |', '|---|---|---|---|---|']
    for s in screens:
        img = ''
        if s['screenshot']:
            rp = os.path.relpath(os.path.join(repo, s['screenshot']), outdir).replace(os.sep, '/')
            img = f'<img src="{rp}" width="180" alt="{s["screen"]} as built">'
        proto = ''
        if s['prototype']:
            page, _, frag = str(s['prototype']).partition('#')
            rp = os.path.relpath(os.path.join(repo, page), outdir).replace(os.sep, '/')
            proto = f'[{s["prototype"]}]({rp}#{frag or s["screen"]})'
        L.append(f'| {s["screen"]} | {img if s["width"] else "missing or not a PNG"} | {proto or "—"} | {s["adr"] or "—"} | '
                 f'{s["width"] if s["width"] else "—"} |')
    return L + ['']


def write(sid, app, repo, ctx, F, jstats, reviewer, today):
    outdir = os.path.join(repo, 'docs', app, 'reviews', 'code')
    os.makedirs(outdir, exist_ok=True)
    kind = 'review' if jstats else 'rules'
    jp, mp = os.path.join(outdir, f'{sid}.{kind}.json'), os.path.join(outdir, f'{sid}.{kind}.md')
    prev_p = os.path.join(outdir, f'{sid}.review.json')
    prev, had = set(), bool(jstats) and os.path.isfile(prev_p)
    if had:
        try:
            prev = {f['id'] for f in json.load(open(prev_p, encoding='utf-8'))['findings']}
        except (OSError, ValueError, KeyError, TypeError):
            prev = set()
    counts = {g.lower(): sum(f['grade'] == g for f in F.items) for g in ('Fix', 'Check', 'Note')}
    if counts['fix']:
        status = 'Needs work'
    elif not jstats:
        status = 'Rules pass'
    else:
        status = 'Ready' if not jstats['missing'] and not jstats['rejected'] and jstats['criteria'] else 'Needs work'
    cur = {f['id'] for f in F.items}
    order = {'Fix': 0, 'Check': 1, 'Note': 2}
    findings = sorted(F.items, key=lambda f: (order[f['grade']], f['rule']))
    out = {'schema': SCHEMA, 'story': sid, 'app': app, 'reviewed_on': today, 'status': status, 'counts': counts,
           'judgments': ({k: v for k, v in jstats.items() if k != 'passed'} if jstats else None),
           'reviewer': {'session': reviewer}, 'author': {'session': ctx['author']},
           'base': ctx['base'], 'head': ctx['head'], 'record': ctx['record_path'], 'reports': ctx['reports'],
           'trace': ctx['trace'], 'files': ctx['files'],
           'screens': [{k: s[k] for k in ('screen', 'prototype', 'adr', 'screenshot', 'width')} for s in ctx['screens']],
           'not_checked_by_the_script': NOT_CHECKED,
           'since_last_run': {'new': len(cur - prev), 'resolved': len(prev - cur)} if had else None,
           'findings': findings, 'passed': jstats['passed'] if jstats else []}
    with open(jp + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    os.replace(jp + '.tmp', jp)
    t = ctx['trace']
    L = [f'# {"Code review" if jstats else "Rule checks"}: {sid}', '',
         f'**Status: {status}** · Fix {counts["fix"]} · Check {counts["check"]} · Note {counts["note"]} · reviewed {today}', '',
         f'Base `{ctx["base"][:10]}` → head `{ctx["head"][:10]}` · {len(ctx["files"])} files changed · '
         f'author session `{ctx["author"]}` · reviewer session `{reviewer}` (both self-declared).',
         f'Trace: {", ".join(t["requirements"]) or "no requirement"} → {sid} → criteria with a test {t["criteria_with_test"]} '
         f'of {t["criteria"]}, passing {t["criteria_passing"]} of {t["criteria"]} · rows with a test {t["rows_with_test"]} of '
         f'{t["rows"]}, passing {t["rows_passing"]} of {t["rows"]} · commits citing {sid}: {t["commits_citing"]} of {t["commits"]}'
         + ''.join(f' · {d["ac"]} closes with {d["closes_with"]}' for d in t.get('deferred', []))
         + (f' · closes here: {", ".join(t["closes_here"])}' if t.get('closes_here') else '') + '.',
         f'Reports read: {", ".join(ctx["reports"]) or "none"}.']
    if jstats:
        L.append(f'Judgment criteria answered: {jstats["answered"]} of {jstats["criteria"]}.'
                 + (f' Missing: {", ".join(jstats["missing"])}.' if jstats['missing'] else '')
                 + (f' Rejected: {len(jstats["rejected"])}.' if jstats['rejected'] else ''))
        L += [f'- ⛔ rejected judgment — {r}' for r in jstats['rejected']]
        if out['since_last_run']:
            L.append(f'Since last run: {out["since_last_run"]["new"]} new, {out["since_last_run"]["resolved"]} resolved.')
    else:
        L.append(f'Judgment criteria: not run (rule checks only). This file never says Ready; the judged review is {sid}.review.md.')
    L.append('')
    for g in ('Fix', 'Check', 'Note'):
        items = [f for f in findings if f['grade'] == g]
        if items:
            L += [f'## {g} ({len(items)})', '']
            for f in items:
                L.append(f'- **{f["rule"]} · {f["where"]}** — {f["message"]}')
                if f.get('quote'):
                    L.append(f'  > {f["quote"]}' + (f'  ({f["file"]})' if f.get('file') else ''))
                if f.get('suggested'):
                    L.append(f'  Suggested: {f["suggested"]}')
            L.append('')
    L += screens_md(outdir, repo, ctx['screens'])
    if jstats and jstats['passed']:
        L += [f'## Passed, with the passage each pass rests on ({len(jstats["passed"])})', '']
        for p in jstats['passed']:
            L += [f'- **{p["id"]}** ({p["file"]})', f'  > {p["quote"]}']
        L.append('')
    L += ['## Not checked by the script', ''] + [f'- {x}' for x in NOT_CHECKED] + ['']
    with open(mp, 'w', encoding='utf-8') as f:
        f.write('\n'.join(L) + '\n')
    return out, jp, mp


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('story')
    ap.add_argument('--app', required=True)
    ap.add_argument('--repo')
    ap.add_argument('--main', default='main')
    ap.add_argument('--base')
    ap.add_argument('--prd')
    ap.add_argument('--reports', nargs='+')
    ap.add_argument('--tests', nargs='+')
    ap.add_argument('--reviewer-session', dest='reviewer')
    ap.add_argument('--stub', action='store_true')
    ap.add_argument('--judgments')
    ap.add_argument('--today')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args(argv)
    if a.stub:
        rows = [{'id': j, 'criterion': t, 'verdict': 'pass|check|fix', 'quote': '', 'finding': '', 'suggested': ''}
                for j, t in criteria()]
        print(json.dumps(rows, indent=1, ensure_ascii=False))
        print(f'Every verdict needs a `quote` copied word for word (at least {MIN_QUOTE_CHARS} characters and '
              f'{MIN_QUOTE_WORDS} words): a J1–J7 pass from an added or unchanged line of the diff; a J8 pass also from the '
              f'pack or the build record; a check or a fix also from the pack or a removed line. check and fix also need '
              '`finding` and `suggested`.', file=sys.stderr)
        return 0
    sid = a.story.upper()
    if not re.fullmatch(r'ST-\d{2}', sid):
        print(f'!! "{a.story}" is not a story id (ST-nn)', file=sys.stderr)
        return 2
    repo = os.path.abspath(a.repo) if a.repo else find_repo(os.getcwd()) or find_repo(HERE)
    if not repo or not os.path.isdir(repo):
        print('!! no repo: pass --repo (the folder that holds sdlc/)', file=sys.stderr)
        return 2
    today = a.today or dt.date.today().isoformat()
    F = Findings()
    tmp = tempfile.mkdtemp(prefix='review-code-')
    try:
        ctx = rule_pass(sid, a.app, repo, a, F, tmp)
        jstats = merge(a.judgments, ctx['texts'], F) if a.judgments else None
    except InputError as e:
        print(f'!! {e}', file=sys.stderr)
        return 2
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    out, jp, mp = write(sid, a.app, repo, ctx, F, jstats, a.reviewer, today)
    if a.json:
        print(json.dumps(out, indent=1, ensure_ascii=False))
    elif not a.quiet:
        c = out['counts']
        print(f'{out["status"]}: Fix {c["fix"]} · Check {c["check"]} · Note {c["note"]} · trace '
              f'{"N of N" if ctx["trace"]["ok"] else "incomplete"}'
              + (f' · judgments {jstats["answered"]}/{jstats["criteria"]}, rejected {len(jstats["rejected"])}' if jstats
                 else ' · judgments not run'))
        print(f'→ {os.path.relpath(mp)}')
    return 0 if out['status'] in ('Ready', 'Rules pass') else 1


if __name__ == '__main__':
    sys.exit(main())

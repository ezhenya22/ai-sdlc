#!/usr/bin/env python3
"""The trace from tests to the PRD: which acceptance criteria, and which table rows, have a test that names them.

  ac_tests.py --prd docs/<app>/01-prd.md --tests app supabase/tests            every criterion in the PRD
  ac_tests.py --prd docs/<app>/01-prd.md --stories ST-01,ST-04 --tests app     only these stories
  ac_tests.py --prd docs/<app>/01-prd.md --pack ST-04.pack.json --tests app    the story of a pack (a stale pack: exit 2)
  --json   print the result as JSON instead of text

The rule (sdlc/ids.md): a test's name starts with the criterion it proves, then the row when the criterion points
at a table: `AC-01.2 RF-05 end date before start`. This tool reads names; it does not run tests. A skipped test
proves nothing and is not counted. A row counts when a counted test carries the criterion id and then the row id.

  scan(paths)                  -> {AC id: [{file, line, name, rows, ...}]}
  scan_files(paths)            -> everything read: tests, .only, names it could not read, files, errors
  coverage(prd, found, stories=None) -> the counts and lists the CLI prints

Deterministic, standard library only, reads only. Runs under `python3 -I`.
Exit code: 0 criteria N of N, rows N of N, no Fix · 1 a criterion or a row has no test, a test cites an id that does
not exist, or a `.only` is left in · 2 an input can't be read (the PRD, a tests path, a test file, a stale pack).
"""
import argparse, ast, bisect, importlib.util, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True

# ══ THE PATTERNS: one table. To read another kind of test file, add a row here and a reader below it. ════════════
# files: which file names a reader takes · reads: what counts as a test name in that file.
LANGUAGES = [
    {'name': 'typescript', 'files': r'\.[cm]?[jt]sx?$', 'reader': 'read_js',
     'reads': "test('…') and it('…'), also inside describe('…'): Vitest and Playwright"},
    {'name': 'sql', 'files': r'\.sql$', 'reader': 'read_sql',
     'reads': "a comment line `-- AC-nn.m …`, or a string that starts with an AC id: SELECT ok(…, 'AC-nn.m …')"},
    {'name': 'python', 'files': r'(?:^|/)(?:test_[^/]*|[^/]*_test)\.py$', 'reader': 'read_python',
     'reads': 'the first line of the docstring of `def test_…`, also inside a class whose docstring opens with an AC id'},
]
SKIP_DIRS = {'node_modules', 'dist', 'build', 'coverage', '__pycache__', 'playwright-report', 'test-results'}

# JavaScript / TypeScript call names (Vitest, Playwright, Jest, Mocha).
JS_TEST = {'test', 'it', 'specify', 'xtest', 'xit', 'fit'}
JS_DESCRIBE = {'describe', 'suite', 'context', 'xdescribe', 'fdescribe'}
JS_SKIP = {'skip', 'todo', 'fixme'}                     # test.skip('…') · it.todo('…') · test.fixme('…')
JS_ONLY = {'only'}                                      # test.only('…') · describe.only('…')
JS_CONDITIONAL = {'skipIf', 'runIf'}                    # test.skipIf(cond)('…'): counted, and listed
JS_TAKES_ARGS_FIRST = {'each', 'for', 'skipIf', 'runIf'}  # test.each(table)('…'): the name is in the second call
JS_PASS_THROUGH = {'concurrent', 'sequential', 'serial', 'parallel', 'describe'}
# test.fails('…') (Vitest) · it.failing('…') (Jest) · test.fail('…') / test.fail() in a body (Playwright): the runner
# reports "passed" when the body FAILED, so such a test proves the opposite of its criterion. Not counted, like a skip.
JS_INVERTED = {'fails', 'failing', 'fail'}
INVERTED_WHY = 'expected to fail (.{mod}): it reports "passed" when the code under test fails, so it proves nothing'
#   any other member (beforeEach, step, use, extend, configure, info, slow, expect …) is not a test declaration.

# SQL.
SQL_COMMENT = re.compile(r'^\s*--\s*(?:test:\s*)?(AC-\d.*?)\s*$')
SQL_STRING = re.compile(r"'(AC-\d(?:[^']|'')*)'")
SQL_SKIP = re.compile(r'\b(?:skip|todo|todo_start)\s*\(', re.I)

# Python decorators.
PY_SKIP = {'skip'}                                      # @pytest.mark.skip · @unittest.skip
PY_CONDITIONAL = {'skipif', 'skipIf', 'skipUnless', 'xfail'}

# A test name: the criterion id, then row ids (singles, lists, or `RF-01 to RF-12`).
NAME_AC = re.compile(r'^(AC-\d{2}\.\d+)(?![\d.]*\d)(.*)$', re.S)
NAME_ROW = re.compile(r'^[\s,;:·/+&()\[\]]*(?:and\s+)?([A-Z]{2}-\d{2})(?![\d.]*\d)')
NAME_RANGE = re.compile(r'^\s*(?:to|through|\.\.)\s*([A-Z]{2}-\d{2})(?![\d.]*\d)')
NAME_AC_ANYWHERE = re.compile(r'\bAC-\d{2}\.\d+\b')
# ═════════════════════════════════════════════════════════════════════════════════════════════════════════════


def shared(name):
    """A sibling module, loaded by path once (so `python3 -I` works and PrdError is one class everywhere)."""
    key = '_shared_' + name
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, os.path.join(HERE, name + '.py'))
        sys.modules[key] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[key])
    return sys.modules[key]


P = shared('prd')


# ── names ────────────────────────────────────────────────────────────────────
def leading_rows(text):
    """(rows, ranges, rest): the row ids that open a text. A range keeps its two ends in `ranges`."""
    rows, ranges, rest = [], [], text
    while True:
        m = NAME_ROW.match(rest)
        if not m or m.group(1)[:2] in ('ST', 'AC'):
            break
        rid, rest = m.group(1), rest[m.end():]
        r = NAME_RANGE.match(rest)
        if r and r.group(1)[:2] == rid[:2]:
            ranges.append([rid, r.group(1)])
            rest = rest[r.end():]
        elif rid not in rows:
            rows.append(rid)
    return rows, ranges, rest


def parse_name(name):
    """{'ac', 'rows', 'ranges', 'malformed'} for a test name. 'ac' is None when the name does not start with one."""
    s = name.strip()
    m = NAME_AC.match(s)
    if not m:
        return {'ac': None, 'rows': [], 'ranges': [], 'malformed': bool(re.match(r'^AC-\d', s))}
    rows, ranges, _ = leading_rows(m.group(2))
    return {'ac': m.group(1), 'rows': rows, 'ranges': ranges, 'malformed': False}


def entry(path, line, lang, title, parents=(), skipped='', only=False, conditional=False, dynamic=False):
    """One test as the trace sees it. `parents` are (title, skipped) of the describe blocks around it, outermost
    first. The criterion comes from the test's own name, else from the nearest describe that opens with one."""
    own = parse_name(title)
    ac, rows, ranges, via = own['ac'], own['rows'], own['ranges'], None
    if ac is None and not own['malformed']:
        for ptitle, _ in reversed(parents):
            up = parse_name(ptitle)
            if up['ac']:
                r2, g2, _ = leading_rows(title)
                ac, via = up['ac'], ptitle
                rows = list(dict.fromkeys(up['rows'] + r2))
                ranges = up['ranges'] + g2
                break
    for ptitle, pskip in parents:
        if pskip and not skipped:
            skipped = f'inside a skipped block ("{ptitle}")'
    return {'ac': ac, 'file': path, 'line': line, 'name': ' > '.join([p[0] for p in parents] + [title]),
            'title': title, 'rows': rows, 'ranges': ranges, 'lang': lang, 'skipped': skipped, 'only': only,
            'conditional': conditional, 'dynamic': dynamic, 'malformed': own['malformed'], 'inherited_from': via}


# ── JavaScript / TypeScript ──────────────────────────────────────────────────
_IDENT = re.compile(r'[A-Za-z_$][\w$]*')
_MEMBERS = re.compile(r'(?:\s*\.\s*[A-Za-z_$][\w$]*)*')


def _js_string(text, i):
    """The string literal that starts at text[i] (a quote or a backtick): (value, index after it, dynamic).
    For a template with ${…}, value is the text before the first ${ and dynamic is True."""
    q, j, out, dynamic, n = text[i], i + 1, [], False, len(text)
    while j < n:
        c = text[j]
        if c == '\\' and j + 1 < n:
            if not dynamic:
                out.append({'n': '\n', 't': '\t'}.get(text[j + 1], text[j + 1]))
            j += 2
            continue
        if c == q:
            return ''.join(out), j + 1, dynamic
        if q != '`' and c == '\n':
            return ''.join(out), j, dynamic               # an unterminated string ends with its line
        if q == '`' and c == '$' and text[j + 1:j + 2] == '{':
            dynamic, depth, j = True, 1, j + 2
            while j < n and depth:
                if text[j] in '\'"`':
                    _, j, _ = _js_string(text, j)
                    continue
                depth += {'{': 1, '}': -1}.get(text[j], 0)
                j += 1
            continue
        if not dynamic:
            out.append(c)
        j += 1
    return ''.join(out), n, dynamic


def _js_skip_space(text, i):
    """The index of the next character that is neither white space nor inside a comment."""
    n = len(text)
    while i < n:
        if text[i].isspace():
            i += 1
        elif text.startswith('//', i):
            j = text.find('\n', i)
            i = n if j < 0 else j
        elif text.startswith('/*', i):
            j = text.find('*/', i + 2)
            i = n if j < 0 else j + 2
        else:
            break
    return i


def _js_group_end(text, i):
    """text[i] is '(' : the index after its matching ')'."""
    depth, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in '\'"`':
            _, i, _ = _js_string(text, i)
            continue
        j = _js_skip_space(text, i) if c == '/' else i
        if j != i:
            i = j
            continue
        depth += {'(': 1, '[': 1, '{': 1, ')': -1, ']': -1, '}': -1}.get(c, 0)
        i += 1
        if depth == 0:
            return i
    return n


def read_js(text, path):
    """Tests in a JavaScript or TypeScript file. Reads the source; it does not run it, so a name must be a literal."""
    tests, only, unreadable = [], [], []
    starts = [0] + [m.end() for m in re.finditer(r'\n', text)]

    def line_of(pos):
        return bisect.bisect_right(starts, pos)

    stack, depth, i, n, last = [], 0, 0, len(text), ''     # last: the last code character seen (regex or division?)
    while i < n:
        c = text[i]
        if c.isspace():
            i += 1
            continue
        if c == '/' and text[i + 1:i + 2] in ('/', '*'):
            i = _js_skip_space(text, i)
            continue
        if c == '/' and (last == '' or last in '(,=:[!&|?{};+-*%<>~^'):   # a regex literal, not a division
            j, in_class = i + 1, False
            while j < n and text[j] != '\n':
                if text[j] == '\\':
                    j += 2
                    continue
                if text[j] == '[':
                    in_class = True
                elif text[j] == ']':
                    in_class = False
                elif text[j] == '/' and not in_class:
                    break
                j += 1
            i, last = j + 1, '/'
            continue
        if c in '\'"`':
            _, i, _ = _js_string(text, i)
            last = '"'
            continue
        if c in '([{':
            depth += 1
        elif c in ')]}':
            depth -= 1
            while stack and stack[-1]['depth'] >= depth:
                stack.pop()
        m = _IDENT.match(text, i) if (c.isalpha() or c in '_$') else None
        if not m:
            last, i = c, i + 1
            continue
        base, end = m.group(0), m.end()
        prev = text[i - 1] if i else ''
        if (base not in JS_TEST and base not in JS_DESCRIBE) or (prev and (prev.isalnum() or prev in '._$')):
            last, i = 'a', end
            continue
        mm = _MEMBERS.match(text, end)
        mods = re.findall(r'[A-Za-z_$][\w$]*', mm.group(0))
        j = _js_skip_space(text, mm.end())
        known = JS_SKIP | JS_ONLY | JS_CONDITIONAL | JS_TAKES_ARGS_FIRST | JS_PASS_THROUGH | JS_INVERTED
        if j >= n or text[j] not in '(`' or any(x not in known for x in mods):
            last, i = 'a', end
            continue
        if mods and mods[-1] in JS_TAKES_ARGS_FIRST:           # test.each(table)('name', fn)
            j = _js_group_end(text, j) if text[j] == '(' else _js_string(text, j)[1]
            j = _js_skip_space(text, j)
        if j >= n or text[j] != '(':
            last, i = 'a', end
            continue
        kind = 'describe' if (base in JS_DESCRIBE or 'describe' in mods) else 'test'
        skip = next((x for x in mods if x in JS_SKIP), '') or ('skip' if base.startswith('x') else '')
        is_only = bool(set(mods) & JS_ONLY) or base in ('fit', 'fdescribe')
        cond = bool(set(mods) & JS_CONDITIONAL)
        inv = next((x for x in mods if x in JS_INVERTED), '')
        a = _js_skip_space(text, j + 1)
        line = line_of(i)
        if a < n and text[a] in '\'"`':
            title, after, dynamic = _js_string(text, a)
            title = re.sub(r'\s+', ' ', title).strip()
            parents = [(b['title'], b['skip']) for b in stack if b['kind'] == 'describe']
            if kind == 'test':
                why = {'skip': 'skipped (.skip)', 'todo': 'not written (.todo)', 'fixme': 'skipped (.fixme)'}.get(skip, '')
                if inv and not why:
                    why = INVERTED_WHY.format(mod=inv)
                e = entry(path, line, 'typescript', title, parents, why, is_only, cond, dynamic)
                e['inverted'] = bool(inv)
                tests.append(e)
                stack.append({'kind': 'test', 'title': title, 'depth': depth, 'skip': bool(skip), 'entry': e})
            else:
                stack.append({'kind': 'describe', 'title': title, 'depth': depth, 'skip': bool(skip)})
            if is_only:
                only.append({'file': path, 'line': line, 'name': title, 'what': f'{base}.{".".join(mods)}'
                             if mods else base})
        elif kind == 'test' and (skip in ('skip', 'fixme') or inv):
            inside = next((b for b in reversed(stack) if b['kind'] == 'test'), None)
            if inside:                                         # Playwright: test.skip() / test.fail() inside a test body
                if a < n and text[a] == ')':
                    if inv:
                        inside['entry']['skipped'] = inside['entry']['skipped'] or INVERTED_WHY.format(mod=inv)
                        inside['entry']['inverted'] = True
                    else:
                        inside['entry']['skipped'] = inside['entry']['skipped'] or f'skips itself (test.{skip}() on line {line})'
                else:
                    inside['entry']['conditional'] = True
                    if inv:                                    # test.fail(cond, …): expected to fail when cond holds, and
                        inside['entry']['inverted'] = True     # a report can't say which run that was: never proof
        elif not (kind == 'test' and (skip or inv)):
            unreadable.append({'file': path, 'line': line,
                               'why': f'the name given to {base}(…) is not a string literal, so it can\'t be read'})
        last, i = 'a', j                                       # go on at the '(' so the depth is counted
    return {'tests': tests, 'only': only, 'unreadable': unreadable}


# ── SQL ──────────────────────────────────────────────────────────────────────
def read_sql(text, path):
    tests = []
    for n, line in enumerate(text.split('\n'), 1):
        m = SQL_COMMENT.match(line)
        if m:
            tests.append(entry(path, n, 'sql', m.group(1)))
            continue
        code = line.split('--')[0]
        for m in SQL_STRING.finditer(code):
            tests.append(entry(path, n, 'sql', m.group(1).replace("''", "'"),
                               skipped='skipped (skip or todo on the same line)' if SQL_SKIP.search(code) else ''))
    return {'tests': tests, 'only': [], 'unreadable': []}


# ── Python ───────────────────────────────────────────────────────────────────
def read_python(text, path):
    tree = ast.parse(text)                                     # SyntaxError is reported by scan_files
    tests, unreadable = [], []

    def marks(node):
        names = set()
        for d in node.decorator_list:
            d = d.func if isinstance(d, ast.Call) else d
            names.add(d.attr if isinstance(d, ast.Attribute) else getattr(d, 'id', ''))
        return names

    def visit(body, parents):
        for node in body:
            if isinstance(node, ast.ClassDef):
                doc = (ast.get_docstring(node) or node.name).strip().split('\n')[0]
                visit(node.body, parents + [(doc, bool(marks(node) & PY_SKIP))])
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith('test'):
                doc = (ast.get_docstring(node) or '').strip().split('\n')[0].strip()
                mk = marks(node)
                tests.append(entry(path, node.lineno, 'python', doc or node.name, parents,
                                   'skipped (a skip decorator)' if mk & PY_SKIP else '',
                                   conditional=bool(mk & PY_CONDITIONAL)))
    visit(tree.body, [])
    return {'tests': tests, 'only': [], 'unreadable': unreadable}


# ── files ────────────────────────────────────────────────────────────────────
def language_of(path):
    p = path.replace(os.sep, '/')
    return next((l for l in LANGUAGES if re.search(l['files'], p)), None)


def test_files(paths):
    """(files, errors): every file under `paths` that a reader takes, sorted. A path that does not exist is an error."""
    files, errors = [], []
    for p in paths:
        if os.path.isfile(p):
            if language_of(p):
                files.append(p)
            else:
                errors.append(f'{p}: no reader for this kind of file (see LANGUAGES in ac_tests.py).')
        elif os.path.isdir(p):
            for d, dirs, names in os.walk(p):
                dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and not x.startswith('.'))
                files += [os.path.join(d, f) for f in sorted(names) if language_of(os.path.join(d, f))]
        else:
            errors.append(f'{p}: not found.')
    return list(dict.fromkeys(files)), errors


def scan_files(paths):
    """Everything read from the test files: {'tests', 'only', 'unreadable', 'files', 'errors'}."""
    files, errors = test_files([paths] if isinstance(paths, str) else list(paths))
    out = {'tests': [], 'only': [], 'unreadable': [], 'files': files, 'errors': errors}
    for f in files:
        try:
            text = open(f, encoding='utf-8').read()
            got = globals()[language_of(f)['reader']](text, f)
        except (OSError, UnicodeDecodeError, SyntaxError, ValueError, RecursionError) as e:
            out['errors'].append(f'{f}: can\'t be read ({type(e).__name__}: {e}).')
            continue
        for k in ('tests', 'only', 'unreadable'):
            out[k] += got[k]
    return out


def scan(paths):
    """{AC id: [{file, line, name, rows, …}]} for every test whose name starts with an AC id (or sits in a describe
    that does). Skipped tests are included, with `skipped` saying why; coverage() does not count them."""
    by = {}
    for t in scan_files(paths)['tests']:
        if t['ac']:
            by.setdefault(t['ac'], []).append(t)
    return dict(sorted(by.items()))


# ── coverage against a PRD ───────────────────────────────────────────────────
def coverage(prd, found, stories=None):
    """Compare what scan_files() found with a parsed PRD. `stories` limits the scope (default: every story)."""
    idx = P.criteria_index(prd)
    scope_stories = list(stories) if stories else list(prd['stories'])
    scope = [c['id'] for s in scope_stories for c in prd['stories'][s]['criteria']]
    in_scope = set(scope)
    counted = {a: [] for a in scope}
    row_tests = {(a, r): [] for a in scope for r in idx[a][1]['rows']}
    fix, uncited, skipped, conditional, dynamic, multi, misplaced, malformed = [], [], [], [], [], [], [], []
    outside = 0

    def ref(t, **extra):
        return dict({'file': t['file'], 'line': t['line'], 'name': t['name']}, **extra)

    for t in found['tests']:
        if t['malformed']:
            malformed.append(ref(t, why='the name starts like a criterion id but is not written AC-nn.m'))
            continue
        if not t['ac']:
            if NAME_AC_ANYWHERE.search(t['name']):
                misplaced.append(ref(t, why='the criterion id is not at the start of the name, so it is not counted'))
            continue
        ac = t['ac']
        if ac not in idx:
            fix.append(ref(t, id=ac, why=f'{ac} is not a criterion in the PRD'))
            continue
        cited = idx[ac][1]['rows']
        rows = list(t['rows'])
        for lo, hi in t['ranges']:
            ends = [x for x in (lo, hi) if x not in prd['rows']]
            if ends or prd['rows'][lo]['table'] != prd['rows'][hi]['table']:
                rows += [lo, hi]
                continue
            order = prd['tables'][prd['rows'][lo]['table']]['rows']
            a, b = order.index(lo), order.index(hi)
            rows += order[a:b + 1] if a <= b else [lo, hi]
        rows = list(dict.fromkeys(rows))
        good = []
        for r in rows:
            if r not in prd['rows']:
                fix.append(ref(t, id=r, why=f'{r} is not a table row in the PRD'))
            elif r not in cited:
                uncited.append(ref(t, id=r, why=f'{ac} does not cite {r}, so the row is not counted'))
            else:
                good.append(r)
        if ac not in in_scope:
            outside += 1
            continue
        if t['skipped']:
            skipped.append(ref(t, why=t['skipped']))
            continue
        if t['conditional']:
            conditional.append(ref(t, why='expected to fail under a condition (test.fail(condition)), so its "passed" '
                                   'result is not proof' if t.get('inverted') else
                                   'runs only under a condition (skipIf, runIf, or test.skip(condition))'))
        if t['dynamic']:
            dynamic.append(ref(t, why='the name is built at run time (${…}); only the part before it was read'))
        if len(good) > 1:
            multi.append(ref(t, rows=good))
        counted[ac].append(t)
        for r in good:
            row_tests[(ac, r)].append(t)
    missing_c = [a for a in scope if not counted[a]]
    missing_r = [{'criterion': a, 'row': r} for (a, r), ts in row_tests.items() if not ts]
    only = found.get('only', [])
    ok = not missing_c and not missing_r and not fix and not malformed and not only
    return {
        'prd': {'path': prd['path'], 'version': prd['version'], 'sha256': prd['sha256']},
        'scope': {'stories': scope_stories, 'all_stories': not stories},
        'tests': {'read': len(found['tests']), 'counted': sum(len(v) for v in counted.values()),
                  'files': len(found.get('files', [])), 'outside_scope': outside},
        'criteria': {'covered': len(scope) - len(missing_c), 'total': len(scope), 'missing': missing_c},
        'rows': {'covered': len(row_tests) - len(missing_r), 'total': len(row_tests), 'missing': missing_r},
        'fix': fix + malformed, 'only': only, 'skipped': skipped, 'conditional': conditional, 'dynamic': dynamic,
        'uncited_rows': uncited, 'misplaced': misplaced, 'unreadable': found.get('unreadable', []),
        'several_rows_in_one_test': multi,
        'by_criterion': {a: {'story': idx[a][0],
                             'tests': [{'file': t['file'], 'line': t['line'], 'name': t['name']} for t in counted[a]],
                             'rows': {r: len(row_tests[(a, r)]) for r in idx[a][1]['rows']}} for a in scope},
        'ok': ok,
    }


def status_line(res):
    c, r = res['criteria'], res['rows']
    return (f'Trace: criteria with a test {c["covered"]} of {c["total"]} · rows cited by a test {r["covered"]} of '
            f'{r["total"]} · Fix {len(res["fix"])} · .only {len(res["only"])} · skipped {len(res["skipped"])}')


def render(res):
    c, r = res['criteria'], res['rows']
    scope = 'every story' if res['scope']['all_stories'] else ', '.join(res['scope']['stories'])
    L = [f'PRD {res["prd"]["path"]} v{res["prd"]["version"]} · sha256 {res["prd"]["sha256"][:12]}… · scope: {scope}',
         f'Tests read: {res["tests"]["read"]} in {res["tests"]["files"]} files · counted for this scope: '
         f'{res["tests"]["counted"]}' + (f' · for other stories: {res["tests"]["outside_scope"]}'
                                         if res['tests']['outside_scope'] else ''),
         f'Criteria with a test: {c["covered"]} of {c["total"]}']
    if c['missing']:
        L.append('  no test: ' + ', '.join(c['missing']))
    L.append(f'Rows cited by a test: {r["covered"]} of {r["total"]}')
    if r['missing']:
        by = {}
        for m in r['missing']:
            by.setdefault(m['criterion'], []).append(m['row'])
        L += [f'  no test: {a} {", ".join(rows)}' for a, rows in by.items()]

    def block(title, items, show):
        if items:
            L.append(f'{title}: {len(items)}')
            L.extend(f'  {x["file"]}:{x["line"]}  {show(x)}' for x in items)

    block('Fix · a test cites an id that does not exist', res['fix'], lambda x: f'"{x["name"]}" — {x["why"]}')
    block('Fix · .only left in (the other tests in the file do not run)', res['only'],
          lambda x: f'{x["what"]}("{x["name"]}")')
    block('Skipped (not counted)', res['skipped'], lambda x: f'"{x["name"]}" — {x["why"]}')
    block('Check · a row the criterion does not cite', res['uncited_rows'], lambda x: f'"{x["name"]}" — {x["why"]}')
    block('Check · criterion id not at the start of the name', res['misplaced'], lambda x: f'"{x["name"]}"')
    block('Check · runs under a condition (counted)', res['conditional'], lambda x: f'"{x["name"]}"')
    block('Check · name built at run time (counted for the part that was read)', res['dynamic'],
          lambda x: f'"{x["name"]}"')
    block('Check · a name that can\'t be read', res['unreadable'], lambda x: x['why'])
    block('Note · one test cites several rows', res['several_rows_in_one_test'],
          lambda x: f'"{x["name"]}" ({len(x["rows"])} rows)')
    L.append(status_line(res))
    return '\n'.join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--prd', required=True)
    ap.add_argument('--tests', nargs='+', required=True, metavar='PATH')
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--stories', help='ST-01,ST-04')
    g.add_argument('--pack', help='a story pack written by story_pack.py')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    try:
        prd = P.parse_prd(a.prd)
    except P.PrdError as e:
        print(f'!! {e}', file=sys.stderr)
        return 2
    stories = None
    if a.stories:
        stories = [s.strip() for s in a.stories.split(',') if s.strip()]
        unknown = [s for s in stories if s not in prd['stories']]
        if unknown:
            print(f'!! not a story in {a.prd}: {", ".join(unknown)}', file=sys.stderr)
            return 2
    if a.pack:
        SP = shared('story_pack')
        try:
            pack = SP.load_pack(a.pack)
        except SP.PackError as e:
            print(f'!! {e}', file=sys.stderr)
            return 2
        sid = pack['story'].get('id')
        if pack['prd'].get('sha256') != prd['sha256'] or sid not in prd['stories']:
            print(f'!! {a.pack} is stale: it was built from PRD sha256 {str(pack["prd"].get("sha256"))[:12]}… and '
                  f'the PRD is now {prd["sha256"][:12]}…. Run story_pack.py {a.prd} {sid}', file=sys.stderr)
            return 2
        stories = [sid]
    found = scan_files(a.tests)
    if found['errors']:
        for e in found['errors']:
            print(f'!! {e}', file=sys.stderr)
        return 2
    res = coverage(prd, found, stories)
    print(json.dumps(res, indent=1, sort_keys=True, ensure_ascii=False) if a.json else render(res))
    return 0 if res['ok'] else 1


if __name__ == '__main__':
    sys.exit(main())

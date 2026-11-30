#!/usr/bin/env python3
"""Test results, read from the reports the test runners write, so a checker can say "the tests pass" from evidence
instead of from a builder's word. review-code and release-gate both read reports through this file.

  test_report.py REPORT [REPORT ...]                 counts by status, and the failed and skipped names
  test_report.py REPORT ... --prd docs/<app>/01-prd.md [--stories ST-01,ST-04]
                                                     per criterion (and row): passed, failed, skipped or no result
  --json   print the result as JSON

Formats, told apart by content, not by file name:
  vitest     `vitest run --reporter=json --outputFile=…` (the Jest-compatible JSON: testResults[].assertionResults[])
  playwright `playwright test --reporter=json` (suites[].specs[].tests[]; one result per project, e.g. a viewport)
  junit      JUnit XML (<testsuite><testcase>), as pytest, pgTAP runners and most CI tools write it

A test's criterion and rows are read by the same rule as the trace (`ac_tests.entry`): the test's own name first,
else the nearest describe block that opens with an AC id. A criterion PASSES only when at least one of its results
passed and none failed; skipped results prove nothing. A row passes the same way, counting only results that carry
that row. A failure outside any test (a file that did not load, a runner error, a JUnit suite that counts more
failures than it lists) becomes a failed result with no criterion, so it fails the run. A flaky result (passed on a
retry) counts as passed and is listed under `flaky`. A Playwright test marked test.fail() (expectedStatus "failed")
reads `inverted`, never passed: the runner says "expected" when its body failed. Vitest's test.fails is not marked in
its report; a caller that needs it drops those names using ac_tests' source scan (`inverted`). Reads only. Standard library only. Runs under `python3 -I`.
Exit code: 0 no failed result (and, with --prd, every criterion and cited row of the stories passes) · 1 otherwise ·
2 a report can't be read or its format is unknown.
"""
import argparse, importlib.util, json, os, sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True


def shared(name):
    key = '_shared_' + name
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, os.path.join(HERE, name + '.py'))
        sys.modules[key] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[key])
    return sys.modules[key]


T = shared('ac_tests')


class ReportError(Exception):
    pass


STATUS = {  # every runner's word → passed / failed / skipped
    'passed': 'passed', 'pass': 'passed', 'expected': 'passed', 'flaky': 'passed',
    'failed': 'failed', 'fail': 'failed', 'unexpected': 'failed', 'timedout': 'failed', 'interrupted': 'failed',
    'error': 'failed', 'broken': 'failed',
    'skipped': 'skipped', 'pending': 'skipped', 'todo': 'skipped', 'disabled': 'skipped', 'focused': 'passed',
    'inverted': 'inverted',
}


def result(fmt, report, file, title, parents, status, project=None, flaky=False):
    e = T.entry(file or '', 0, fmt, title, [(p, '') for p in parents if p])
    st = STATUS.get(str(status).lower().replace('_', ''))
    if st is None:
        raise ReportError(f'{report}: unknown test status "{status}" for "{e["name"]}"')
    return {'name': e['name'], 'title': title, 'ac': e['ac'], 'rows': e['rows'], 'ranges': e['ranges'],
            'status': st, 'file': file or '', 'project': project, 'flaky': flaky, 'format': fmt, 'report': report}


def run_error(fmt, report, where, message):
    """A failure outside any test (a file that did not load, a crashed worker): a failed result with no criterion,
    so "no failed result" can never be read from a run that broke before its tests ran."""
    msg = ' '.join(str(message or 'the run failed outside any test').split())[:200]
    return {'name': f'[run error] {where}: {msg}', 'title': '', 'ac': None, 'rows': [], 'ranges': [],
            'status': 'failed', 'file': where, 'project': None, 'flaky': False, 'format': fmt, 'report': report,
            'run_error': True}


def need_list(v, what, report):
    if not isinstance(v, list):
        raise ReportError(f'{report}: {what} should be a list, found {type(v).__name__}')
    return v


def read_vitest(data, report):
    out = []
    for f in need_list(data.get('testResults'), 'testResults', report):
        if not isinstance(f, dict):
            raise ReportError(f'{report}: an entry of testResults is not an object')
        need_list(f.get('assertionResults', []), 'assertionResults', report)
        file = f.get('name') or f.get('testFilePath') or ''
        mine = [result('vitest', report, file, a.get('title', ''), a.get('ancestorTitles', []), a.get('status', ''))
                for a in f.get('assertionResults', [])]
        out += mine
        if str(f.get('status', '')).lower() == 'failed' and not any(r['status'] == 'failed' for r in mine):
            out.append(run_error('vitest', report, file, f.get('message') or f.get('failureMessage')))
    if (data.get('success') is False or (data.get('numFailedTestSuites') or 0) > 0 or (data.get('numRuntimeErrorTestSuites') or 0) > 0) \
            and not any(r['status'] == 'failed' for r in out):
        out.append(run_error('vitest', report, report, 'the report says the run did not succeed'))
    return out


def read_playwright(data, report):
    out = []

    def walk(suite, parents, file):
        file = suite.get('file') or file
        title = suite.get('title', '')
        # the outermost suite is the file itself: its title is the file name, not a describe block
        here = parents if (not parents and title and (title == file or title.endswith(('.ts', '.js', '.tsx', '.mjs')))) \
            else parents + [title]
        for spec in suite.get('specs', []):
            for t in spec.get('tests', []):
                st = t.get('status')
                if st is None:   # older reports: take the last attempt
                    rs = t.get('results') or [{}]
                    st = rs[-1].get('status', '')
                # test.fail(): Playwright expects the body to fail and reports "expected" when it did, so the
                # result proves the opposite of its criterion. It is "inverted", never "passed".
                if str(t.get('expectedStatus', '')).lower() == 'failed' and str(st).lower() in ('expected', 'flaky', 'passed'):
                    st = 'inverted'
                out.append(result('playwright', report, spec.get('file') or file, spec.get('title', ''), here, st,
                                  project=t.get('projectName'), flaky=(st == 'flaky')))
        for s in suite.get('suites', []):
            walk(s, here, file)

    for s in need_list(data.get('suites'), 'suites', report):
        walk(s, [], '')
    for e in data.get('errors', []) or []:
        out.append(run_error('playwright', report, (e.get('location') or {}).get('file', report) if isinstance(e, dict) else report,
                             e.get('message') if isinstance(e, dict) else e))
    if ((data.get('stats') or {}).get('unexpected') or 0) > 0 and not any(r['status'] == 'failed' for r in out):
        out.append(run_error('playwright', report, report, 'stats.unexpected > 0 but no failed test was listed'))
    return out


def read_junit(text, report):
    try:
        root = ET.fromstring(text)
    except ET.ParseError as e:
        raise ReportError(f'{report}: not valid XML ({e})')
    out = []
    for case in root.iter('testcase'):
        kids = {c.tag for c in case}
        st = 'failed' if kids & {'failure', 'error'} else 'skipped' if 'skipped' in kids else 'passed'
        out.append(result('junit', report, case.get('file') or case.get('classname') or '', case.get('name', ''),
                          [], st))
    for suite in root.iter('testsuite'):
        direct = [c for c in suite if c.tag == 'testcase']
        bad_cases = sum(1 for c in direct if {k.tag for k in c} & {'failure', 'error'})
        try:
            said = int(suite.get('errors') or 0) + int(suite.get('failures') or 0)
        except ValueError:
            said = 0
        if said > bad_cases or any(c.tag in ('error', 'failure') for c in suite):
            out.append(run_error('junit', report, suite.get('name') or report,
                                 f'the suite reports {said} failures or errors but lists {bad_cases} failed tests'))
    return out


def load(path):
    """Every test result in one report file. A report of a known format whose inside has the wrong shape (a list
    where an object belongs, a null test, a title that is not text) is a ReportError, never a crash."""
    try:
        return _load(path)
    except ReportError:
        raise
    except (TypeError, AttributeError, KeyError, ValueError, IndexError) as e:
        raise ReportError(f'{path}: the report has an unexpected shape ({type(e).__name__}: {e})')


def _load(path):
    try:
        with open(path, encoding='utf-8-sig') as f:
            text = f.read()
    except OSError as e:
        raise ReportError(f'{path}: can\'t be read ({e.strerror})')
    s = text.lstrip()
    if s.startswith('<'):
        return read_junit(text, path)
    try:
        data = json.loads(text)
    except ValueError:
        raise ReportError(f'{path}: neither JSON nor XML')
    if isinstance(data, dict) and 'testResults' in data:
        return read_vitest(data, path)
    if isinstance(data, dict) and 'suites' in data and 'config' in data:
        return read_playwright(data, path)
    raise ReportError(f'{path}: unknown report format (expected vitest JSON, playwright JSON or JUnit XML)')


def load_all(paths):
    out = []
    for p in paths:
        out += load(p)
    return out


def summary(results):
    c = {'passed': 0, 'failed': 0, 'skipped': 0, 'inverted': 0}
    for r in results:
        c[r['status']] += 1
    return {'counts': c, 'total': len(results),
            'failed': [r['name'] + (f' [{r["project"]}]' if r['project'] else '') for r in results if r['status'] == 'failed'],
            'skipped': [r['name'] for r in results if r['status'] == 'skipped'],
            'flaky': [r['name'] + (f' [{r["project"]}]' if r['project'] else '') for r in results if r['flaky']],
            'run_errors': [r['name'] for r in results if r.get('run_error')]}


def _rows_of(r, prd_rows):
    rows = set(r['rows'])
    for a, b in r['ranges']:
        if a[:2] == b[:2]:
            lo, hi = int(a[3:]), int(b[3:])
            rows |= {f'{a[:2]}-{n:02d}' for n in range(lo, hi + 1) if f'{a[:2]}-{n:02d}' in prd_rows}
    return rows


def by_criterion(prd, results, stories=None):
    """{'criteria': {AC: verdict}, 'rows': {"AC RF-01": verdict}, 'ok': bool}. verdict = passed / failed /
    skipped only / no result. Only the criteria of `stories` (all when None)."""
    sts = stories or sorted(prd['stories'])
    unknown = [s for s in sts if s not in prd['stories']]
    if unknown:
        raise ReportError(f'not in the PRD: {", ".join(unknown)}')
    prd_rows = set(prd.get('rows', {}))
    crit, rows = {}, {}
    for s in sts:
        for x in prd['stories'][s]['criteria']:
            mine = [r for r in results if r['ac'] == x['id']]
            crit[x['id']] = verdict(mine)
            for row in x.get('rows', []):
                rows[f'{x["id"]} {row}'] = verdict([r for r in mine if row in _rows_of(r, prd_rows)])
    ok = all(v == 'passed' for v in crit.values()) and all(v == 'passed' for v in rows.values())
    return {'criteria': crit, 'rows': rows, 'ok': ok}


def verdict(rs):
    """passed · failed · expected-to-fail only (Playwright test.fail(): proves nothing) · skipped only · no result."""
    if any(r['status'] == 'failed' for r in rs):
        return 'failed'
    if any(r['status'] == 'passed' for r in rs):
        return 'passed'
    if any(r['status'] == 'inverted' for r in rs):
        return 'expected-to-fail only'
    return 'skipped only' if rs else 'no result'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('reports', nargs='+')
    ap.add_argument('--prd')
    ap.add_argument('--stories')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    try:
        results = load_all(a.reports)
        out = {'reports': a.reports, **summary(results)}
        ok = out['counts']['failed'] == 0
        if a.prd:
            P = shared('prd')
            try:
                prd = P.parse_prd(a.prd)
            except P.PrdError as e:
                raise ReportError(f'{a.prd}: the PRD can\'t be read ({e})')
            bc = by_criterion(prd, results, a.stories.split(',') if a.stories else None)
            out.update(bc)
            ok = ok and bc['ok']
    except ReportError as e:
        print(f'!! {e}', file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(out, indent=1, sort_keys=True))
    else:
        c = out['counts']
        print(f'{out["total"]} results: {c["passed"]} passed · {c["failed"]} failed · {c["skipped"]} skipped')
        for n in out['failed']:
            print(f'  FAILED  {n}')
        if a.prd:
            bad = {k: v for k, v in {**out['criteria'], **out['rows']}.items() if v != 'passed'}
            n_c = sum(v == 'passed' for v in out['criteria'].values())
            print(f'criteria passing: {n_c} of {len(out["criteria"])} · rows passing: '
                  f'{sum(v == "passed" for v in out["rows"].values())} of {len(out["rows"])}')
            for k, v in sorted(bad.items()):
                print(f'  {v:12}  {k}')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())

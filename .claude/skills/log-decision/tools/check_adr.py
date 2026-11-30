#!/usr/bin/env python3
"""log-decision rule checks (D01-D12) plus the common header rules (C01-C05, from review-doc's check_doc.py).
The maker's structure self-check, and the rule layer review-doc adopts for doc_type: adr (reference/review_rules.md).
It checks structure only; the judgment criteria J1-J9 belong to review-doc, run separately.

  check_adr.py docs/<app>/adr/ADR-001-<slug>.md      one ADR (+ the folder rules D12 for its folder)
  check_adr.py docs/<app>/adr                         every ADR in the folder
  --today YYYY-MM-DD   pin the date (tests) · --json   machine-readable · --quiet   status line only

Order of operations, every time an ADR changes:
  1. index_adr.py <adr-dir>      writes README.md (D12 is a Fix until the index matches the files)
  2. check_adr.py <adr-dir>      this check
  3. readiness.py <adr-dir>      what is still open; with --gate at G5

A file named like an ADR with no header is checked all the same: one D00 Fix for the header, plus every rule that
reads the body. It is skipped (D00 Note) only when its first line marks it legacy on purpose, with a reason:
  <!-- legacy-adr: <one sentence: why this record stays in its old format> -->
CRLF line ends, a byte-order mark and blank lines before the header are normalized, never a reason to skip.

Grades: Fix = the gate sends it back · Check = worth a look · Note = for information. Prints; never writes into
the repo.
Exit code: 0 Rules pass (no Fix), 1 Needs work, 2 the input can't be read.
"""
import argparse, datetime as dt, importlib.util, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True     # loading modules by path must not leave __pycache__ in any skill folder


def _load(name):
    s = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + '.py'))
    m = importlib.util.module_from_spec(s); s.loader.exec_module(m)
    return m


L = _load('adrlib')
IX = _load('index_adr')
cd = L.cd
cd.REQUIRED['adr'] = L.REQUIRED          # in memory only: check_common's C02 then knows the ADR sections


def _shared(name):
    """A module of .claude/skills/_shared, loaded by path once (so `python3 -I` works and PrdError is one class)."""
    key = '_shared_' + name
    if key not in sys.modules:
        s = importlib.util.spec_from_file_location(key, os.path.join(HERE, '..', '..', '_shared', name + '.py'))
        sys.modules[key] = importlib.util.module_from_spec(s); s.loader.exec_module(sys.modules[key])
    return sys.modules[key]


P = _shared('prd')


def prd_doc(path, prd):
    """The PRD an ADR names, read once: None when the file is missing, else its requirement ids, status, type and
    `problems` (the shared reader's, empty for a document that is not a PRD). Read through `_shared/prd.py` since
    2026-11-30 (G2 owed item 1: this file read the Requirements table with its own regex, so an ADR could pass D07
    against a PRD the build tools refuse)."""
    p = os.path.join(L.repo_root(path), prd)
    if not os.path.isfile(p):
        return None
    head, _ = P.read_head(p)
    doc_type, status = head.get('doc_type') or '', head.get('status') or ''
    if doc_type != 'prd':
        return {'reqs': set(), 'status': status, 'doc_type': doc_type, 'problems': []}
    parsed, problems = P.check_read(p)
    return {'reqs': set(parsed['requirements']) if parsed else set(), 'status': status, 'doc_type': doc_type,
            'problems': problems}


def prd_reqs(path, prd):
    d = prd_doc(path, prd)
    return None if d is None else d['reqs']


def check_adr(a, today, F):
    """The D rules for one ADR. A header-less file (a['headless']) gets every rule that reads the body or the file
    name; the rules that read the header are covered by its one D00 Fix."""
    path, raw, h, sec = a['path'], a['raw'], a['head'], a['sections']
    headless = a.get('headless', False)
    name = os.path.basename(path)
    rid, title = h.get('id') or '', h.get('title') or ''
    if not isinstance(rid, str):
        rid = ''
    # D01 id, title and file name agree
    fm = L.FILE_RX.match(name)
    if not headless and not L.ID_RX.match(rid):
        F.add('D01', 'Fix', 'header', f'Header `id` "{rid}" is not `ADR-nnn`.', 'Set `id: ADR-nnn` (three digits, never reused).')
    if not fm:
        F.add('D01', 'Fix', name, f'File name "{name}" is not `ADR-nnn-<slug>.md` (lowercase, hyphens).',
              'Rename it, e.g. `ADR-004-booking-store.md`.')
    elif rid and f'ADR-{fm.group(1)}' != rid:
        F.add('D01', 'Fix', name, f'File name says ADR-{fm.group(1)}, header says {rid}.', 'Make them the same id.')
    if not headless and (not title or isinstance(title, list)):
        F.add('D01', 'Fix', 'header', 'Header `title` is missing.', 'Add `title:`: the decision in one line, as a statement.')
    h1 = re.search(r'(?m)^#\s+(ADR-\d+)\b', a['body'])
    if h1 and L.ID_RX.match(rid) and h1.group(1) != rid:
        F.add('D01', 'Fix', 'title line', f'The title line says {h1.group(1)}, the header says {rid}.', 'Make them the same id.')
    # D02 kind
    kind = h.get('kind') or ''
    if not headless and kind not in L.KINDS:
        F.add('D02', 'Fix', 'header', f'Header `kind` "{kind}" is not one of {", ".join(L.KINDS)}.',
              'Pick the kind; tool-choice and architecture ADRs carry an extra section.')
    # D03 options: a tradeoff table
    head, rows = L.first_table(sec.get('Options', ''))
    labels = []
    for r in rows:
        m = re.match(r'^([A-Z])\.\s+\S', L.strip_md(r[0]) if r else '')
        if not m:
            F.add('D03', 'Fix', 'Options', f'Option "{L.strip_md(r[0])[:40] if r else ""}" has no `A.`-style label.',
                  'Start each option cell with its letter: `A. <option>`.')
            continue
        labels.append(m.group(1))
        if len(r) < len(head) or any(not c.strip() for c in r[:len(head)]):
            F.add('D03', 'Fix', f'Option {m.group(1)}', f'Option {m.group(1)} has a blank tradeoff cell.',
                  'Fill every cell; an unknown is a `confirm —` placeholder.')
    if len(labels) < 2:
        F.add('D03', 'Fix', 'Options', f'{len(labels)} option(s) in the tradeoff table; a decision needs at least 2 real ones.',
              'Add the strongest alternative you rejected, with what it would have been good at.')
    if head and len(head) < 3:
        F.add('D03', 'Fix', 'Options', 'The tradeoff table compares on fewer than 2 criteria.',
              'Add columns for the criteria that decide it (one per requirement or constraint that matters).')
    if len(labels) != len(set(labels)):
        F.add('D03', 'Fix', 'Options', 'Two options share a letter.', 'Label options A, B, C…')
    # D04 decision chooses one option from the table
    chosen = re.findall(r'Chosen:\s*([A-Z])\b', L.strip_md(sec.get('Decision', '')))
    if len(chosen) != 1:
        F.add('D04', 'Fix', 'Decision', f'The decision names {len(chosen)} options; it must name exactly one.',
              'Start the section with `**Chosen: B.**` and the decision in one sentence.')
    elif chosen[0] not in labels:
        F.add('D04', 'Fix', 'Decision', f'Chosen option {chosen[0]} is not in the tradeoff table.', 'Choose an option from the table.')
    # D05 door, D06 cost to reverse
    d = L.door(sec)
    if d not in L.DOORS:
        F.add('D05', 'Fix', 'Door and cost to reverse', f'Door "{d}" is not one-way or two-way.',
              'Write `Door: one-way` (hard to undo) or `Door: two-way` (cheap to undo).')
    elif all(x in L.door_line(sec) for x in L.DOORS):
        F.add('D05', 'Fix', 'Door and cost to reverse', 'The `Door:` line names both one-way and two-way.',
              'Choose one: `Door: one-way` (hard to undo) or `Door: two-way` (cheap to undo).')
    c = L.cost(sec)
    if not c:
        F.add('D06', 'Fix', 'Door and cost to reverse', 'No `Cost to reverse:` line.', 'Add `Cost to reverse: <size> — <what would be redone>`.')
    elif not (L.SIZE_RX.search(c) or cd.CONFIRM_RX.search(c)):
        F.add('D06', 'Fix', 'Door and cost to reverse', f'Cost to reverse "{c[:60]}" has no size.',
              'Give a size (minutes, hours, days, weeks, dollars) and what would be redone, or a `confirm —` placeholder.', quote=c[:160])
    # D07 requirements served
    ids, lifecycle = L.serves(sec)
    prd = h.get('prd')
    pdoc = prd_doc(path, prd) if prd and not isinstance(prd, list) else None
    known = pdoc['reqs'] if pdoc else None
    if headless:
        pass                                  # no header to name a PRD: the D00 Fix covers it
    elif not prd or isinstance(prd, list):
        if ids:
            F.add('D07', 'Fix', 'header', 'The ADR cites requirements but the header names no PRD.', 'Add `prd: docs/<app>/01-prd.md`.')
    elif pdoc is None:
        F.add('D07', 'Fix', 'header', f'PRD `{prd}` not found.', 'Fix the `prd:` path.')
    elif pdoc['doc_type'] != 'prd':
        F.add('D07', 'Fix', 'header', f'`prd: {prd}` is a doc_type "{pdoc["doc_type"]}", not a PRD.', 'Point `prd:` at the app\'s `01-prd.md`.')
    elif pdoc['problems']:
        F.add('D07', 'Fix', 'header', f'The shared PRD reader (_shared/prd.py) refuses `{prd}` ({len(pdoc["problems"])} '
              f'problem{"s" if len(pdoc["problems"]) != 1 else ""}; first: {P.problem_text(pdoc["problems"][0])}), so the '
              f'requirements this ADR serves cannot be checked against it.', 'Fix the PRD with write-prd; review-doc P13 lists every problem.')
    elif ids and pdoc['status'] != 'approved':
        F.add('D07', 'Fix', 'header', f'PRD `{prd}` is status "{pdoc["status"]}", not approved: gate G2 has not passed.',
              'Requirements come first: get the PRD approved. A risk spike cites no REQ id and writes `Lifecycle: <why>`.')
    if not ids and not lifecycle:
        F.add('D07', 'Fix', 'Requirements served', 'The ADR serves no requirement.',
              'List the REQ ids it serves, or write `Lifecycle: <why it serves the process, not the app>`.')
    for i in ids:
        if known is not None and i not in known:
            F.add('D07', 'Fix', 'Requirements served', f'{i} does not exist in {prd}.', 'Cite an existing requirement.')
    # D08 consequences
    cons = sec.get('Consequences', '')
    if len(re.findall(r'(?m)^\s*[-*]\s+\S', cons)) < 2:
        F.add('D08', 'Check', 'Consequences', 'Fewer than two consequences.', 'Name what gets easier and what gets harder.')
    if not re.search(r'Revisit when:\s*\S', L.strip_md(cons)):
        F.add('D08', 'Check', 'Consequences', 'No `Revisit when:` line.', 'Say what fact or date would reopen this decision.')
    # D09 tool-choice: why this tool
    if kind == 'tool-choice':
        if 'Why this tool' not in sec:
            F.add('D09', 'Fix', 'Why this tool', 'A tool-choice ADR needs a "## Why this tool" section.', 'Add it from the template.')
        else:
            _, wr = L.first_table(sec['Why this tool'])
            have = {L.strip_md(r[0]): (r[1] if len(r) > 1 else '') for r in wr if r}
            for k in L.WHY_ROWS:
                if k not in have:
                    F.add('D09', 'Fix', 'Why this tool', f'Row "{k}" is missing.', f'Add the row `| {k} | … |`.')
                elif not L.strip_md(have[k]) or L.strip_md(have[k]) in L.NONE_CELL:
                    F.add('D09', 'Fix', 'Why this tool', f'Row "{k}" is blank.', 'Answer it, or write a `confirm —` placeholder.')
    # D10 architecture: infra readiness
    if kind == 'architecture':
        check_readiness(a, today, F)
    if headless:
        return                                # D11 reads the header
    # D11 status
    st = h.get('status') or ''
    if st not in L.STATUSES:
        F.add('D11', 'Fix', 'header', f'Status "{st}" is not one of {", ".join(L.STATUSES)}.', 'Use draft until the owner decides.')
    if st == 'approved':
        on = L.parse_date(str(h.get('approved_on') or ''))
        if on is None:
            F.add('D11', 'Fix', 'header', 'Status is approved but `approved_on` is not a date.',
                  'Only the owner approves: add `approved_on: YYYY-MM-DD` with the owner\'s words in the session, or set status back to draft.')
        elif on > today:
            F.add('D11', 'Fix', 'header', f'`approved_on` {on} is in the future.',
                  'An approval is dated the day the owner gave it; until then the status is draft or in-review.')
    if st == 'superseded':
        sb = str(h.get('superseded_by') or '')
        folder = os.path.dirname(os.path.abspath(path))
        if not L.ID_RX.match(sb) or not any(os.path.basename(p).startswith(sb + '-') for p in L.adr_files(folder)):
            F.add('D11', 'Fix', 'header', f'Superseded, but `superseded_by` "{sb}" is not an ADR in this folder.',
                  'Name the ADR that replaces it.')
        elif sb == rid:
            F.add('D11', 'Fix', 'header', f'`superseded_by` {sb} is this ADR itself.', 'Name the ADR that replaces it.')


def check_readiness(a, today, F):
    sec = a['sections']
    if 'Infra readiness' not in sec:
        F.add('D10', 'Fix', 'Infra readiness', 'An architecture ADR needs a "## Infra readiness" section.', 'Add the table from the template.')
        return
    head, rows = L.readiness(sec)
    if [L.strip_md(c) for c in head[:len(L.READY_COLS)]] != L.READY_COLS:
        F.add('D10', 'Fix', 'Infra readiness', f'Columns must be {" | ".join(L.READY_COLS)}.', 'Use the template table.')
        return
    root = L.repo_root(a['path'])
    seen = set()
    for r in rows:
        area, item, plan, st, ev, owner, by = (r[k] for k in L.READY_COLS)
        where = f'{area}/{item}'
        j = L.judge_line(r, root, a['path'])       # the same judgment readiness.py --gate uses
        evp = j['evidence']
        if not j['known_item']:
            F.add('D10', 'Fix', where, f'"{where}" is not a readiness item.', 'Items: ' + '; '.join(
                f'{k}: {", ".join(v)}' for k, v in L.READINESS.items()))
            continue
        if (area, item) in seen:
            F.add('D10', 'Fix', where, f'{where} is listed twice.', 'One line per item.')
        seen.add((area, item))
        if st not in L.READY_STATUS:
            F.add('D10', 'Fix', where, f'{where} status "{st}" is not done, planned or n/a.', 'Set the status.')
            continue
        if st == 'n/a' and not j['reason_ok']:
            F.add('D10', 'Fix', where, f'{where} is n/a, but ' + (
                f'"{plan[:60]}" is not a reason.' if plan.strip('—–- ') else 'the Plan cell gives no reason.'),
                  'Say in one sentence why the item does not apply to this design (a fact, at least four words).')
        elif not j['plan_ok']:
            F.add('D10', 'Fix', where, f'{where} has no plan.', 'Say what will be in place.')
        if not j['by_valid']:
            F.add('D10', 'Fix', where, f'{where}: `By` date {by} is not a calendar date.', 'Set `By` to a real date, YYYY-MM-DD.')
        if st == 'done':
            if not evp:
                F.add('D10', 'Fix', where, f'{where} is done but names no evidence.', 'Point at the file that proves it (a test, a config, a run log).')
            elif j['evidence_problem']:
                F.add('D10', 'Fix', where, f'{where} is done but its evidence `{evp}` {j["evidence_problem"]}.',
                      'Evidence is an existing, non-empty file inside the repo that is not this ADR. Fix the path, or set the status to planned.')
        if st == 'planned':
            if not evp:
                F.add('D10', 'Fix', where, f'{where} is planned but names no evidence path.', 'Name where the proof will live, so release-gate can look.')
            elif j['evidence_problem']:
                F.add('D10', 'Fix', where, f'{where} is planned but its evidence path `{evp}` {j["evidence_problem"]}.',
                      'Name a file inside the repo where the proof will live.')
            if not owner or owner.lower() in L.NONE_CELL:
                F.add('D10', 'Fix', where, f'{where} is planned with no owner.', 'Name the owner (a role is fine).')
            if not L.DATE_RX.match(by):
                F.add('D10', 'Fix', where, f'{where} is planned with no due date.', 'Set `By` to YYYY-MM-DD.')
            elif j['by'] is not None and j['by'] < today:
                F.add('D10', 'Check', where, f'{where} was due {by} and is not done.', 'Finish it, or move the date and say why.')
    for area, items in L.READINESS.items():
        for item in items:
            if (area, item) not in seen:
                F.add('D10', 'Fix', 'Infra readiness', f'{area}/{item} is missing.', f'Add a line for {area}/{item} (n/a needs a reason).')


INDEX_CMD = 'python3 -I .claude/skills/log-decision/tools/index_adr.py'


def check_folder(folder, F):
    """D12. Every id a file claims counts: the header id, the number in the file name, and (with no header) the id
    in the title line. So an old file that reuses a number is caught whatever it says inside.
    Returns the command to run first when the index is missing or stale, else None."""
    files = L.adr_files(folder)
    ids = {}
    for p in files:
        a = L.read(p)
        name = os.path.basename(p)
        claimed = set()
        hid = a['head'].get('id')
        if isinstance(hid, str) and hid:
            claimed.add(hid)
        nm = re.match(r'(?i)^ADR-(\d{3})-', name)
        if nm:
            claimed.add('ADR-' + nm.group(1))
        if a['headless'] and L.legacy_fields(a['raw'])['id']:
            claimed.add(L.legacy_fields(a['raw'])['id'])
        for i in claimed:
            ids.setdefault(i, []).append(name)
    for i, names in sorted(ids.items()):
        if len(names) > 1:
            F.add('D12', 'Fix', 'folder', f'{i} is used by {len(names)} files: {", ".join(names)}.', 'Ids are never shared or reused.')
    rp = os.path.join(folder, 'README.md')
    have = open(rp, encoding='utf-8').read() if os.path.exists(rp) else None
    if have != IX.render(folder):
        cmd = f'{INDEX_CMD} {os.path.relpath(folder, L.repo_root(rp))}'
        F.add('D12', 'Fix', 'README.md', 'The decision index ' + (
            'is missing: the index is written before this check runs.' if have is None else 'is stale.'),
              f'Run `{cmd}` first, then this check again; never edit the index by hand.')
        return cmd
    return None


def common_rules(a, today, F):
    """review-doc's C01-C05 on one ADR, plus two guards on this side.
    A confirm-by date that fits YYYY-MM-DD and is not on the calendar (2026-02-30): the shared rule decides when it
    can. If it raises instead, the date is masked, the shared rule runs again, and the C04 Fix is added here, so
    the check never ends in a traceback whatever version of check_doc.py is loaded.
    A header-less file gets no C01 / C05: its D00 Fix covers the header."""
    orig = a['raw'].splitlines()
    n0 = len(F.items)
    args = (a['head'], a['body'], a['sections'], a['order'], 'adr', today, F, a['path'])
    try:
        cd.check_common(a['raw'], *args)
    except ValueError:
        del F.items[n0:]
        lines, bad = list(orig), []
        for i, line in enumerate(lines):
            for m in cd.CONFIRM_RX.finditer(line):
                d = m.group('date')
                if L.DATE_RX.match(d) and L.parse_date(d) is None:
                    bad.append((i + 1, d))
                    line = line[:m.start('date')] + '2999-12-31' + line[m.end('date'):]     # same length: spans hold
            lines[i] = line
        cd.check_common('\n'.join(lines), *args)
        touched = {i for i, _ in bad}
        for f in F.items[n0:]:
            m = re.fullmatch(r'line (\d+)', f['where'])
            if m and int(m.group(1)) in touched and f.get('quote'):
                f['quote'] = orig[int(m.group(1)) - 1].strip()[:160]
        for i, d in bad:
            F.add('C04', 'Fix', f'line {i}', f'Confirm-by date "{d}" is not a day in the calendar.', 'Use a real date, YYYY-MM-DD.',
                  quote=orig[i - 1].strip()[:160])
    if a.get('headless'):
        F.items[n0:] = [f for f in F.items[n0:] if f['rule'] not in ('C01', 'C05')]
    # C03, template leftovers: any `<…>` placeholder in the header, a heading or a section counts as blank
    seen = {(f['where'], f['message']) for f in F.items[n0:] if f['rule'] == 'C03'}
    for i, ph in L.placeholders(a['raw']):
        if any(w == f'line {i}' and ph in msg for w, msg in seen):
            continue
        seen.add((f'line {i}', ph))
        F.add('C03', 'Fix', f'line {i}', f'"{ph}" is template text left unfilled; it counts as blank.',
              'Replace it with the answer, or write `confirm — <who>, by <YYYY-MM-DD>`.', quote=orig[i - 1].strip()[:160])


def run(target, today):
    target = os.path.abspath(target)
    F = cd.Findings()
    single = os.path.isfile(target)
    folder = os.path.dirname(target) if single else target
    files = [target] if single else L.adr_files(folder)
    checked, legacy = [], []
    for p in files:
        a = L.read(p)
        name = os.path.basename(p)
        if a['legacy']:
            legacy.append(name)
            F.add('D00', 'Note', name, f'Marked legacy on purpose ("{a["marker"]}"); listed in the index, not rule-checked.', None)
            continue
        if not a['headless'] and a['head'].get('doc_type') != 'adr':
            print(f'!! {p}: doc_type is "{a["head"].get("doc_type")}", expected adr', file=sys.stderr); sys.exit(2)
        n0 = len(F.items)
        if a['headless']:
            F.add('D00', 'Fix', 'header', 'No `doc_type: adr` header' + (
                ', and the legacy marker gives no reason.' if a['marker'] is not None else
                ': a file named like an ADR is checked as one.'),
                  'Add the header from assets/adr_template.md (doc_type, app, id, title, kind, version, status, owner, prd, '
                  'sources). Only a record kept in its old format on purpose starts with '
                  '`<!-- legacy-adr: <one sentence: why> -->`.')
        elif a['marker'] is not None:
            F.add('D00', 'Fix', 'line 1', 'A legacy marker sits on a file that has the ADR header.',
                  'Remove the `<!-- legacy-adr: … -->` line: this file is checked as an ADR.')
        common_rules(a, today, F)
        check_adr(a, today, F)
        if not single:
            for f in F.items[n0:]:
                f['where'] = f'{name} · {f["where"]}'
        checked.append(name)
    run_first = check_folder(folder, F)
    counts = {g: sum(1 for f in F.items if f['grade'] == g) for g in ('Fix', 'Check', 'Note')}
    return {'schema': 'log-decision/1', 'target': os.path.relpath(target, L.repo_root(target)),
            'status': 'Needs work' if counts['Fix'] else 'Rules pass', 'counts': counts,
            'checked': checked, 'legacy': legacy, 'run_first': run_first, 'findings': F.items}


def a_date(s):
    try:
        return dt.date.fromisoformat(s)
    except ValueError:
        raise argparse.ArgumentTypeError(f'"{s}" is not a calendar date (YYYY-MM-DD)')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('target')
    ap.add_argument('--today', type=a_date)
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args()
    if not os.path.exists(a.target):
        print(f'!! {a.target} not found', file=sys.stderr); sys.exit(2)
    today = a.today or dt.date.today()
    out = run(a.target, today)
    if a.json:
        print(json.dumps(out, indent=1, ensure_ascii=False))
    else:
        c = out['counts']
        print(f'{out["status"]}: Fix {c["Fix"]} · Check {c["Check"]} · Note {c["Note"]} · {len(out["checked"])} ADR(s) checked'
              + (f' · legacy {len(out["legacy"])}' if out['legacy'] else '') + ' · judgments not run (review-doc)')
        if not a.quiet:
            for g in ('Fix', 'Check', 'Note'):
                for f in (x for x in out['findings'] if x['grade'] == g):
                    print(f'  {g:5} {f["rule"]} · {f["where"]} — {f["message"]}')
                    if f.get('suggested'):
                        print(f'        Suggested: {f["suggested"]}')
            if out['run_first']:
                print(f'Run first: {out["run_first"]}   (order: index_adr.py, then check_adr.py, then readiness.py)')
    sys.exit(1 if out['counts']['Fix'] else 0)


if __name__ == '__main__':
    main()

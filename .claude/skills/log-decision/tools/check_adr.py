#!/usr/bin/env python3
"""log-decision rule checks (D01-D12) plus the common header rules (C01-C05, from review-doc's check_doc.py).
The maker's structure self-check, and the rule layer review-doc adopts for doc_type: adr (reference/review_rules.md).
It checks structure only; the judgment criteria J1-J9 belong to review-doc, run separately.

  check_adr.py docs/<app>/adr/ADR-001-<slug>.md      one ADR (+ the folder rules D12 for its folder)
  check_adr.py docs/<app>/adr                         every ADR in the folder; legacy files are a Note
  --today YYYY-MM-DD   pin the date (tests) · --json   machine-readable · --quiet   status line only

Grades: Fix = the gate sends it back · Check = worth a look · Note = for information. Prints; never writes a file.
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


def prd_reqs(path, prd):
    p = os.path.join(L.repo_root(path), prd)
    if not os.path.exists(p):
        return None
    _, _, _, sec, _ = cd.parse(p)
    return set(re.findall(r'(?m)^\|\s*(REQ-\d{2})\s*\|', sec.get('Requirements', '')))


def check_adr(a, today, F):
    path, raw, h, sec = a['path'], a['raw'], a['head'], a['sections']
    name = os.path.basename(path)
    rid, title = h.get('id') or '', h.get('title') or ''
    # D01 id, title and file name agree
    fm = L.FILE_RX.match(name)
    if not L.ID_RX.match(rid if isinstance(rid, str) else ''):
        F.add('D01', 'Fix', 'header', f'Header `id` "{rid}" is not `ADR-nnn`.', 'Set `id: ADR-nnn` (three digits, never reused).')
    if not fm:
        F.add('D01', 'Fix', name, f'File name "{name}" is not `ADR-nnn-<slug>.md` (lowercase, hyphens).',
              'Rename it, e.g. `ADR-004-booking-store.md`.')
    elif rid and f'ADR-{fm.group(1)}' != rid:
        F.add('D01', 'Fix', name, f'File name says ADR-{fm.group(1)}, header says {rid}.', 'Make them the same id.')
    if not title or isinstance(title, list):
        F.add('D01', 'Fix', 'header', 'Header `title` is missing.', 'Add `title:`: the decision in one line, as a statement.')
    # D02 kind
    kind = h.get('kind') or ''
    if kind not in L.KINDS:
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
    c = L.cost(sec)
    if not c:
        F.add('D06', 'Fix', 'Door and cost to reverse', 'No `Cost to reverse:` line.', 'Add `Cost to reverse: <size> — <what would be redone>`.')
    elif not (L.SIZE_RX.search(c) or cd.CONFIRM_RX.search(c)):
        F.add('D06', 'Fix', 'Door and cost to reverse', f'Cost to reverse "{c[:60]}" has no size.',
              'Give a size (hours, days, weeks, dollars) and what would be redone, or a `confirm —` placeholder.', quote=c[:160])
    # D07 requirements served
    ids, lifecycle = L.serves(sec)
    prd = h.get('prd')
    known = prd_reqs(path, prd) if prd and not isinstance(prd, list) else None
    if not prd or isinstance(prd, list):
        if ids:
            F.add('D07', 'Fix', 'header', 'The ADR cites requirements but the header names no PRD.', 'Add `prd: docs/<app>/01-prd.md`.')
    elif known is None:
        F.add('D07', 'Fix', 'header', f'PRD `{prd}` not found.', 'Fix the `prd:` path.')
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
    # D11 status
    st = h.get('status') or ''
    if st not in L.STATUSES:
        F.add('D11', 'Fix', 'header', f'Status "{st}" is not one of {", ".join(L.STATUSES)}.', 'Use draft until the owner decides.')
    if st == 'approved' and not L.DATE_RX.match(str(h.get('approved_on') or '')):
        F.add('D11', 'Fix', 'header', 'Status is approved but `approved_on` is not a date.',
              'Only the owner approves: add `approved_on: YYYY-MM-DD` with the owner\'s words in the session, or set status back to draft.')
    if st == 'superseded':
        sb = str(h.get('superseded_by') or '')
        folder = os.path.dirname(os.path.abspath(path))
        if not L.ID_RX.match(sb) or not any(os.path.basename(p).startswith(sb + '-') for p in L.adr_files(folder)):
            F.add('D11', 'Fix', 'header', f'Superseded, but `superseded_by` "{sb}" is not an ADR in this folder.',
                  'Name the ADR that replaces it.')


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
        if area not in L.READINESS or item not in L.READINESS[area]:
            F.add('D10', 'Fix', where, f'"{where}" is not a readiness item.', 'Items: ' + '; '.join(
                f'{k}: {", ".join(v)}' for k, v in L.READINESS.items()))
            continue
        if (area, item) in seen:
            F.add('D10', 'Fix', where, f'{where} is listed twice.', 'One line per item.')
        seen.add((area, item))
        if st not in L.READY_STATUS:
            F.add('D10', 'Fix', where, f'{where} status "{st}" is not done, planned or n/a.', 'Set the status.')
            continue
        if not plan or plan in L.NONE_CELL:
            F.add('D10', 'Fix', where, f'{where} has no plan (for n/a: the reason).', 'Say what will be in place, or why it does not apply.')
        evp = L.evidence_path(ev)
        if st == 'done':
            if not evp:
                F.add('D10', 'Fix', where, f'{where} is done but names no evidence.', 'Point at the file that proves it (a test, a config, a run log).')
            elif not os.path.exists(os.path.join(root, evp)):
                F.add('D10', 'Fix', where, f'{where} is done but its evidence `{evp}` does not exist.', 'Fix the path, or set the status to planned.')
        if st == 'planned':
            if not evp:
                F.add('D10', 'Fix', where, f'{where} is planned but names no evidence path.', 'Name where the proof will live, so release-gate can look.')
            if not owner or owner in L.NONE_CELL:
                F.add('D10', 'Fix', where, f'{where} is planned with no owner.', 'Name the owner (a role is fine).')
            if not L.DATE_RX.match(by):
                F.add('D10', 'Fix', where, f'{where} is planned with no due date.', 'Set `By` to YYYY-MM-DD.')
            elif dt.date.fromisoformat(by) < today:
                F.add('D10', 'Check', where, f'{where} was due {by} and is not done.', 'Finish it, or move the date and say why.')
    for area, items in L.READINESS.items():
        for item in items:
            if (area, item) not in seen:
                F.add('D10', 'Fix', 'Infra readiness', f'{area}/{item} is missing.', f'Add a line for {area}/{item} (n/a needs a reason).')


def check_folder(folder, F):
    files = L.adr_files(folder)
    ids = {}
    for p in files:
        a = L.read(p)
        i = L.legacy_fields(a['raw'])['id'] if a['legacy'] else (a['head'].get('id') or '')
        if i:
            ids.setdefault(i, []).append(os.path.basename(p))
    for i, names in sorted(ids.items()):
        if len(names) > 1:
            F.add('D12', 'Fix', 'folder', f'{i} is used by {len(names)} files: {", ".join(names)}.', 'Ids are never shared or reused.')
    rp = os.path.join(folder, 'README.md')
    have = open(rp, encoding='utf-8').read() if os.path.exists(rp) else None
    if have != IX.render(folder):
        F.add('D12', 'Fix', 'README.md', 'The decision index ' + ('is missing.' if have is None else 'is stale.'),
              f'Run `index_adr.py {os.path.relpath(folder, L.repo_root(rp))}`; never edit the index by hand.')


def run(target, today):
    target = os.path.abspath(target)
    F = cd.Findings()
    single = os.path.isfile(target)
    folder = os.path.dirname(target) if single else target
    files = [target] if single else L.adr_files(folder)
    checked, legacy = [], []
    for p in files:
        a = L.read(p)
        if a['legacy']:
            if single:
                print(f'!! {os.path.basename(p)} has no doc_type: adr header (written before the template); '
                      'rewrite it from assets/adr_template.md to check it', file=sys.stderr)
                sys.exit(2)
            legacy.append(os.path.basename(p))
            F.add('D00', 'Note', os.path.basename(p), 'Written before the ADR template; listed in the index, not rule-checked.', None)
            continue
        if a['head'].get('doc_type') != 'adr':
            print(f'!! {p}: doc_type is "{a["head"].get("doc_type")}", expected adr', file=sys.stderr); sys.exit(2)
        n0 = len(F.items)
        cd.check_common(a['raw'], a['head'], a['body'], a['sections'], a['order'], 'adr', today, F, p)
        check_adr(a, today, F)
        if not single:
            for f in F.items[n0:]:
                f['where'] = f'{os.path.basename(p)} · {f["where"]}'
        checked.append(os.path.basename(p))
    check_folder(folder, F)
    counts = {g: sum(1 for f in F.items if f['grade'] == g) for g in ('Fix', 'Check', 'Note')}
    return {'schema': 'log-decision/1', 'target': os.path.relpath(target, L.repo_root(target)),
            'status': 'Needs work' if counts['Fix'] else 'Rules pass', 'counts': counts,
            'checked': checked, 'legacy': legacy, 'findings': F.items}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('target')
    ap.add_argument('--today')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args()
    if not os.path.exists(a.target):
        print(f'!! {a.target} not found', file=sys.stderr); sys.exit(2)
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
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
    sys.exit(1 if out['counts']['Fix'] else 0)


if __name__ == '__main__':
    main()

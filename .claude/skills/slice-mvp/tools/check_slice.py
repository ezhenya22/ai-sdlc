#!/usr/bin/env python3
"""slice-mvp's rule checks. Deterministic: same slice in, same findings out. Python 3 stdlib only.

  check_slice.py docs/<app>/03-mvp-slice.md                    rule checks, summary and findings to stdout
  check_slice.py docs/<app>/03-mvp-slice.md --json out.json     also write them as JSON (schema check-slice/1)
  check_slice.py docs/<app>/03-mvp-slice.md --uat-stub          print the UAT plan rows, one per AC of every in-story
  check_slice.py docs/<app>/03-mvp-slice.md --order             print the build order as JSON (for plan-program)
  check_slice.py ... --today YYYY-MM-DD                         pin the date (tests)

It reads the slice and the PRD its header names, and checks what code can decide: every Must requirement is in or has
a written reason, every story is in or out exactly once, the build order has no cycle and respects its dependencies,
risks have owners, UAT covers every acceptance criterion of every in-story. Rule ids are S01–S11 plus the common
C01–C04 rules from review-doc. Full rule list: ../reference/review_rules.md.

Grades: Fix = the gate sends it back · Check = worth a look. Status: Rules pass (no Fix) · Needs work (any Fix).
A rule-only run never says Ready: the judgment criteria are review-doc's job. The script never edits the slice.
Exit code: 0 Rules pass, 1 Needs work, 2 the slice or its PRD could not be read.
"""
import argparse, datetime as dt, hashlib, json, os, re, sys

REQUIRED = ['Summary', 'Stories in', 'Stories out', 'Cut line', 'Build order', 'Risks', 'Definition of done',
            'Release criteria', 'UAT plan', 'Change control', 'Open questions']
HEADER_KEYS = ['doc_type', 'app', 'version', 'status', 'owner', 'prd']
BLANK_RX = re.compile(r'\b(TBD|TODO|TBC|XXX)\b|\?\?\?|\[fill[^\]]*\]|lorem ipsum', re.I)
PLACEHOLDER_RX = re.compile(r'<[a-z][a-z0-9]*(?:[ -][a-z0-9/]+)+>')       # leftover template text: <app-folder>
CONFIRM_RX = re.compile(r'confirm\s*[—–-]\s*(?P<who>[^,\n|]*?)\s*,\s*by\s+(?P<date>[0-9]{4}-[0-9]{2}-[0-9]{2}|[^\s|,.;)]+)', re.I)
CONFIRM_LOOSE = re.compile(r'\bconfirm\s*[—–-]', re.I)
NONE_CELL = re.compile(r'^(?:—|–|-|none|n/a|)$', re.I)
BUILDER_RX = re.compile(r'\b(builder|build-story|claude|the author|author|AI|agent|model)\b', re.I)


# ── findings ─────────────────────────────────────────────────────────────────
class Findings:
    def __init__(self):
        self.items = []

    def add(self, rule, grade, where, message, fix=None, quote=None):
        fid = hashlib.sha1(f'{rule}|{where}|{message}'.encode()).hexdigest()[:8]
        if any(f['id'] == fid for f in self.items):
            return
        self.items.append({'id': fid, 'rule': rule, 'grade': grade, 'where': where, 'message': message,
                           'suggested': fix, 'quote': quote, 'source': 'rule'})


# ── reading (same header and section rules as review-doc/tools/check_doc.py) ──────────────────────────────────
def parse(path):
    raw = open(path, encoding='utf-8').read()
    m = re.match(r'^---\n(.*?)\n---\n', raw, re.S)
    head, body = {}, raw
    if m:
        body = raw[m.end():]
        key = None
        for line in m.group(1).splitlines():
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            item = re.match(r'^\s+-\s+(.*)$', line)
            if item and key:
                head.setdefault(key, [])
                if isinstance(head[key], list):
                    head[key].append(item.group(1).split('  #')[0].strip())
                continue
            kv = re.match(r'^([A-Za-z_]+):\s*(.*)$', line)
            if kv:
                key, val = kv.group(1), kv.group(2).split('  #')[0].strip()
                head[key] = val if val else []
    sections, cur = {}, None
    for line in body.splitlines():
        h = re.match(r'^##\s+(.*?)\s*$', line)
        if h and not line.startswith('###'):
            cur = h.group(1)
            sections[cur] = []
        elif cur is not None:
            sections[cur].append(line)
    return raw, head, {k: '\n'.join(v).strip() for k, v in sections.items()}


def table(text):
    """Rows of the first table in `text` as dicts keyed by lower-cased header, plus the raw header."""
    rows, header = [], None
    for line in text.splitlines():
        if not line.strip().startswith('|'):
            if header is not None and rows:
                break
            continue
        if re.match(r'^\s*\|[\s:\-|]+\|\s*$', line):
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if header is None:
            header = [c.lower() for c in cells]
        else:
            rows.append({header[i] if i < len(header) else f'col{i}': c for i, c in enumerate(cells)})
    return rows, header or []


def col(row, *names):
    for n in names:
        for k, v in row.items():
            if k == n or k.startswith(n):
                return v
    return ''


def load_prd(path):
    raw, head, sections = parse(path)
    reqs = {}
    for r in table(sections.get('Requirements', ''))[0]:
        rid = col(r, 'id')
        if re.match(r'REQ-\d{2}$', rid):
            reqs[rid] = {'text': col(r, 'requirement'), 'priority': col(r, 'priority')}
    stories = {}
    for b in re.split(r'(?m)^###\s+', sections.get('User stories', ''))[1:]:
        m = re.match(r'(ST-\d{2})\b\s*[—–-]?\s*(.*)', b.splitlines()[0])
        if not m:
            continue
        cited = re.findall(r'REQ-\d{2}', ' '.join(re.findall(r'Requirement[s]?:\s*([^\n]+)', b)))
        acs = {}
        for a, text in re.findall(r'(AC-\d{2}\.\d+)\**\s*(.*)', b):
            acs.setdefault(a, text.strip())
        stories[m.group(1)] = {'title': m.group(2).strip(), 'reqs': cited, 'acs': acs}
    return head, reqs, stories


def repo_root(path):
    d = os.path.dirname(os.path.abspath(path))
    while d != '/' and not os.path.isdir(os.path.join(d, 'sdlc')):
        d = os.path.dirname(d)
    return d if d != '/' else None


def resolve_doc(start, rel):
    """A header path is repo-relative (sdlc/ids.md). Fall back to each folder above `start`, so fixtures run in place."""
    root = repo_root(start)
    tries = [os.path.join(root, rel)] if root else []
    d = os.path.dirname(os.path.abspath(start))
    while True:
        tries.append(os.path.join(d, rel))
        if os.path.dirname(d) == d:
            break
        d = os.path.dirname(d)
    return next((t for t in tries if os.path.exists(t)), None)


def norm(s):
    return re.sub(r'\s+', ' ', re.sub(r'[*_`]', '', s)).strip().lower()


# ── common rules (same ids and meaning as review-doc) ───────────────────────
def check_common(path, raw, head, sections, today, F):
    for k in HEADER_KEYS:
        if k not in head or head[k] in ('', []):
            F.add('C01', 'Fix', 'header', f'Header field `{k}` is missing.', f'Add `{k}:` to the header (see assets/mvp_slice_template.md).')
    if head.get('doc_type') not in (None, [], 'mvp-slice'):
        F.add('C01', 'Fix', 'header', f'doc_type is "{head.get("doc_type")}", expected "mvp-slice".', 'Set `doc_type: mvp-slice`.')
    for name in REQUIRED:
        if name not in sections:
            F.add('C02', 'Fix', name, f'Section "## {name}" is missing.', f'Add a "## {name}" section.')
        elif not re.sub(r'<!--.*?-->', '', sections[name], flags=re.S).strip():
            F.add('C02', 'Fix', name, f'Section "## {name}" is empty.', 'Fill it, or write `None` and say why.')
    for i, line in enumerate(raw.splitlines(), 1):
        if line.startswith('#') or line.strip().startswith('<!--'):
            continue
        clean = re.sub(r'`[^`]*`', '', line)
        for m in list(BLANK_RX.finditer(clean)) + list(PLACEHOLDER_RX.finditer(clean)):
            F.add('C03', 'Fix', f'line {i}', f'"{m.group(0)}" counts as blank.',
                  'Answer it, or write `confirm — <who>, by <YYYY-MM-DD>`.', quote=line.strip()[:160])
        if not CONFIRM_LOOSE.search(line):
            continue
        ms = list(CONFIRM_RX.finditer(line))
        if not ms:
            F.add('C04', 'Fix', f'line {i}', 'A `confirm —` placeholder is missing its owner or date.',
                  'Write it as `confirm — <who>, by <YYYY-MM-DD>`.', quote=line.strip()[:160])
        for m in ms:
            who, date = m.group('who').strip(), m.group('date')
            if not who or who.lower() in ('who', '<who>', 'someone', 'tbd'):
                F.add('C04', 'Fix', f'line {i}', 'A `confirm —` placeholder has no named owner.', 'Name the person who will confirm it.',
                      quote=line.strip()[:160])
            if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', date):
                F.add('C04', 'Fix', f'line {i}', f'Confirm-by date "{date}" is not a date.', 'Use YYYY-MM-DD.')
            elif dt.date.fromisoformat(date) < today:
                F.add('C04', 'Check', f'line {i}', f'The confirm-by date {date} has passed.', 'Get the answer, or move the date and say why.',
                      quote=line.strip()[:160])


# ── the build-order graph ────────────────────────────────────────────────────
def find_cycle(edges):
    """edges: {node: [deps]}. Returns one cycle as a list of nodes (first == last), or None. Deterministic order."""
    state, stack = {}, []

    def visit(n):
        state[n] = 1
        stack.append(n)
        for d in sorted(edges.get(n, [])):
            if d not in edges:
                continue
            if state.get(d) == 1:
                return stack[stack.index(d):] + [d]
            if not state.get(d):
                c = visit(d)
                if c:
                    return c
        stack.pop()
        state[n] = 2
        return None

    for n in sorted(edges):
        if not state.get(n):
            c = visit(n)
            if c:
                return c
    return None


# ── slice rules ──────────────────────────────────────────────────────────────
def check_slice(path, raw, head, sections, F):
    prd_rel = head.get('prd') if isinstance(head.get('prd'), str) else None
    prd_p = resolve_doc(path, prd_rel) if prd_rel else None
    if not prd_p:
        fb = os.path.join(os.path.dirname(os.path.abspath(path)), '01-prd.md')
        if prd_rel:
            F.add('S01', 'Fix', 'header', f'PRD `{prd_rel}` not found.', 'Fix the path.')
        prd_p = fb if os.path.exists(fb) else None
    if not prd_p:
        print('!! no PRD found (header `prd:` or ./01-prd.md): nothing to slice', file=sys.stderr); sys.exit(2)
    phead, reqs, stories = load_prd(prd_p)
    if not stories:
        print(f'!! {prd_p} has no ST-nn stories', file=sys.stderr); sys.exit(2)
    if phead.get('status') != 'approved':
        F.add('S01', 'Fix', 'header', 'The PRD is not approved: G2 has not passed.', 'Pass G2 (and G3) before the slice goes to G4.')
    if head.get('status') == 'approved':
        F.add('S01', 'Check', 'header', 'status is approved: only the owner\'s words at G4 change it.', 'Check docs/<app>/gates/G4.md holds the owner\'s words.')

    # S02 · in/out stories exist and match the PRD · S04 · each story exactly once
    def story_rows(sec, label):
        out = {}
        for r in table(sections.get(sec, ''))[0]:
            cell = col(r, 'st', 'story', 'id')
            if NONE_CELL.match(cell):
                continue
            m = re.fullmatch(r'(ST-\d{2})', cell)
            if not m:
                F.add('S02', 'Fix', sec, f'"{cell}" in {label} is not an ST-nn id.', 'One story per row, first column ST-nn.')
                continue
            sid = m.group(1)
            if sid in out:
                F.add('S04', 'Fix', sid, f'{sid} is listed twice in {label}.', 'List each story once.')
            out[sid] = r
            if sid not in stories:
                F.add('S02', 'Fix', sid, f'{sid} is in {label} but not in the PRD.', 'Slice only stories the approved PRD has; a new story is a PRD change.')
                continue
            title = col(r, 'title')
            if title and norm(title) != norm(stories[sid]['title']):
                F.add('S02', 'Check', sid, f'{sid} title "{title}" differs from the PRD ("{stories[sid]["title"]}").', 'Copy the PRD title so readers and tools match.')
            rq = re.findall(r'REQ-\d{2}', col(r, 'requirement'))
            if rq and set(rq) != set(stories[sid]['reqs']):
                F.add('S02', 'Fix', sid, f'{sid} requirement {", ".join(rq)} differs from the PRD ({", ".join(stories[sid]["reqs"]) or "none"}).',
                      'Copy the requirement from the PRD.')
            pr = col(r, 'priority')
            prd_pr = sorted({reqs[q]['priority'] for q in stories[sid]['reqs'] if q in reqs})
            if pr and prd_pr and pr not in prd_pr:
                F.add('S02', 'Fix', sid, f'{sid} priority "{pr}" differs from the PRD ({", ".join(prd_pr)}).', 'Copy the priority from the PRD; a change is a PRD change.')
        return out

    ins, outs = story_rows('Stories in', 'Stories in'), story_rows('Stories out', 'Stories out')
    for s in sorted(set(ins) & set(outs)):
        F.add('S04', 'Fix', s, f'{s} is both in and out.', 'Decide: keep it in one table.')
    for s in stories:
        if s not in ins and s not in outs:
            F.add('S04', 'Fix', s, f'{s} ({stories[s]["title"]}) is neither in nor out.', 'Add it to Stories in, or to Stories out with a reason.')
    if not ins:
        F.add('S04', 'Fix', 'Stories in', 'No story is in MVP 1.', 'Put at least one end-to-end path in.')

    # S05 · every out row has a reason
    for s, r in outs.items():
        reason = col(r, 'reason')
        if NONE_CELL.match(reason) or BLANK_RX.search(reason):
            F.add('S05', 'Fix', s, f'{s} is out with no reason.', 'Say why it waits (what it costs, what it blocks), in the owner\'s words.')
        back = col(r, 'comes back', 'back', 'when')
        if NONE_CELL.match(back):
            F.add('S05', 'Check', s, f'{s} does not say when it comes back.', 'Name the release or the trigger (a metric, a date, a decision).')

    # S03 · every Must requirement is in, or each of its stories is out with a reason
    for rid, rq in reqs.items():
        if rq['priority'] != 'Must':
            continue
        its = [s for s in stories if rid in stories[s]['reqs']]
        if any(s in ins for s in its):
            continue
        reasoned = its and all(s in outs and not NONE_CELL.match(col(outs[s], 'reason')) for s in its)
        if not reasoned:
            F.add('S03', 'Fix', rid, f'Must {rid} ({rq["text"][:60]}) is not in MVP 1 and has no written reason.',
                  'Put one of its stories in, or list each of its stories in Stories out with the reason.')
        else:
            F.add('S03', 'Check', rid, f'Must {rid} is out of MVP 1.', 'Say in Cut line why a Must waits; the owner confirms it at G4.')

    # S06 · build order
    rows, header = table(sections.get('Build order', ''))
    for need in ('order', 'st', 'title', 'depends on', 'workstream'):
        if header and need not in header:
            F.add('S06', 'Fix', 'Build order', f'The build-order table has no "{need}" column.', 'Columns: Order | ST | Title | Depends on | Workstream.')
    order, deps, seen_orders = {}, {}, []
    for r in rows:
        sid, o = col(r, 'st'), col(r, 'order')
        if not re.fullmatch(r'ST-\d{2}', sid):
            F.add('S06', 'Fix', 'Build order', f'"{sid}" is not an ST-nn id.', 'One story per row.')
            continue
        if not re.fullmatch(r'\d+', o):
            F.add('S06', 'Fix', sid, f'{sid} order "{o}" is not a whole number.', 'Number the rows 1, 2, 3…')
            continue
        if sid in order:
            F.add('S06', 'Fix', sid, f'{sid} appears twice in the build order.', 'List each in-story once.')
        order[sid] = int(o)
        seen_orders.append(int(o))
        cell = col(r, 'depends on', 'depends')
        ds = re.findall(r'ST-\d{2}', cell)
        other = re.sub(r'ST-\d{2}|DEP-\d{2}|ADR-\d{3}|[\s,;]|and', '', cell, flags=re.I)
        if other and not NONE_CELL.match(other):
            F.add('S06', 'Check', sid, f'{sid} depends on "{cell}", which is not an id.', 'Name ST-nn (another story), DEP-nn (owed by another team) or ADR-nnn, or write —.')
        deps[sid] = ds
        ws = col(r, 'workstream')
        if not re.search(r'\bWS-\d{2}\b', ws):
            F.add('S06', 'Check', sid, f'{sid} workstream "{ws}" is not a WS-nn id.', 'Name the workstream as WS-nn (plan-program reads it).')
        if sid not in ins:
            F.add('S06', 'Fix', sid, f'{sid} is in the build order but not in Stories in.', 'Build only in-stories.')
    if sorted(seen_orders) != list(range(1, len(seen_orders) + 1)):
        F.add('S06', 'Fix', 'Build order', f'Order numbers {sorted(seen_orders)} are not 1 to {len(seen_orders)} with no gaps or repeats.', 'Number the rows 1, 2, 3…')
    for s in ins:
        if s not in order:
            F.add('S06', 'Fix', s, f'In-story {s} is not in the build order.', 'Give it a row and its dependencies.')
    for s, ds in deps.items():
        for d in ds:
            if d == s:
                F.add('S06', 'Fix', s, f'{s} depends on itself.', 'Remove it.')
            elif d not in ins:
                F.add('S06', 'Fix', s, f'{s} depends on {d}, which is not in MVP 1.', f'Put {d} in, or break the dependency and say how.')
            elif d in order and s in order and order[d] >= order[s]:
                F.add('S06', 'Fix', s, f'{s} (order {order[s]}) is built before or with its dependency {d} (order {order[d]}).',
                      f'Move {d} earlier than {s}.')
    cyc = find_cycle({s: [d for d in ds if d != s] for s, ds in deps.items()})
    if cyc:
        F.add('S06', 'Fix', 'Build order', f'The build order has a cycle: {" → ".join(cyc)}.', 'Break the cycle: split a story, or drop one dependency and say how.')

    # S07 · risks have an owner
    rrows, _ = table(sections.get('Risks', ''))
    rrows = [r for r in rrows if any(v.strip() for v in r.values())]
    if not rrows:
        F.add('S07', 'Fix', 'Risks', 'No risk row.', 'Add | Risk | Owner | Mitigation | with at least the riskiest unknown.')
    for i, r in enumerate(rrows, 1):
        if NONE_CELL.match(col(r, 'owner')):
            F.add('S07', 'Fix', f'Risks row {i}', f'Risk "{col(r, "risk")[:50]}" has no owner.', 'Name the person or role who will act on it.')
        if NONE_CELL.match(col(r, 'mitigation')):
            F.add('S07', 'Check', f'Risks row {i}', f'Risk "{col(r, "risk")[:50]}" has no mitigation.', 'Say what lowers it, or the trigger that makes the owner act.')

    # S08 · definition of done
    dod = sections.get('Definition of done', '').lower()
    if dod:
        need = [('tests written from the acceptance criteria, named by AC id', re.search(r'\btest', dod) and re.search(r'\bac\b|ac id|ac-|acceptance criteri', dod)),
                ('review-code', 'review-code' in dod),
                ('a fresh reviewer, never the author', re.search(r'fresh|never the author|not the author', dod)),
                ('the trace (requirement → story → AC → test → commit)', 'trace' in dod)]
        for what, ok in need:
            if not ok:
                F.add('S08', 'Fix', 'Definition of done', f'The definition of done does not name {what}.', f'Add a line for {what}.')

    # S09 · release criteria for G5
    rel = sections.get('Release criteria', '').lower()
    if rel:
        need = [('UAT', 'uat' in rel), ('one UAT step per acceptance criterion', re.search(r'step per (?:ac\b|acceptance)', rel)),
                ('a runner who did not build it', re.search(r'non-builder|did not build|didn\'t build|not a builder|never built', rel)),
                ('one end-to-end pass', re.search(r'end[- ]to[- ]end', rel)), ('the G5 go / no-go owner', 'g5' in rel or 'no-go' in rel)]
        for what, ok in need:
            if not ok:
                F.add('S09', 'Fix', 'Release criteria', f'The release criteria do not name {what}.', f'Add a line for {what}.')

    # S10 · UAT plan: one step per AC of every in-story, run by a non-builder, plus an end-to-end pass
    urows, _ = table(sections.get('UAT plan', ''))
    seen_ac = {}
    for r in urows:
        ac = col(r, 'ac')
        acs = re.findall(r'AC-\d{2}\.\d+', ac)
        if not acs:
            continue
        for a in acs:
            seen_ac[a] = seen_ac.get(a, 0) + 1
            st = 'ST-' + a[3:5]
            if st not in stories or a not in stories[st]['acs']:
                F.add('S10', 'Fix', a, f'UAT step for {a}: no such criterion in the PRD.', 'Use the PRD\'s AC ids (check_slice.py --uat-stub prints them).')
            elif st not in ins:
                F.add('S10', 'Fix', a, f'UAT step for {a}, but {st} is not in MVP 1.', 'Drop the step, or put the story in.')
        runner = col(r, 'run by', 'runner', 'tester')
        if NONE_CELL.match(runner):
            F.add('S10', 'Fix', ', '.join(acs), 'The UAT step has no runner.', 'Name the role (or person) who did not build it.')
        elif BUILDER_RX.search(runner) and not CONFIRM_RX.search(runner):
            F.add('S10', 'Fix', ', '.join(acs), f'UAT runner "{runner}" is a builder.', 'UAT is run by someone who did not build it.')
    for a, n in seen_ac.items():
        if n > 1:
            F.add('S10', 'Check', a, f'{a} has {n} UAT steps.', 'One step per AC; put variations in the step text.')
    for s in ins:
        if s in stories:
            for a in stories[s]['acs']:
                if a not in seen_ac:
                    F.add('S10', 'Fix', a, f'{a} ({s}) has no UAT step.', 'Add a row (check_slice.py --uat-stub prints them).')
    uat = sections.get('UAT plan', '')
    if uat and not re.search(r'(?im)^\s*[-*]?\s*\**end[- ]to[- ]end pass\**\s*:', uat):
        F.add('S10', 'Fix', 'UAT plan', 'No end-to-end pass line.', 'Add "End-to-end pass: <stories in order> · run by <role>".')

    # S11 · change control after G4
    cc = sections.get('Change control', '')
    if cc:
        low = cc.lower()
        need = [('the CR-nn id', re.search(r'cr-nn|cr-\d{2}', low)), ('the computed critical-path impact', 'critical path' in low or 'critical-path' in low),
                ('that the owner decides', 'owner' in low and 'decid' in low)]
        for what, ok in need:
            if not ok:
                F.add('S11', 'Fix', 'Change control', f'The change-control rule does not name {what}.', f'Add {what}.')
        for r in table(cc)[0]:
            cid = col(r, 'id', 'cr')
            if NONE_CELL.match(cid):
                continue
            if not re.fullmatch(r'CR-\d{2}', cid):
                F.add('S11', 'Fix', 'Change control', f'"{cid}" is not a CR-nn id.', 'Number change requests CR-01, CR-02…')
                continue
            if NONE_CELL.match(col(r, 'impact', 'critical')):
                F.add('S11', 'Fix', cid, f'{cid} has no critical-path impact.', 'Paste the impact run-program computed (days, and which milestone moves).')
            if NONE_CELL.match(col(r, 'decision', 'decided')):
                F.add('S11', 'Fix', cid, f'{cid} has no decision.', 'Write the owner\'s decision and date, or `confirm — <owner>, by <date>`.')

    must = [r for r in reqs if reqs[r]['priority'] == 'Must']
    must_in = [r for r in must if any(r in stories[s]['reqs'] for s in ins if s in stories)]
    in_acs = sum(len(stories[s]['acs']) for s in ins if s in stories)
    stats = {'stories': len(stories), 'in': len([s for s in ins if s in stories]), 'out': len([s for s in outs if s in stories]),
             'must': len(must), 'must_in': len(must_in), 'acs_in': in_acs,
             'uat_covered': len([a for s in ins if s in stories for a in stories[s]['acs'] if a in seen_ac]),
             'cycle': bool(cyc)}
    build = [{'order': order[s], 'st': s, 'title': stories.get(s, {}).get('title', ''), 'depends_on': deps.get(s, []),
              'workstream': (re.search(r'WS-\d{2}', col(next(r for r in rows if col(r, 'st') == s), 'workstream')) or [None])[0]}
             for s in sorted(order, key=order.get)]
    return stats, stories, ins, build, os.path.relpath(prd_p, os.path.dirname(os.path.abspath(path)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('slice')
    ap.add_argument('--json')
    ap.add_argument('--today')
    ap.add_argument('--uat-stub', action='store_true')
    ap.add_argument('--order', action='store_true')
    ap.add_argument('--quiet', action='store_true')
    a = ap.parse_args()
    if not os.path.exists(a.slice):
        print(f'!! {a.slice} not found', file=sys.stderr); sys.exit(2)
    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    raw, head, sections = parse(a.slice)
    F = Findings()
    check_common(a.slice, raw, head, sections, today, F)
    stats, stories, ins, build, prd = check_slice(a.slice, raw, head, sections, F)
    if a.uat_stub:
        print('| Step | AC | What the tester does and sees | Run by |\n|---|---|---|---|')
        n = 0
        built = [b['st'] for b in build]
        for s in built + sorted(x for x in ins if x not in built):     # build order first, so UAT follows the build
            for ac, text in stories.get(s, {}).get('acs', {}).items():
                n += 1
                print(f'| {n} | {ac} | {re.sub(r"[*|]", "", text)} | <runner role> |')
        return
    if a.order:
        print(json.dumps(build, indent=1, ensure_ascii=False))
        return
    counts = {g: sum(1 for f in F.items if f['grade'] == g) for g in ('Fix', 'Check', 'Note')}
    status = 'Needs work' if counts['Fix'] else 'Rules pass'
    out = {'schema': 'check-slice/1', 'slice': a.slice, 'prd': prd, 'checked_on': today.isoformat(), 'status': status,
           'counts': counts, 'coverage': stats, 'build_order': build, 'findings': F.items}
    if a.json:
        tmp = a.json + '.tmp'
        json.dump(out, open(tmp, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        os.replace(tmp, a.json)
    if not a.quiet:
        print(f'{status}: Fix {counts["Fix"]} · Check {counts["Check"]} · stories in {stats["in"]} / out {stats["out"]} of {stats["stories"]}'
              f' · Must in {stats["must_in"]} of {stats["must"]} · UAT {stats["uat_covered"]} of {stats["acs_in"]} ACs'
              f' · cycle {"yes" if stats["cycle"] else "no"} · judgments not run')
        for g in ('Fix', 'Check'):
            for f in F.items:
                if f['grade'] == g:
                    print(f'  {g:5} {f["rule"]} · {f["where"]} — {f["message"]}')
    sys.exit(0 if status == 'Rules pass' else 1)


if __name__ == '__main__':
    main()

#!/usr/bin/env python3
"""The story pack: everything the PRD says about one story, in one file, so that the builder (build-story) and the
reviewer (review-code) work from the same text and neither has to open the PRD.

  story_pack.py docs/<app>/01-prd.md ST-04                 write ST-04.pack.json and ST-04.pack.md
  story_pack.py docs/<app>/01-prd.md ST-04 --out DIR       ... into DIR (default: docs/<app>/packs/)
  story_pack.py docs/<app>/01-prd.md --all [--out DIR]     one pack per story
  story_pack.py docs/<app>/01-prd.md ST-04 --check [--out DIR]
                                                           exit 1 when the pack on disk is missing or no longer
                                                           what the PRD (and the design folder) give; writes nothing

A pack holds: the story, its requirement(s) with their text, every criterion with the full cells of each table row
it cites, the notes that sit with those tables, the limits and worked examples it relies on, the measures it names
and how each is computed, the criteria of other stories it names, the non-functional requirements (they apply to
every story), the open questions it rests on with owner and date and the PRD's rule about them, the values still
waiting for an answer, the terms, the story's wireframe and the ADRs that cite its requirement ("none yet" when
there are none), the PRD's sources, dependencies, flow and non-goals as context, the PRD's version and sha256,
and the test names the trace will look for.

Deterministic: same PRD and design folder in, same bytes out. Standard library only. Runs under `python3 -I`.
Exit code: 0 written or fresh · 1 --check found a pack missing or stale · 2 the PRD can't be read or the story is
not in it.
"""
import argparse, glob, importlib.util, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True
SCHEMA = 'story-pack/1'

# The two tables a pack lists apart from the criteria that cite them, by the names the PRD template gives them.
LIMITS_TABLE = 'Numbers and limits'
EXAMPLES_TABLE = 'Worked examples'
MEASURE_RULES = 'How each is computed'
TEST_RULE = ('A test\'s name starts with the id of the criterion it proves. When the criterion points at a rules '
             'table, write one test per row and put the row id after the criterion id: '
             '`AC-01.2 RF-05 end date before start`. (sdlc/ids.md)')


def shared(name):
    """A sibling module, loaded by path once (so `python3 -I` works and PrdError is one class everywhere)."""
    key = '_shared_' + name
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, os.path.join(HERE, name + '.py'))
        sys.modules[key] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[key])
    return sys.modules[key]


P = shared('prd')


class PackError(Exception):
    pass


# ── design artifacts next to the PRD ─────────────────────────────────────────
def find_design(prd_path, sid, reqs):
    """The story's wireframe and the ADRs that cite the story or one of its requirements, under the PRD's folder.
    Paths are relative to the repo root when there is one, else to the PRD's folder."""
    folder = os.path.dirname(os.path.abspath(prd_path))
    root = P.repo_root(prd_path)

    def rel(p):
        return os.path.relpath(p, root or folder).replace(os.sep, '/')

    frames = os.path.join(folder, 'wireframes')
    doc = os.path.join(folder, '02-wireframes.md')
    head, _ = P.read_head(doc)
    if isinstance(head.get('frames'), str) and head['frames']:
        for base in ([root] if root else []) + [folder, os.path.dirname(folder)]:
            if os.path.isdir(os.path.join(base, head['frames'])):
                frames = os.path.join(base, head['frames'])
                break
    found = sorted(f for f in glob.glob(os.path.join(frames, sid + '-*'))
                   if f.endswith(('.html', '.svg')) and os.path.isfile(f))
    adrs = []
    for f in sorted(glob.glob(os.path.join(folder, 'adr', 'ADR-*.md'))):
        m = re.match(r'^(ADR-\d{3})\b', os.path.basename(f))
        ahead, raw = P.read_head(f)
        if not m or not raw:
            continue
        served = re.search(r'(?ms)^##\s+Requirements served\s*$(.*?)(?=^##\s|\Z)', raw)
        text = served.group(1) if served else raw
        hits = [i for i in [sid] + list(reqs) if re.search(r'\b' + re.escape(i) + r'\b', text)]
        if hits:
            title = re.search(r'(?m)^#\s+(.+?)\s*$', raw)
            adrs.append({'id': m.group(1), 'path': rel(f), 'title': P.plain(title.group(1)) if title else '',
                         'status': ahead.get('status') if isinstance(ahead.get('status'), str) else '',
                         'cites': hits})
    return {'wireframe': rel(found[0]) if found else None, 'wireframes': [rel(f) for f in found],
            'wireframes_doc': rel(doc) if os.path.isfile(doc) else None, 'adrs': adrs,
            'says': {'wireframe': rel(found[0]) if found else 'none yet',
                     'adrs': ', '.join(a['id'] for a in adrs) if adrs else 'none yet'}}


# ── the pack ─────────────────────────────────────────────────────────────────
def explains(prd, name):
    """The text of a section without the rules tables that sit in it (a pack carries those with the criteria)."""
    text = prd['sections'].get(name, '')
    for cap, sub in prd['subsections'].items():
        if sub['section'] == name and cap in prd['tables']:
            head = re.search(r'(?m)^\*\*' + re.escape(cap) + r'\*\*[^\n]*\n', text)
            if head and sub['text'] and sub['text'] in text[head.end():]:
                end = text.index(sub['text'], head.end()) + len(sub['text'])
                text = text[:head.start()] + text[end:]
    return re.sub(r'\n{3,}', '\n\n', text).strip()


def test_names(criterion):
    """What the name of each test for this criterion starts with: one per cited row, or the criterion id alone."""
    rows = [r if isinstance(r, str) else r['id'] for r in criterion['rows']]
    return [f'{criterion["id"]} {r}' for r in rows] or [criterion['id']]


def build_pack(prd, sid, prd_path=None):
    """The pack for one story of a parsed PRD (prd.parse_prd). `prd_path` lets it look for the wireframe and ADRs."""
    if sid not in prd['stories']:
        raise PackError(f'{sid} is not a story in {prd["path"]} (it has {", ".join(prd["stories"])}).')
    story, rows, questions = prd['stories'][sid], prd['rows'], prd['questions']
    ac_index = P.criteria_index(prd)

    def row_out(rid, **extra):
        r = rows[rid]
        out = {'id': rid, 'table': r['table'], 'cells': r['cells']}
        if r['confirm']:
            out['confirm'] = r['confirm']
        out.update(extra)
        return out

    def add(d, key, via):
        d.setdefault(key, [])
        if via not in d[key]:
            d[key].append(via)

    # rows: the ones the criteria cite, then the ones reached through them
    direct, reach, q_via, m_via, refs = {}, {}, {}, {}, {}
    for q in story['depends_on']:
        if q in questions:
            add(q_via, q, 'the story\'s "Depends on" line')
    for c in story['criteria']:
        for r in c['rows']:
            add(direct, r, c['id'])
        for q in c['questions']:
            add(q_via, q, c['id'])
        for m in c['measures']:
            add(m_via, m, c['id'])
        for x in c['refs']:
            add(refs, x, c['id'])
    for r in list(direct):
        ci = rows[r].get('cites', {})
        for r2 in ci.get('rows', []):
            add(reach, r2, r)
        for q in ci.get('questions', []):
            add(q_via, q, r)
        for m in ci.get('measures', []):
            add(m_via, m, r)
        for x in ci.get('criteria', []) + ci.get('stories', []) + ci.get('requirements', []):
            add(refs, x, r)
    cited_tables = list(dict.fromkeys(rows[r]['table'] for r in direct))
    for t in cited_tables:
        notes = prd['tables'][t]['notes']
        for m in re.finditer(r'\b([A-Z]{1,3}-\d{2})\b(?!\.?\d)', notes):
            i = m.group(1)
            if i in rows:
                add(reach, i, f'the notes under "{t}"')
            elif i in prd['measures']:
                add(m_via, i, f'the notes under "{t}"')
    for q in sorted(questions):
        for r in questions[q].get('cites', {}).get('rows', []):
            if r in direct:
                add(q_via, q, f'{q} names {r}')
    for q in list(q_via):
        for r in questions[q].get('cites', {}).get('rows', []):
            add(reach, r, q)
    for r, row in rows.items():                       # a row whose cell is exactly a measure this story names
        for m in m_via:
            if m in row['cells'].values() and row['table'] == EXAMPLES_TABLE:
                add(reach, r, f'a worked example of {m}')
    for r in list(reach):
        for q in rows[r].get('cites', {}).get('questions', []):
            add(q_via, q, r)

    def listed(table):
        ids = [r for r in prd['tables'].get(table, {}).get('rows', []) if r in direct or r in reach]
        return [row_out(r, cited_by=direct.get(r, []), via=reach.get(r, [])) for r in ids]

    criteria = []
    for c in story['criteria']:
        criteria.append({'id': c['id'], 'text': c['text'], 'given': c['given'], 'when': c['when'], 'then': c['then'],
                         'rows': [row_out(r) for r in c['rows']], 'questions': c['questions'],
                         'measures': c['measures'], 'refs': c['refs'], 'tests': test_names(c)})
    referenced = {}
    for x in sorted(refs):
        if x in ac_index and ac_index[x][0] != sid:
            referenced[x] = {'kind': 'criterion', 'story': ac_index[x][0], 'text': ac_index[x][1]['text'],
                             'named_by': refs[x]}
        elif x in prd['stories'] and x != sid:
            referenced[x] = {'kind': 'story', 'title': prd['stories'][x]['title'],
                             'sentence': prd['stories'][x]['sentence'], 'named_by': refs[x]}
        elif x in prd['requirements'] and x not in story['requirements']:
            referenced[x] = {'kind': 'requirement', 'text': prd['requirements'][x]['text'], 'named_by': refs[x]}

    nfr_cited = {r for item in prd['nfr'] for r in item['rows']}
    nfr_rows = [r for r in rows if r in nfr_cited]
    nfr_q = {}
    for item in prd['nfr']:
        for q in item['questions']:
            add(nfr_q, q, item['name'])
    for r in nfr_rows:
        for q in rows[r].get('cites', {}).get('questions', []):
            add(nfr_q, q, r)

    def q_out(q, via):
        return {'id': q, 'text': questions[q]['text'], 'owner': questions[q]['owner'], 'by': questions[q]['by'],
                'by_text': questions[q]['by_text'], 'via': via}

    waits = [{'row': r, 'table': rows[r]['table'], 'what': next(iter(rows[r]['cells'].values()), ''),
              'who': rows[r]['confirm']['who'], 'by': rows[r]['confirm']['by'],
              'cited_by': direct.get(r, []) + reach.get(r, [])}
             for r in rows if (r in direct or r in reach) and rows[r]['confirm']]
    mine = {sid} | set(story['requirements']) | {c['id'] for c in story['criteria']}
    required = [{'starts_with': n, 'criterion': c['id'], 'row': n.split(' ')[1] if ' ' in n else None}
                for c in criteria for n in c['tests']]
    first_row = next((n for c in criteria if c['rows'] for n in c['tests']), None)
    design = find_design(prd_path, sid, story['requirements']) if prd_path else \
        {'wireframe': None, 'wireframes': [], 'wireframes_doc': None, 'adrs': [],
         'says': {'wireframe': 'none yet', 'adrs': 'none yet'}}
    return {
        'schema': SCHEMA,
        'prd': {'path': prd['path'], 'app': prd['app'], 'title': prd['title'], 'version': prd['version'],
                'status': prd['status'], 'sha256': prd['sha256'], 'owner': prd['head'].get('owner', ''),
                'sources': prd['head'].get('sources') if isinstance(prd['head'].get('sources'), list) else []},
        'story': {'id': sid, 'title': story['title'], 'role': story['role'], 'sentence': story['sentence'],
                  'priority': story['priority'], 'depends_on': story['depends_on']},
        'requirements': [{'id': r, 'text': prd['requirements'][r]['text'],
                          'priority': prd['requirements'][r]['priority'],
                          'traces': prd['requirements'][r]['traces']} for r in story['requirements']],
        'criteria': criteria,
        'tables': {t: {'section': prd['tables'][t]['section'], 'prefix': prd['tables'][t]['prefix'],
                       'columns': prd['tables'][t]['columns'], 'notes': prd['tables'][t]['notes'],
                       'rows_cited': [r for r in prd['tables'][t]['rows'] if r in direct]} for t in cited_tables},
        'limits': listed(LIMITS_TABLE),
        'worked_examples': listed(EXAMPLES_TABLE),
        'other_rows': [row_out(r, via=reach[r]) for r in rows
                       if r in reach and r not in direct and rows[r]['table'] not in (LIMITS_TABLE, EXAMPLES_TABLE)],
        'measures': [{'id': m, 'kind': prd['measures'][m]['kind'], 'measure': prd['measures'][m]['measure'],
                      'target': prd['measures'][m]['target'], 'named_by': m_via[m]}
                     for m in sorted(m_via) if m in prd['measures']],
        'measure_rules': P.text_of(prd, MEASURE_RULES) if any(m in prd['measures'] for m in m_via) else '',
        'referenced': referenced,
        'nfr': {'applies_to': 'every story', 'items': [{'name': i['name'], 'text': i['text']} for i in prd['nfr']],
                'rows': [row_out(r) for r in nfr_rows],
                'questions': [q_out(q, nfr_q[q]) for q in sorted(nfr_q)],
                'waits_for': [{'row': r, 'who': rows[r]['confirm']['who'], 'by': rows[r]['confirm']['by']}
                              for r in nfr_rows if rows[r]['confirm']]},
        'open_questions': [q_out(q, q_via[q]) for q in sorted(q_via)],
        'open_question_rule': prd['open_question_rule'],
        'waits_for': waits,
        'terms': prd['terms'],
        'binding': {'sections': prd['binding'], 'text': prd['binding_text']},
        'dependencies': [{'text': d['text'], 'names_this_story': bool(mine & set(d['cites']))}
                         for d in prd['dependencies']],
        'context': {'binds': False, 'non_goals': prd['sections'].get('Non-goals', ''),
                    'how_it_works': explains(prd, 'How it works')},
        'design': design,
        'test_names': {'rule': TEST_RULE, 'prd_says': prd['cite_rule'],
                       'example': f'{first_row} <what it checks>' if first_row else f'{criteria[0]["id"]} <what it checks>',
                       'required': required,
                       'counts': {'criteria': len(criteria), 'rows': sum(len(c['rows']) for c in criteria),
                                  'tests_at_least': len(required)}},
    }


# ── rendering ────────────────────────────────────────────────────────────────
def render_json(pack):
    return json.dumps(pack, indent=1, sort_keys=True, ensure_ascii=False) + '\n'


def _cell(s):
    return str(s).replace('|', '\\|').replace('\n', ' ')


def _table(columns, lines):
    out = ['| ' + ' | '.join(_cell(c) for c in columns) + ' |', '|' + '---|' * len(columns)]
    out += ['| ' + ' | '.join(_cell(c) for c in line) + ' |' for line in lines]
    return out


def _rows_table(pack_rows, extra=None):
    """Rows of one or more tables, grouped by table, each under its own column names."""
    out, by_table = [], {}
    for r in pack_rows:
        by_table.setdefault(r['table'], []).append(r)
    for t, rs in by_table.items():
        cols = list(rs[0]['cells'])
        head = ['Id'] + cols + ([extra[0]] if extra else [])
        body = [[r['id']] + [r['cells'].get(c, '') for c in cols] + ([extra[1](r)] if extra else []) for r in rs]
        out += [f'*{t}*', ''] + _table(head, body) + ['']
    return out


def render_md(pack):
    s, p = pack['story'], pack['prd']
    L = [f'# {s["id"]} — {s["title"]} · story pack', '',
         f'PRD `{p["path"]}` v{p["version"]} ({p["status"]}) · sha256 `{p["sha256"]}`', '',
         'Generated by `.claude/skills/_shared/story_pack.py`. Do not edit: change the PRD and build the pack again. '
         'The builder and the reviewer read this same file.', '']
    if pack['binding']['text']:
        L += [f'**What binds the build:** {pack["binding"]["text"]}', '']
    L += ['## Story', '', s['sentence'], '',
          f'- Role: {s["role"] or "not stated"}', f'- Priority: {s["priority"] or "not stated"}',
          f'- Depends on: {", ".join(s["depends_on"]) or "nothing stated"}', '',
          '## Requirement' + ('s' if len(pack['requirements']) != 1 else ''), '']
    for r in pack['requirements']:
        L += [f'- **{r["id"]}** ({r["priority"]}) {r["text"]}', f'  - Traces to: {r["traces"] or "not stated"}']
    L += ['', f'## Acceptance criteria ({len(pack["criteria"])})', '']
    for c in pack['criteria']:
        L += [f'### {c["id"]}', '']
        if c['given']:
            L += [f'- **Given** {c["given"]}', f'- **When** {c["when"]}', f'- **Then** {c["then"]}', '']
        else:
            L += [c['text'], '']
        if c['rows']:
            L += [f'Rows it cites ({len(c["rows"])}; one test per row):', ''] + _rows_table(c['rows'])
        if c['refs']:
            L += [f'It names: {", ".join(c["refs"])} (their text is under "Named from other stories").', '']
        L += ['Test names start with: ' + ' · '.join(f'`{n}`' for n in c['tests']), '']
    notes = {t: v for t, v in pack['tables'].items() if v['notes']}
    if notes:
        L += ['## Notes that sit with the tables', '']
        for t, v in notes.items():
            L += [f'### {t} ({v["section"]})', '', v['notes'], '']
    L += ['## Limits this story relies on', '']
    if pack['limits']:
        L += _rows_table(pack['limits'], ('Relied on through', lambda r: ', '.join(r['cited_by'] + r['via'])))
    else:
        L += ['None cited.', '']
    L += ['## Worked examples', '']
    if pack['worked_examples']:
        L += _rows_table(pack['worked_examples'], ('Relied on through', lambda r: ', '.join(r['cited_by'] + r['via'])))
    else:
        L += ['None cited.', '']
    if pack['other_rows']:
        L += ['## Other rows reached from the ones above', '']
        L += _rows_table(pack['other_rows'], ('Reached through', lambda r: ', '.join(r['via'])))
    if pack['measures']:
        L += ['## Measures it names', '']
        L += _table(['Id', 'Kind', 'Measure', 'Target', 'Named by'],
                    [[m['id'], m['kind'], m['measure'], m['target'], ', '.join(m['named_by'])] for m in pack['measures']])
        L += ['', f'**{MEASURE_RULES}**', '', pack['measure_rules'] or 'Not stated in the PRD.', '']
    if pack['referenced']:
        L += ['## Named from other stories', '']
        for x, v in pack['referenced'].items():
            if v['kind'] == 'criterion':
                L.append(f'- **{x}** ({v["story"]}; named by {", ".join(v["named_by"])}): {v["text"]}')
            elif v['kind'] == 'story':
                L.append(f'- **{x}** {v["title"]} (named by {", ".join(v["named_by"])}): {v["sentence"]}')
            else:
                L.append(f'- **{x}** (named by {", ".join(v["named_by"])}): {v["text"]}')
        L.append('')
    L += ['## Non-functional requirements (they apply to every story)', '']
    if pack['nfr']['items']:
        for i in pack['nfr']['items']:
            first, *rest = i['text'].split('\n')
            L += [f'- **{i["name"]}:** {first}'] + ['    ' + x for x in rest]
        L.append('')
        if pack['nfr']['rows']:
            L += ['The rows they cite:', ''] + _rows_table(pack['nfr']['rows'])
        if pack['nfr']['questions']:
            L += ['The open questions behind them:', '']
            L += [f'- **{q["id"]}** {q["text"]} Owner: {q["owner"]}. Answer by: {q["by_text"]}. '
                  f'(through {", ".join(q["via"])})' for q in pack['nfr']['questions']] + ['']
    else:
        L += ['None stated in the PRD.', '']
    L += ['## Open questions this story rests on', '']
    if pack['open_question_rule']:
        L += [f'The PRD\'s rule: {pack["open_question_rule"]}', '']
    else:
        L += ['The PRD states no rule about open questions.', '']
    if pack['open_questions']:
        L += _table(['Id', 'Question', 'Owner', 'Answer by', 'Why it is here'],
                    [[q['id'], q['text'], q['owner'], q['by_text'], ', '.join(q['via'])] for q in pack['open_questions']])
        L.append('')
    else:
        L += ['None: the story names no open question, and neither do the rows it cites.', '']
    L += ['## Values still waiting for an answer', '']
    waits = pack['waits_for'] + [dict(w, cited_by=['Non-functional requirements'], what=next(
        (next(iter(r['cells'].values()), '') for r in pack['nfr']['rows'] if r['id'] == w['row']), ''))
        for w in pack['nfr']['waits_for'] if w['row'] not in {x['row'] for x in pack['waits_for']}]
    if waits:
        L += _table(['Row', 'What', 'Who confirms', 'By', 'Used by'],
                    [[w['row'], w['what'], w['who'], w['by'], ', '.join(w['cited_by'])] for w in waits])
        L.append('')
    else:
        L += ['None.', '']
    if pack['terms']:
        L += ['## Terms', ''] + _table(['Term', 'Meaning'], [[k, v] for k, v in pack['terms'].items()]) + ['']
    d = pack['design']
    L += ['## Design', '', f'- Wireframe: {("`" + d["wireframe"] + "`") if d["wireframe"] else "none yet"}']
    if len(d['wireframes']) > 1:
        L.append(f'  - {len(d["wireframes"])} frames carry this story id; a story has one: '
                 + ', '.join(f'`{w}`' for w in d['wireframes']))
    if d['adrs']:
        L += [f'- {a["id"]} {a["title"]} (`{a["path"]}`{", " + a["status"] if a["status"] else ""}; '
              f'cites {", ".join(a["cites"])})' for a in d['adrs']]
    else:
        L.append('- ADRs that cite this story or its requirement: none yet')
    t = pack['test_names']
    if p.get('sources'):
        L += ['', '## Sources the PRD relies on', ''] + [f'- {x}' for x in p['sources']]
    if pack['dependencies']:
        L += ['', '## Dependencies (the PRD\'s whole list; a mark shows the ones that name this story)', '']
        L += [f'- {"▶ " if d["names_this_story"] else ""}{d["text"]}' for d in pack['dependencies']]
    ctx = pack['context']
    if ctx['how_it_works'] or ctx['non_goals']:
        L += ['', '## Context (explains the story; it does not bind the build)', '']
        if ctx['how_it_works']:
            L += ['### How it works', '', ctx['how_it_works'], '']
        if ctx['non_goals']:
            L += ['### Non-goals', '', ctx['non_goals']]
    L += ['', '## Test names', '', t['rule'], '',
          f'This story: {t["counts"]["criteria"]} criteria, {t["counts"]["rows"]} cited row{"" if t["counts"]["rows"] == 1 else "s"}, so at least '
          f'{t["counts"]["tests_at_least"]} tests. The trace (`ac_tests.py`) counts a criterion when a test name '
          f'starts with its id, and a row when a test name carries the criterion id and then the row id.', '']
    L += [f'- `{r["starts_with"]} <what it checks>`' for r in t['required']]
    return '\n'.join(L).rstrip('\n') + '\n'


# ── files ────────────────────────────────────────────────────────────────────
def default_out(prd_path):
    return os.path.join(os.path.dirname(os.path.abspath(prd_path)), 'packs')


def pack_paths(outdir, sid):
    return os.path.join(outdir, f'{sid}.pack.json'), os.path.join(outdir, f'{sid}.pack.md')


def write_pack(prd_path, sid, outdir=None, prd=None):
    """Build and write one pack. Returns (json path, md path, pack). Raises PrdError or PackError."""
    prd = prd or P.parse_prd(prd_path)
    pack = build_pack(prd, sid, prd_path)
    outdir = outdir or default_out(prd_path)
    os.makedirs(outdir, exist_ok=True)
    jp, mp = pack_paths(outdir, sid)
    for path, text in ((jp, render_json(pack)), (mp, render_md(pack))):
        with open(path + '.tmp', 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(path + '.tmp', path)
    return jp, mp, pack


def load_pack(path):
    """A pack from disk; PackError when it is not one."""
    try:
        pack = json.load(open(path, encoding='utf-8'))
    except (OSError, ValueError) as e:
        raise PackError(f'{path} can\'t be read as a pack ({e}).')
    if not isinstance(pack, dict) or pack.get('schema') != SCHEMA or 'story' not in pack or 'prd' not in pack:
        raise PackError(f'{path} is not a story pack (schema "{SCHEMA}").')
    return pack


def check_pack(pack_path, prd_path, prd=None):
    """(ok, reasons). ok only when the pack on disk is exactly what the PRD and the design folder give now."""
    if not os.path.exists(pack_path):
        return False, [f'{pack_path} is missing.']
    try:
        old = load_pack(pack_path)
    except PackError as e:
        return False, [str(e)]
    prd = prd or P.parse_prd(prd_path)
    sid = old['story'].get('id')
    try:
        new = build_pack(prd, sid, prd_path)
    except PackError as e:
        return False, [str(e)]
    reasons = []
    if old['prd'].get('sha256') != new['prd']['sha256']:
        reasons.append(f'the PRD changed: the pack was built from v{old["prd"].get("version")} sha256 '
                       f'{str(old["prd"].get("sha256"))[:12]}…, the PRD is now v{new["prd"]["version"]} sha256 '
                       f'{new["prd"]["sha256"][:12]}….')
    diff = sorted(k for k in set(old) | set(new) if k != 'prd' and old.get(k) != new.get(k))
    if diff:
        reasons.append(f'these parts of the pack differ from what the PRD and the design folder give now: '
                       f'{", ".join(diff)}.')
    elif reasons:
        reasons.append('nothing this story uses changed, but the pack must carry the current sha256.')
    if not reasons and open(pack_path, encoding='utf-8').read() != render_json(new):
        reasons.append('the JSON was edited by hand or written by an older tool.')
    md = pack_path[:-len('.json')] + '.md' if pack_path.endswith('.json') else None
    if not reasons and md and os.path.exists(md) and open(md, encoding='utf-8').read() != render_md(new):
        reasons.append(f'{md} differs from the JSON pack: it was edited by hand.')
    return not reasons, reasons


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('prd')
    ap.add_argument('story', nargs='?')
    ap.add_argument('--out')
    ap.add_argument('--all', action='store_true')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args(argv)
    if bool(a.story) == bool(a.all):
        print('!! name one story (ST-nn) or pass --all', file=sys.stderr)
        return 2
    try:
        prd = P.parse_prd(a.prd)
    except P.PrdError as e:
        print(f'!! {e}', file=sys.stderr)
        return 2
    if a.story and a.story not in prd['stories']:
        print(f'!! {a.story} is not a story in {a.prd} (it has {", ".join(prd["stories"])}).', file=sys.stderr)
        return 2
    if prd['status'] != 'approved':
        print(f'note: the PRD\'s status is "{prd["status"]}", not approved.', file=sys.stderr)
    outdir = a.out or default_out(a.prd)
    stale = 0
    for sid in ([a.story] if a.story else list(prd['stories'])):
        jp, mp = pack_paths(outdir, sid)
        if a.check:
            ok, reasons = check_pack(jp, a.prd, prd)
            stale += 0 if ok else 1
            if ok:
                print(f'{sid}: fresh · PRD v{prd["version"]} sha256 {prd["sha256"][:12]}…')
            else:
                print(f'!! {sid}: stale · ' + ' '.join(reasons) + f' Run story_pack.py {a.prd} {sid}'
                      + (f' --out {a.out}' if a.out else ''), file=sys.stderr)
            continue
        jp, mp, pack = write_pack(a.prd, sid, outdir, prd)
        c = pack['test_names']['counts']
        print(f'→ {jp} + .md · {sid} · {c["criteria"]} criteria · {c["rows"]} cited rows · '
              f'{len(pack["open_questions"])} open questions · wireframe {pack["design"]["says"]["wireframe"]} · '
              f'ADRs {pack["design"]["says"]["adrs"]} · PRD v{prd["version"]} sha256 {prd["sha256"][:12]}…')
    return 1 if stale else 0


if __name__ == '__main__':
    sys.exit(main())

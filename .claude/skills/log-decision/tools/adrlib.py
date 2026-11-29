#!/usr/bin/env python3
"""Shared reading helpers for the log-decision tools. Stdlib only, no side effects on import beyond loading
review-doc's check_doc.py by path, so the header parser and the common rules (C01-C05) are exactly the ones the
checker uses. Loaded by path (importlib), so the tools also run under `python3 -I`."""
import glob, importlib.util, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True     # loading modules by path must not leave __pycache__ in any skill folder
CHECK_DOC = os.path.normpath(os.path.join(HERE, '..', '..', 'review-doc', 'tools', 'check_doc.py'))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


cd = load('check_doc', CHECK_DOC)

# ── the contract (mirrored in reference/review_rules.md; change both together) ──────────────────────────────────
KINDS = ('decision', 'tool-choice', 'architecture')
STATUSES = ('draft', 'in-review', 'approved', 'superseded')
DOORS = ('one-way', 'two-way')
REQUIRED = ['Context', 'Options', 'Decision', 'Door and cost to reverse', 'Consequences', 'Requirements served']
KIND_SECTION = {'tool-choice': 'Why this tool', 'architecture': 'Infra readiness'}
WHY_ROWS = ['Job', 'Needs', 'Runner-up', 'Lock-in and exit', 'Cost']
READINESS = {
    'CloudOps': ['hosting', 'region', 'cost-caps', 'keep-alive'],
    'DevOps': ['ci', 'tests', 'preview-deploys', 'release-freeze'],
    'SecOps': ['row-level-security', 'secrets', 'abuse-caps', 'threat-model', 'dependency-scan'],
}
READY_STATUS = ('done', 'planned', 'n/a')
READY_COLS = ['Area', 'Item', 'Plan', 'Status', 'Evidence', 'Owner', 'By']
FILE_RX = re.compile(r'^ADR-(\d{3})-[a-z0-9]+(?:-[a-z0-9]+)*\.md$')
ID_RX = re.compile(r'^ADR-\d{3}$')
DATE_RX = re.compile(r'^\d{4}-\d{2}-\d{2}$')
SIZE_RX = re.compile(r'\d+(?:\.\d+)?\s*(?:-\s*\d+\s*)?(?:person-)?(?:hours?|days?|weeks?|months?|sprints?)\b|\$\s?\d', re.I)
NONE_CELL = ('', '—', '–', '-', 'none', 'n/a')


def strip_md(s):
    """Drop bold/italic stars and code ticks (never underscores: paths use them)."""
    return re.sub(r'[*`]', '', s or '').strip()


def tables(text):
    """Every markdown table in text as (header, rows); cells stripped, separator rows dropped."""
    out, cur = [], []
    for line in (text or '').splitlines() + ['']:
        s = line.strip()
        if s.startswith('|'):
            if re.match(r'^\|[\s:\-|]+\|$', s):
                continue
            cur.append([c.strip() for c in s.strip('|').split('|')])
        elif cur:
            out.append((cur[0], cur[1:]))
            cur = []
    return out


def first_table(text):
    t = tables(text)
    return t[0] if t else ([], [])


def is_adr_file(path):
    return re.match(r'^ADR-\d', os.path.basename(path)) is not None and path.endswith('.md')


def adr_files(folder):
    return sorted(p for p in glob.glob(os.path.join(folder, 'ADR-*.md')) if os.path.isfile(p))


def read(path):
    raw, head, body, sections, order = cd.parse(path)
    return {'path': path, 'raw': raw, 'head': head, 'body': body, 'sections': sections, 'order': order,
            'legacy': not raw.startswith('---\n')}


def door(sections):
    m = re.search(r'Door:\s*(\S+)', strip_md(sections.get('Door and cost to reverse', '')))
    return m.group(1).rstrip('.,;').lower() if m else ''


def cost(sections):
    """The `Cost to reverse:` bullet, joined with its wrapped continuation lines."""
    lines = strip_md(sections.get('Door and cost to reverse', '')).splitlines()
    for i, line in enumerate(lines):
        m = re.match(r'^\s*[-*]?\s*Cost to reverse:\s*(.*)$', line)
        if m:
            parts = [m.group(1).strip()]
            for nxt in lines[i + 1:]:
                if not nxt.strip() or re.match(r'^\s*[-*]\s', nxt) or not nxt.startswith((' ', '\t')):
                    break
                parts.append(nxt.strip())
            return ' '.join(p for p in parts if p)
    return ''


def serves(sections):
    txt = sections.get('Requirements served', '')
    ids = list(dict.fromkeys(re.findall(r'\bREQ-\d{2}\b', txt)))
    lifecycle = re.search(r'^\s*[-*]?\s*Lifecycle:\s*\S', strip_md(txt), re.M) is not None
    return ids, lifecycle


def readiness(sections):
    """Rows of the Infra readiness table as dicts keyed by READY_COLS (missing cells are '')."""
    head, rows = first_table(sections.get('Infra readiness', ''))
    out = []
    for r in rows:
        r = [strip_md(c) for c in r] + [''] * len(READY_COLS)
        out.append(dict(zip(READY_COLS, r[:len(READY_COLS)])))
    return head, out


def evidence_path(cell):
    """The repo-relative path in an Evidence cell, without a #anchor; '' when there is none."""
    s = strip_md(cell)
    m = re.search(r'\]\(([^)]+)\)', s)          # a markdown link
    if m:
        s = m.group(1)
    s = s.split('#')[0].strip()
    return '' if s.lower() in NONE_CELL else s


def repo_root(path):
    return cd.repo_root(path)


def legacy_fields(raw):
    """Best-effort read of an ADR written before the template (bulleted Status / Door lines, no header)."""
    t = re.search(r'^#\s+(ADR-\d{3})\s+[—–-]\s+(.+)$', raw, re.M)
    s = re.search(r'\*\*Status:\*\*\s*([^,\n.]+)', raw)
    d = re.search(r'\*\*Door:\*\*\s*(one-way|two-way)', raw, re.I)
    return {'id': t.group(1) if t else '', 'title': t.group(2).strip() if t else '',
            'status': s.group(1).strip().lower() if s else 'not recorded', 'door': d.group(1).lower() if d else 'not recorded'}

#!/usr/bin/env python3
"""run-program checker for program/plan.yaml. Deterministic: same plan and date in, same findings out.

  check_plan.py [program/plan.yaml]                    rule checks PR01–PR23, printed
  check_plan.py PLAN --json out.json                   + write the findings as JSON (schema run-program/plan-check/1)
  check_plan.py PLAN --stub                            print the judgment criteria (J1…) for the model to answer
  check_plan.py PLAN --judgments j.json [--rollout R]  + merge judgments; every verdict, a pass included, needs a
                                                         quote found word for word in the plan (or the rollout doc;
                                                         case and line breaks aside), 12+ characters and 2+ words:
                                                         review-doc's rule, so one judgment file passes both
  check_plan.py PLAN --today YYYY-MM-DD                pin the date (tests)
  check_plan.py PLAN --repo DIR | --no-records         where docs/<app>/gates/ lives (default: the repo root) |
                                                         read the plan only

Grades: Fix = the gate sends it back · Check = worth a look · Note = for information.
A malformed plan never crashes this tool: a wrong shape is a PR22 Fix. The gate records under docs/<app>/gates/ are
read only for their dates (PR20: nothing is done, resolved, decided or passed after today).
Exit code: 0 no Fix, 1 any Fix (or a rejected / missing judgment), 2 the plan or judgments could not be read.

Run with PyYAML: uv run --with pyyaml python3 .claude/skills/run-program/tools/check_plan.py
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import program_lib as P  # noqa: E402

RULES_MD = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'reference', 'review_rules.md')


def criteria():
    text = open(RULES_MD, encoding='utf-8').read()
    return [(m.group(1), m.group(2).strip()) for m in re.finditer(r'^###\s+(J\d+)\s+·\s+(.+)$', text, re.M)]


# The quote rule is review-doc's, word for word (2026-11-30, corrections: "the same reviewer JSON was accepted by one
# and 7 of 10 rejected by the other"): every verdict carries a quote, a pass included; it is matched with case, line
# breaks and curly quotes aside; and it is at least 12 characters and 2 words, so it points at one place. A judgment
# file one checker accepts, the other accepts too.
MIN_QUOTE_CHARS = 12
MIN_QUOTE_WORDS = 2


def norm(s):
    """Same as review-doc's check_doc.norm: case, runs of white space and curly quotes do not count."""
    return re.sub(r'\s+', ' ', s.replace('\u2019', "'").replace('\u201c', '"').replace('\u201d', '"')).strip().lower()


def merge(judgments, texts):
    """Keep a judgment only if its criterion is known, answered once, its verdict is valid and its quote is real."""
    known = dict(criteria())
    kept, rejected, answered = [], [], set()
    corpus = norm('\n'.join(texts))
    if not isinstance(judgments, list):
        return [], [{'id': None, 'reason': 'the judgments file must be a JSON list'}], list(known)
    for j in judgments:
        if not isinstance(j, dict):
            rejected.append({'id': None, 'reason': 'a judgment must be a JSON object'})
            continue
        cid, verdict = j.get('id'), j.get('verdict')
        q = j.get('quote').strip() if isinstance(j.get('quote'), str) else ''
        nq = norm(q)
        why = None
        if not isinstance(cid, str) or cid not in known:
            why = f'unknown criterion {cid!r}'
        elif cid in answered:
            why = f'{cid} is answered twice; one verdict per criterion'
        elif verdict not in ('pass', 'check', 'fix'):
            why = f'verdict {verdict!r} is not pass, check or fix'
        elif not q:
            why = 'every verdict needs a quote, a pass included: the passage it rests on'
        elif len(nq) < MIN_QUOTE_CHARS or len(nq.split()) < MIN_QUOTE_WORDS:
            why = (f'quote is too short to point at one place (at least {MIN_QUOTE_CHARS} characters and '
                   f'{MIN_QUOTE_WORDS} words)')
        elif nq not in corpus:
            why = 'quote not found word for word in the plan or rollout'
        elif verdict != 'pass' and not (j.get('finding') and j.get('suggested')):
            why = 'a check or fix needs `finding` and `suggested`'
        if why:
            rejected.append({'id': cid if isinstance(cid, str) else None, 'reason': why})
        else:
            kept.append(j)
            answered.add(cid)
    missing = [c for c in known if c not in answered]
    return kept, rejected, missing


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('plan', nargs='?')
    ap.add_argument('--today')
    ap.add_argument('--json', dest='json_out')
    ap.add_argument('--stub', action='store_true')
    ap.add_argument('--judgments')
    ap.add_argument('--rollout', help='docs/<app>/05-rollout.md, whose text judgments may also quote')
    ap.add_argument('--quiet', action='store_true')
    ap.add_argument('--repo', help='root that holds docs/<app>/gates/ (default: the repo root)')
    ap.add_argument('--no-records', action='store_true', help='read the plan only (no gate records)')
    a = ap.parse_args(argv)
    path = a.plan or os.path.join(P.find_repo(), 'program', 'plan.yaml')
    if a.stub:
        print(json.dumps([{'id': c, 'title': t, 'verdict': '', 'quote': '', 'finding': '', 'suggested': ''}
                          for c, t in criteria()], indent=1, ensure_ascii=False))
        return 0
    try:
        plan, text = P.load(path)
        today = P.resolve_today(a.today, plan)
    except Exception as e:  # noqa: BLE001
        print(f'Cannot read {path}: {e}', file=sys.stderr)
        return 2
    gates = None
    if not a.no_records:
        clean = P.sanitize(plan)[0]
        app = str(clean.get('app') or clean.get('product') or '')
        gates = P.read_gates(os.path.join(os.path.abspath(a.repo or P.find_repo()), 'docs', app), today) if app else {}
    F = P.check(plan, today, gates)
    report = {'schema': 'run-program/plan-check/1', 'plan': path, 'today': today.isoformat(),
              'counts': F.counts(), 'findings': F.items, 'slips': P.slips(plan),
              'gates_read': None if gates is None else sorted(gates)}
    code = 1 if report['counts']['Fix'] else 0
    report['status'] = 'Needs work' if code else 'Rules pass'
    if a.judgments:
        try:
            js = json.load(open(a.judgments, encoding='utf-8'))
        except Exception as e:  # noqa: BLE001
            print(f'Cannot read judgments {a.judgments}: {e}', file=sys.stderr)
            return 2
        try:
            texts = [text] + ([open(a.rollout, encoding='utf-8').read()] if a.rollout else [])
        except OSError as e:
            print(f'Cannot read rollout {a.rollout}: {e}', file=sys.stderr)
            return 2
        kept, rejected, missing = merge(js, texts)
        report['judgments'] = {'kept': kept, 'rejected': rejected, 'missing': missing}
        judged_fix = sum(1 for j in kept if j['verdict'] == 'fix')
        ready = not report['counts']['Fix'] and not judged_fix and not rejected and not missing
        report['status'] = 'Ready' if ready else 'Needs work'
        code = 0 if ready else 1
    if a.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(a.json_out)), exist_ok=True)
        with open(a.json_out, 'w', encoding='utf-8') as f:
            json.dump(report, f, indent=1, ensure_ascii=False)
    if not a.quiet:
        c = report['counts']
        print(f'{os.path.relpath(path)} · today {today} · {report["status"]} · Fix {c["Fix"]} · Check {c["Check"]} · Note {c["Note"]}')
        for g in ('Fix', 'Check', 'Note'):
            for f in (x for x in F.items if x['grade'] == g):
                print(f'  {g:5} {f["rule"]}  {f["where"]:8} {f["message"]}')
        if 'judgments' in report:
            jr = report['judgments']
            print(f'  judgments: {len(jr["kept"])} kept · {len(jr["rejected"])} rejected · missing {", ".join(jr["missing"]) or "none"}')
            for r in jr['rejected']:
                print(f'    rejected {r["id"]}: {r["reason"]}')
    return code


if __name__ == '__main__':
    sys.exit(main())

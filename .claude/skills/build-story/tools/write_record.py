#!/usr/bin/env python3
"""Writes a story's build record from what the builder printed. The model prints, this script writes: it computes
what can be computed (head, the commits, the PRD's sha256) and refuses a record that does not validate.

  write_record.py SPEC.json [--repo DIR] [--head REF] [--main BRANCH]   (SPEC may be - for stdin)

SPEC holds: story, app, pack, functions, screens, reports, author {agent, session}, measured {minutes, tokens},
not_done, and deferred [{ac, closes_with}] when the slice defers a criterion. Keys that start with "_" are ignored;
any other key is refused. The script computes base (always `git merge-base <main> HEAD`), head, commits, tests and
migrations (the test files and supabase/migrations/*.sql the story's commits add or change, alive at head),
prd_sha256, schema and status ("ready for review"). A spec may repeat one of them only with exactly the same value; a
different one is refused: those fields are read from git and the pack, never typed.
Every file the record lists must be committed at head; the ADR or prototype screen a screen cites must exist at the
story's base.

Writes docs/<app>/build/ST-nn.build.json (schema build-story/1, sorted keys, no timestamp) and .build.md (from
assets/build_record_template.md). Writes nothing on refusal.
Exit code: 0 written · 1 refused (each problem listed) · 2 the spec, the pack or git can't be read.
Standard library only. Runs under `python3 -I`.
"""
import sys
sys.dont_write_bytecode = True       # before any other import: no __pycache__ in the skills folder
import argparse, importlib.util, json, os, shutil, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
_s = importlib.util.spec_from_file_location('check_story', os.path.join(HERE, 'check_story.py'))
C = importlib.util.module_from_spec(_s)
_s.loader.exec_module(C)
TEMPLATE = os.path.join(HERE, '..', 'assets', 'build_record_template.md')


def bullets(items, fmt=lambda x: f'`{x}`', empty='None.'):
    return '\n'.join(f'- {fmt(x)}' for x in items) if items else empty


def render_md(rec, pack, json_name):
    sc = rec['screens']
    screens = '\n'.join(
        ['| Screen | Prototype screen | ADR | Screenshot (360) |', '|---|---|---|---|'] +
        [f'| {s["screen"]} | {("`" + s["prototype"] + "`") if s.get("prototype") else "—"} | {s.get("adr") or "—"} | '
         f'`{s["screenshot"]}` |' for s in sc]) if sc else 'None: this story adds no screen.'
    tokens = rec['measured'].get('tokens')
    values = {
        'story': rec['story'], 'title': pack['story'].get('title', ''), 'app': rec['app'], 'status': rec['status'],
        'status_line': f'**{rec["status"]}.** Not done: a fresh review-code run decides whether it merges.',
        'prd_version': str(pack['prd'].get('version')), 'prd_sha12': rec['prd_sha256'][:12], 'pack': rec['pack'],
        'base12': rec['base'][:12], 'head12': rec['head'][:12], 'n_commits': str(len(rec['commits'])),
        'author_agent': rec['author']['agent'], 'author_session': rec['author']['session'],
        'minutes': str(rec['measured']['minutes']), 'tokens': 'not known' if tokens is None else f'{tokens:,}',
        'commits': bullets(rec['commits'], lambda c: f'`{c["sha"][:12]}` {c["subject"]}'),
        'tests': bullets(rec['tests']), 'functions': bullets(rec['functions'], empty='None: this story adds no write.'),
        'migrations': bullets(rec['migrations']), 'screens': screens, 'reports': bullets(rec['reports']),
        'not_done': bullets(rec['not_done'], lambda x: x), 'json_name': json_name,
        'deferred': bullets(rec.get('deferred') or [], lambda d: f'{d["ac"]}: its test is written here and passes when '
                            f'{d["closes_with"]} merges', empty='None.'),
    }
    text = open(TEMPLATE, encoding='utf-8').read()
    for k, v in values.items():
        text = text.replace('{{' + k + '}}', v)
    return text


def build(spec, repo, head='HEAD', main='main'):
    """(record, pack, problems). Raises C.CheckError when an input can't be read."""
    if not isinstance(spec, dict):
        raise C.CheckError('the spec is not a JSON object.')
    spec = {k: v for k, v in spec.items() if not k.startswith('_')}
    st, app = spec.get('story'), spec.get('app')
    if not isinstance(st, str) or not C.STORY_RX.match(st) or not isinstance(app, str) or not app:
        raise C.CheckError('the spec needs "story" (ST-nn) and "app".')
    head_sha = C.resolve(repo, head)
    if not head_sha:
        raise C.CheckError(f'{head} is not a commit in {repo}.')
    base_sha = C.compute_base(repo, head_sha, main)
    problems = []
    unknown = sorted(set(spec) - C.SPEC_KEYS - C.COMPUTED_KEYS)
    if unknown:
        problems.append(f'unknown keys {", ".join(unknown)}: the spec holds only {", ".join(sorted(C.SPEC_KEYS))}.')
    tmp = tempfile.mkdtemp(prefix='write-record-')
    try:
        H = C.read_tree(repo, head_sha, os.path.join(tmp, 'head'))
        B = C.read_tree(repo, base_sha, os.path.join(tmp, 'base'))
        pack_path = os.path.join(H, 'docs', app, 'packs', f'{st}.pack.json')
        try:
            pack = C.SP.load_pack(pack_path)
        except C.SP.PackError as e:
            raise C.CheckError(f'{e} (the pack must be committed at head)')
        tests, migrations = C.story_files(repo, base_sha, head_sha, H)
        computed = {'schema': C.SCHEMA_RECORD, 'base': base_sha, 'head': head_sha, 'tests': tests, 'migrations': migrations,
                    'prd_sha256': pack['prd'].get('sha256'), 'status': C.STATUS_RECORD,
                    'commits': [{'sha': c['sha'], 'subject': c['subject']} for c in C.commits_in(repo, base_sha, head_sha)]}
        for k, v in computed.items():
            given = spec.get(k)
            if k == 'base' and given is not None and C.resolve(repo, str(given)) == base_sha:
                continue
            if k in ('tests', 'migrations') and k in spec and given != v:
                problems.append(f'"{k}" in the spec ({json.dumps(given)[:80]}) is not what git gives ({json.dumps(v)[:80]}): '
                                f'the {k} the story\'s commits add or change are computed; leave "{k}" out.')
            elif k == 'status' and k in spec and given != v:
                problems.append(f'"status" is {given!r}: a builder writes only "{C.STATUS_RECORD}". Review-code and the '
                                f'owner decide whether a story is done.')
            elif k in spec and given != v:
                problems.append(f'"{k}" in the spec ({json.dumps(given)[:60]}) is not what git and the pack give: '
                                f'leave it out and the script fills it in.')
        rec = dict({k: v for k, v in spec.items() if k in C.SPEC_KEYS}, **computed)
        rec.setdefault('deferred', [])
        problems += [p for p in C.validate_record(rec, repo, app, st, pack, base_sha, H, B) if p not in problems]
        return rec, pack, problems
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('spec')
    ap.add_argument('--repo')
    ap.add_argument('--head', default='HEAD')
    ap.add_argument('--main', default='main')
    a = ap.parse_args(argv)
    try:
        spec = json.load(sys.stdin if a.spec == '-' else open(a.spec, encoding='utf-8'))
    except (OSError, ValueError) as e:
        print(f'!! the spec can\'t be read ({e})', file=sys.stderr)
        return 2
    repo = os.path.abspath(a.repo or (C.git(os.getcwd(), 'rev-parse', '--show-toplevel', ok_fail=True) or '.').strip())
    try:
        rec, pack, problems = build(spec, repo, a.head, a.main)
    except C.CheckError as e:
        print(f'!! {e}', file=sys.stderr)
        return 2
    if problems:
        print(f'Refused: the record for {rec["story"]} has {len(problems)} problem(s). Nothing was written.')
        for p in problems:
            print(f'  - {p}')
        return 1
    jrel, mrel = C.record_paths(rec['app'], rec['story'])
    os.makedirs(os.path.join(repo, os.path.dirname(jrel)), exist_ok=True)
    for rel, text in ((jrel, json.dumps(rec, indent=1, sort_keys=True, ensure_ascii=False) + '\n'),
                      (mrel, render_md(rec, pack, os.path.basename(jrel)))):
        p = os.path.join(repo, rel)
        with open(p + '.tmp', 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(p + '.tmp', p)
    print(f'→ {jrel} + .md · {rec["story"]} · {len(rec["commits"])} commits · status "{rec["status"]}". '
          f'Next: commit the record ("{rec["story"]}: build record"), then hand the story to review-code in a fresh '
          f'context.')
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""Writes the PRD as JSON next to the Markdown, so that a script in any language reads the same counts and ids as
the Python tools. The Markdown stays the source: nobody edits the JSON, and a stale JSON fails the check.

  prd_json.py docs/<app>/01-prd.md            write docs/<app>/01-prd.json (the model prints, this script writes)
  prd_json.py docs/<app>/01-prd.md --check    exit 1 when the JSON is missing, stale or edited by hand; writes nothing
  prd_json.py docs/<app>/01-prd.md --out X    write to X instead (tests, scratch copies)
  prd_json.py docs/<app>/01-prd.md --stdout   print it, write nothing

The JSON is exactly what prd.parse_prd() returns: sorted keys, no timestamp, the PRD's `version` and the `sha256` of
the Markdown file. Same Markdown in, same bytes out.
Exit code: 0 written or fresh · 1 --check found it missing or stale · 2 the PRD can't be read (every problem listed).
"""
import argparse, importlib.util, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.dont_write_bytecode = True     # loading modules by path must not leave __pycache__ in the skills folder


def shared(name):
    """A sibling module, loaded by path once (so `python3 -I` works and PrdError is one class everywhere)."""
    key = '_shared_' + name
    if key not in sys.modules:
        spec = importlib.util.spec_from_file_location(key, os.path.join(HERE, name + '.py'))
        sys.modules[key] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[key])
    return sys.modules[key]


P = shared('prd')


def json_path(prd_path):
    return os.path.splitext(prd_path)[0] + '.json'


def render(prd):
    """The exact text of the JSON file for a parsed PRD."""
    return json.dumps(prd, indent=1, sort_keys=True, ensure_ascii=False) + '\n'


def write(prd_path, out=None):
    """Parse the PRD and write its JSON. Returns (path written, parsed PRD). Raises PrdError."""
    prd = P.parse_prd(prd_path)
    out = out or json_path(prd_path)
    tmp = out + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        f.write(render(prd))
    os.replace(tmp, out)
    return out, prd


def check(prd_path, out=None):
    """(ok, reason). ok is True only when the JSON on disk is byte for byte what the Markdown gives now."""
    prd = P.parse_prd(prd_path)
    out = out or json_path(prd_path)
    if not os.path.exists(out):
        return False, f'{out} is missing. Run prd_json.py {prd_path}'
    try:
        on_disk = open(out, encoding='utf-8').read()
        old = json.loads(on_disk)
    except (OSError, ValueError) as e:
        return False, f'{out} can\'t be read as JSON ({e}). Run prd_json.py {prd_path}'
    if not isinstance(old, dict) or old.get('sha256') != prd['sha256']:
        was = old.get('sha256', '')[:12] if isinstance(old, dict) else ''
        return False, (f'{out} is stale: it was written from a Markdown with sha256 {was or "?"}…, and the Markdown '
                       f'is now {prd["sha256"][:12]}… (v{prd["version"]}). Run prd_json.py {prd_path}')
    if on_disk != render(prd):
        return False, (f'{out} has the right sha256 but differs from what the Markdown gives: it was edited by hand '
                       f'or written by an older tool. Run prd_json.py {prd_path}')
    return True, f'{out} is fresh: v{prd["version"]}, sha256 {prd["sha256"][:12]}…'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('prd')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--out')
    ap.add_argument('--stdout', action='store_true')
    a = ap.parse_args(argv)
    try:
        if a.check:
            ok, reason = check(a.prd, a.out)
            print(reason if ok else f'!! {reason}', file=sys.stdout if ok else sys.stderr)
            return 0 if ok else 1
        if a.stdout:
            sys.stdout.write(render(P.parse_prd(a.prd)))
            return 0
        out, prd = write(a.prd, a.out)
    except P.PrdError as e:
        print(f'!! {e}', file=sys.stderr)
        return 2
    print(f'→ {out} · {P.summary(prd)} · sha256 {prd["sha256"][:12]}…')
    return 0


if __name__ == '__main__':
    sys.exit(main())

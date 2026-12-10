# -*- coding: utf-8 -*-
"""Give a hand-parsed script its `--help` answer, without rewriting its logic.

`cli_help.answer_if_help` is the four lines that keep `--help` from doing the job
(`naming_regression.check_cli_help_hygiene` is red for a write-capable script that lacks
them). Adding it by hand to eleven tools is where a typo gets in, so this does the edit:
it finds the first `def main(` line and inserts the call as its first statement, or, for
the two legacy scripts that work at import time, immediately after their `APPLY =` flag
line. It also adds the import next to the file's other local imports.

Idempotent: a file that already mentions `answer_if_help` is reported as `already`.
Dry-run by default; `--apply` writes, prints the list it touched and leaves a manifest,
because "which tools changed their interface today" has to be answerable afterwards.

    python 工作_si_main/add_help_guard.py                    # what is missing
    python 工作_si_main/add_help_guard.py --apply            # patch them
    python 工作_si_main/add_help_guard.py --files a.py b.py  # only these
"""
import argparse
import datetime
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HERE = os.path.join(ROOT, '工作_si_main')
DATA = os.path.join(ROOT, '数据文件')

CALL = "    cli_help.answer_if_help(__doc__)"
TOP_CALL = "cli_help.answer_if_help(__doc__)"
# a script that touches bytes or the network: `--help` on one of these is a job, not a question
WRITE_RE = re.compile(r"open\([^)\n]*['\"][wa]b?['\"]|json\.dump\(|shutil\.(copy|move)|"
                      r"os\.(replace|remove|rename)|\.unlink\(|to_csv\(|requests\.|"
                      r"urlopen\(|urllib\.request")
MAIN_RE = re.compile(r'^def main\(.*$', re.M)
APPLY_RE = re.compile(r"^APPLY = .*$", re.M)
ENTRY_RE = re.compile(r"^if __name__ == ['\"]__main__['\"]:$", re.M)
IMPORT_ANCHOR_RE = re.compile(r'^(from \S+ import .*$|import \w+$)', re.M)
# the same three spellings of "this script already answers --help" that the K check takes
HELP_RE = re.compile(r"answer_if_help|['\"]--help['\"][^\n]*\bin sys\.argv\b|"
                     r"sys\.argv[^\n]*['\"]--help['\"]")


def patched(src):
    """The file text with the import and the call added, or None when unneeded."""
    if HELP_RE.search(src):
        return None, 'already answers --help'
    m = MAIN_RE.search(src)
    e = ENTRY_RE.search(src)
    if m and not (e and e.start() < m.start() and 'sys.argv' not in src):
        # insert the call as the first statement inside main(), after its docstring
        body = src[m.end() + 1:]
        offset = m.end() + 1
        doc = re.match(r'\s*("""|\'\'\')', body)
        if doc:
            quote = doc.group(1)
            end = body.find(quote, doc.end())
            if end != -1:
                nl = body.find('\n', end + len(quote))
                offset += nl + 1
        new = (src[:offset] + CALL + '\n' + src[offset:])
    elif e:
        # argv-blind entrypoint: answer before the block calls main()
        new = (src[:e.end()] + '\n' + CALL + src[e.end():])
    else:
        a = APPLY_RE.search(src)
        if not a:
            return None, 'no main(), no __main__ block and no APPLY flag - needs a human'
        new = src[:a.end()] + '\n' + TOP_CALL + src[a.end():]
    if re.search(r'^import cli_help\b', new, re.M):
        return new, 'call added'
    anchor = None
    for mm in IMPORT_ANCHOR_RE.finditer(new):
        anchor = mm
    if anchor is None:
        return None, 'no import anchor to hang `import cli_help` on'
    new = new[:anchor.end()] + '\nimport cli_help  # noqa: E402  (--help answers, never jobs)' \
        + new[anchor.end():]
    return new, 'call and import added'


def needs_guard(src):
    """Two classes reach here: a script that hand-parses argv, and one that ignores
    argv entirely (`python x.py --help` and `python x.py` are then the same command).

    The second class is what `fetch_epmc_si.py --help` was: no argparse, no `sys.argv`,
    so the probe ran the download. Only the ones that can put bytes on disk or make a
    request are worth guarding, so the check does not chase a printer.
    """
    if 'import argparse' in src:
        return False
    if 'sys.argv' in src:
        return True
    return bool(WRITE_RE.search(src)) and ENTRY_RE.search(src)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--files', nargs='*', default=[],
                    help='only these filenames (default: every script the K check '
                         'reaches - hand-parsed argv, or argv-blind but writing)')
    ap.add_argument('--apply', action='store_true', help='write the patches')
    ap.add_argument('--manifest', default='')
    a = ap.parse_args()

    names = a.files
    if not names:
        names = []
        for fn in sorted(os.listdir(HERE)):
            if not fn.endswith('.py') or fn == 'cli_help.py':
                continue
            src = open(os.path.join(HERE, fn), encoding='utf-8',
                       errors='ignore').read()
            if needs_guard(src):
                names.append(fn)
    touched, skipped = [], []
    for fn in names:
        path = os.path.join(HERE, fn)
        if not os.path.isfile(path):
            skipped.append({'script': fn, 'state': 'not found'})
            continue
        src = open(path, encoding='utf-8').read()
        try:
            new, state = patched(src)
        except Exception as exc:                     # never half-write a tool
            skipped.append({'script': fn, 'state': 'error: %s' % exc})
            continue
        if new is None:
            skipped.append({'script': fn, 'state': state})
            continue
        compile(new, fn, 'exec')                     # refuse to write broken source
        if a.apply:
            open(path, 'w', encoding='utf-8').write(new)
        touched.append({'script': fn, 'state': state,
                        'lines': new.count('\n') - src.count('\n')})
    print('%s: %d tool(s) %s, %d left alone'
          % ('applied' if a.apply else 'dry run', len(touched),
             'patched' if a.apply else 'would be patched', len(skipped)))
    for t in touched:
        print('  %s (%s, +%d line)' % (t['script'], t['state'], t['lines']))
    for s in skipped:
        print('  - %s: %s' % (s['script'], s['state']))
    man = a.manifest or os.path.join(
        DATA, '_help_guard_%s.json' % datetime.datetime.now().strftime('%Y%m%d_%H%M%S'))
    json.dump({'at': datetime.datetime.now().isoformat(timespec='seconds'),
               'apply': a.apply, 'touched': touched, 'skipped': skipped},
              open(man, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('manifest -> %s' % os.path.relpath(man, ROOT).replace(os.sep, '/'))
    needs_human = [s['script'] for s in skipped
                   if s['state'].startswith(('no ', 'error', 'not '))]
    print('verdict_help_guard: %s'
          % ('every reachable script now answers --help' if not needs_human
             else 'no - %s' % needs_human))
    return 0 if not needs_human else 1


if __name__ == '__main__':
    main()

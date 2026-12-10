# -*- coding: utf-8 -*-
"""Four lines that keep `--help` a question instead of a job.

On 2026-10-31 eight tools hand-parsed `sys.argv` with no argparse, so `--help` read as
"no flags" and probing an interface *did the work*: `scan_nodoi_corpus.py --help`
re-read 1446 documents and overwrote its default artefact, and
`apply_body_audit.py --help` - the write gate - walked through a full audit of 2954
rows and printed its UPDATES table. Nothing was written there only because the write
is default-off, which is luck, not a guard.

`naming_regression.check_cli_help_hygiene` is the source-level check that this call
satisfies; a script that imports this and never calls it is still red.
"""
import sys

FLAGS = ('-h', '--help')


def answer_if_help(doc=None):
    """Print the module docstring and stop, if the user asked for help.

    Call it as the first statement of `main()` (or at the top of a script that works at
    import time) so nothing has happened yet. Passing `__doc__` from inside a function
    gives the module's docstring, which is the one that documents the flags.
    """
    if not any(a in FLAGS for a in sys.argv[1:]):
        return False
    text = (doc or '').strip()
    print(text if text else 'no docstring in this script')
    print('usage flags seen:', ' '.join(sys.argv[1:]))
    raise SystemExit(0)

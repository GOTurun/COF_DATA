# -*- coding: utf-8 -*-
"""Read `paper_evidence` whatever shape the row happens to hold.

The field carries the structured evidence block the writer stamps
`{quote, source, coverage, section, round, text_file}`, but 16 rows - 132, 253,
389, 434, 1036, 1108, 1243, 1434, 1473, 1891, 2247, 2304, 2519, 2530, 2578, 2676
as measured on 2026-10-31 - hold a free-text note from the 2026-09-07 three-role
audit instead ("三角色审计 2026-09-07: SI Section S2 首次报道 COF-808 ..."). Nothing in
the repo says which is which, so any tool that does
`(row.get('paper_evidence') or {}).get('quote')` dies on a `str` - which is how
`si_probe.py` stopped at `10.1021/jacs.4...` mid-run on 2026-10-31 rather than
reporting the shape at all.

Use `evidence(row)` for the dict and `stores_quote(row)` for the "does this row
have a re-openable quote" question. `stores_quote` counts a prose note as
carrying a quote only when it is long enough to be a real witness, because a row
whose only evidence is a Chinese summary of a paragraph cannot be re-checked by
`verify_evidence.py` - and that is exactly the class the audit still owes work to.

No writer should use this module to keep the two shapes alive: the repair is to
move the prose into its own field, which is a DB write and the user's call.
"""
import json

MIN_QUOTE_CHARS = 80          # the same floor gate 1 requires of a stored quote


def evidence(row):
    """The evidence block, or {} when the row holds prose or nothing."""
    ev = (row or {}).get('paper_evidence')
    if isinstance(ev, dict):
        return ev
    if isinstance(ev, str):
        try:
            parsed = json.loads(ev)
        except ValueError:
            return {}
        return parsed if isinstance(parsed, dict) else {}
    return {}


def prose(row):
    """The free-text note, or '' when the field is structured or empty."""
    ev = (row or {}).get('paper_evidence')
    if isinstance(ev, str) and not evidence(row):
        return ev
    return ''


def stores_quote(row):
    """True when a reviewer could re-open this row's witness."""
    quote = evidence(row).get('quote') or ''
    if len(quote) >= MIN_QUOTE_CHARS:
        return True
    return len(prose(row)) >= MIN_QUOTE_CHARS
